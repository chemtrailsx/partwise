"""SQLite persistence (stands in for PostgreSQL in the hackathon build)."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime

from . import blobstore

DB_PATH = os.environ.get(
    "PARTWISE_DB",
    # Serverless hosts (Vercel) only allow writes under /tmp.
    "/tmp/partwise.db" if os.environ.get("VERCEL") else os.path.join(os.path.dirname(__file__), "..", "partwise.db"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooftops (
  id TEXT PRIMARY KEY, name TEXT, short TEXT, area TEXT,
  lat REAL, lng REAL, is_home INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS parts (
  id TEXT PRIMARY KEY, name TEXT, category TEXT, safety_critical INTEGER,
  new_price INTEGER, new_co2_kg REAL, labor_hours REAL
);
CREATE TABLE IF NOT EXISTS inventory (
  id INTEGER PRIMARY KEY AUTOINCREMENT, rooftop_id TEXT, part_id TEXT,
  condition TEXT, grade TEXT, qty INTEGER, price INTEGER,
  warranty_months INTEGER, days_in_stock INTEGER, source TEXT
);
CREATE TABLE IF NOT EXISTS customers (
  id TEXT PRIMARY KEY, name TEXT, phone TEXT, green_points INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS vehicles (
  id TEXT PRIMARY KEY, customer_id TEXT, make_model TEXT, body TEXT, year INTEGER,
  km INTEGER, vin TEXT, factory_warranty_until TEXT,
  ext_warranty_active INTEGER, ext_warranty_categories TEXT, ext_warranty_until TEXT
);
CREATE TABLE IF NOT EXISTS repair_orders (
  id TEXT PRIMARY KEY, rooftop_id TEXT, vehicle_id TEXT, advisor TEXT,
  status TEXT, complaint TEXT, created_at TEXT, customer_token TEXT,
  approved_at TEXT, customer_decided_at TEXT
);
CREATE TABLE IF NOT EXISTS ro_lines (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT, part_id TEXT, labor_desc TEXT,
  status TEXT DEFAULT 'pending', approved_option TEXT, override_reason TEXT,
  chosen_option TEXT
);
CREATE TABLE IF NOT EXISTS recommendations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_line_id INTEGER, rules_version INTEGER,
  decision TEXT, payload TEXT, explanation TEXT, llm_mode TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS transfers (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT, line_id INTEGER, inventory_id INTEGER,
  part_id TEXT, from_rooftop TEXT, to_rooftop TEXT, status TEXT, fee INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS sms_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT, to_phone TEXT, body TEXT,
  link TEXT, status TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS green_ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT, ro_id TEXT, points INTEGER,
  co2_kg REAL, note TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, ro_id TEXT, actor TEXT,
  event TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS rules_versions (
  version INTEGER PRIMARY KEY, yaml TEXT, created_at TEXT, author TEXT, note TEXT
);
CREATE TABLE IF NOT EXISTS outcomes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT, line_id INTEGER, rooftop_id TEXT,
  part_id TEXT, category TEXT, decision TEXT, chosen_condition TEXT,
  had_alternative INTEGER, savings_inr INTEGER, co2_saved_kg REAL,
  wait_days_saved REAL, idle_value_moved INTEGER, transfer_fee INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS llm_cache (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS suppliers (
  id TEXT PRIMARY KEY, name TEXT, kind TEXT, city TEXT, lat REAL, lng REAL,
  delivery_days INTEGER, rating REAL, listing_fee_month INTEGER, active INTEGER DEFAULT 1, joined_at TEXT
);
CREATE TABLE IF NOT EXISTS supplier_listings (
  id INTEGER PRIMARY KEY AUTOINCREMENT, supplier_id TEXT, part_id TEXT, condition TEXT, grade TEXT,
  price INTEGER, warranty_months INTEGER, qty INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS supplier_orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT, line_id INTEGER, listing_id INTEGER, supplier_id TEXT,
  part_id TEXT, price INTEGER, status TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS users (
  username TEXT PRIMARY KEY, name TEXT, role TEXT, salt TEXT, pw_hash TEXT
);
CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS ro_photos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT, line_id INTEGER, mime TEXT, data BLOB, note TEXT, taken_by TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS part_claims (
  id INTEGER PRIMARY KEY AUTOINCREMENT, outcome_id INTEGER, ro_id TEXT, part_id TEXT, make TEXT, condition TEXT,
  source_kind TEXT, fitted_at TEXT, claimed_at TEXT, reason TEXT, resolution TEXT, cost INTEGER, logged_by TEXT, simulated INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS survey_responses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, role TEXT, region TEXT, accept_reman TEXT,
  accept_recycled TEXT, discount_needed INTEGER, min_warranty_months INTEGER, top_factor TEXT, comment TEXT
);
CREATE TABLE IF NOT EXISTS recalls (
  id TEXT PRIMARY KEY, make_model TEXT, year_from INTEGER, year_to INTEGER, part_id TEXT, title TEXT, remedy TEXT
);
CREATE TABLE IF NOT EXISTS part_photos (
  inventory_id INTEGER PRIMARY KEY, mime TEXT, data BLOB, grading TEXT, created_at TEXT
);
"""

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def _restore_snapshot() -> None:
    """Cold start on a serverless host: pull the latest durable snapshot, if any."""
    if blobstore.enabled() and not os.path.exists(DB_PATH):
        try:
            blobstore.download(DB_PATH)
        except Exception as e:  # never block startup; we'll reseed instead
            print(f"[partwise] blob restore failed: {type(e).__name__}: {e}")


def _sync_snapshot() -> None:
    if blobstore.enabled():
        try:
            blobstore.upload(DB_PATH)
        except Exception as e:
            print(f"[partwise] blob upload failed: {type(e).__name__}: {e}")


def conn(restore: bool = True) -> sqlite3.Connection:
    global _conn
    if _conn is None:
        if restore:
            _restore_snapshot()
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(SCHEMA)
        # Lightweight migrations for databases created by earlier builds.
        cols = {r[1] for r in _conn.execute("PRAGMA table_info(repair_orders)")}
        for col, typ in (("source", "TEXT DEFAULT 'arc'"), ("diagnosis", "TEXT"), ("inspected_at", "TEXT"), ("customer_viewed_at", "TEXT")):
            if col not in cols:
                _conn.execute(f"ALTER TABLE repair_orders ADD COLUMN {col} {typ}")
                if col == "inspected_at":  # repair orders that existed before this step count as inspected
                    _conn.execute("UPDATE repair_orders SET inspected_at=created_at")
        lcols = {r[1] for r in _conn.execute("PRAGMA table_info(ro_lines)")}
        for col in ("tech_status", "tech_note", "tech_checks", "tech_by", "tech_at", "customer_ack"):
            if col not in lcols:
                _conn.execute(f"ALTER TABLE ro_lines ADD COLUMN {col} TEXT")
        # Lines made from an online booking's description used to carry a "suspected" label; a technician now enters parts.
        _conn.execute("UPDATE ro_lines SET labor_desc='Replace ' || (SELECT lower(name) FROM parts WHERE parts.id=ro_lines.part_id) "
                      "WHERE labor_desc LIKE 'Suspected from customer description%'")
        ocols = {r[1] for r in _conn.execute("PRAGMA table_info(outcomes)")}
        for col, typ in (("features", "TEXT"), ("accepted", "INTEGER"), ("make", "TEXT"), ("source_kind", "TEXT"), ("dealer_margin", "INTEGER"),
                         ("co2_saved_low", "REAL"), ("co2_saved_high", "REAL")):
            if col not in ocols:
                _conn.execute(f"ALTER TABLE outcomes ADD COLUMN {col} {typ}")
        _conn.commit()
    return _conn


@contextmanager
def tx():
    """Serialized transaction: commit on success, roll back on error."""
    with _lock:
        c = conn()
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        _sync_snapshot()


def rows(sql: str, params: tuple | list = ()) -> list[dict]:
    with _lock:
        return [dict(r) for r in conn().execute(sql, params).fetchall()]


def row(sql: str, params: tuple | list = ()) -> dict | None:
    with _lock:
        r = conn().execute(sql, params).fetchone()
        return dict(r) if r else None


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def audit(c: sqlite3.Connection, ro_id: str | None, actor: str, event: str, detail: dict):
    c.execute(
        "INSERT INTO audit_log (ts, ro_id, actor, event, detail) VALUES (?,?,?,?,?)",
        (now(), ro_id, actor, event, json.dumps(detail, ensure_ascii=False)),
    )


def reset():
    """Drop everything; the caller reseeds."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        conn(restore=False)


def refresh() -> bool:
    """Another serverless instance may have written newer data: reload the snapshot."""
    global _conn
    if not blobstore.enabled():
        return False
    with _lock:
        tmp = DB_PATH + ".fresh"
        try:
            if not blobstore.download(tmp):
                return False
        except Exception:
            return False
        if _conn is not None:
            _conn.close()
            _conn = None
        os.replace(tmp, DB_PATH)
        conn(restore=False)
        return True
