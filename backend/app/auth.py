"""Staff sign-in with roles.

* Passwords are stored as PBKDF2-SHA256 hashes with a per-user salt.
* Sessions are stateless signed tokens (HMAC-SHA256), valid for 12 hours. The signing
  secret comes from AUTH_SECRET, else one is generated once and kept in the database
  (so it survives serverless restarts through the Blob snapshot).
* Demo accounts share DEMO_PASSWORD (default "partwise"). When DEMO_PASSWORD is not set,
  the login page shows the demo accounts so judges can try each role; set it to hide them.
In a Tekion deployment this module is replaced by ARC's own login and roles.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from . import db

ROLES = {
    "advisor": "Service advisor",
    "technician": "Technician",
    "parts": "Parts clerk",
    "oem": "Carmaker partner",
    "admin": "Dealer admin",
}
DEMO_USERS = [
    ("sneha", "Sneha K.", "advisor"),
    ("ravi", "Ravi M.", "technician"),
    ("asha", "Asha P.", "parts"),
    ("meera", "Meera S. (Hyundai)", "oem"),
    ("admin", "Dealer Admin", "admin"),
]
TOKEN_HOURS = 12


def demo_password() -> str:
    return os.environ.get("DEMO_PASSWORD") or "partwise"


def demo_hint_enabled() -> bool:
    return not os.environ.get("DEMO_PASSWORD")


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()


# A carmaker partner only sees data for its own make.
OEM_SCOPE = {"meera": "Hyundai"}


def seed_users(c) -> None:
    """Adds any missing demo account (idempotent, so new roles appear in older databases)."""
    pw = demo_password()
    for username, name, role in DEMO_USERS:
        if c.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            continue
        salt = secrets.token_hex(8)
        c.execute("INSERT INTO users VALUES (?,?,?,?,?)", (username, name, role, salt, _hash(pw, salt)))


def _secret() -> bytes:
    if os.environ.get("AUTH_SECRET"):
        return os.environ["AUTH_SECRET"].encode()
    row = db.row("SELECT value FROM app_settings WHERE key='auth_secret'")
    if row:
        return row["value"].encode()
    value = secrets.token_hex(32)
    with db.tx() as c:
        c.execute("INSERT OR IGNORE INTO app_settings VALUES ('auth_secret', ?)", (value,))
    return db.row("SELECT value FROM app_settings WHERE key='auth_secret'")["value"].encode()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue(user: dict) -> str:
    payload = _b64(json.dumps({"u": user["username"], "n": user["name"], "r": user["role"], "s": OEM_SCOPE.get(user["username"]),
                               "exp": int(time.time()) + TOKEN_HOURS * 3600}).encode())
    sig = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def verify(token: str | None) -> dict | None:
    if not token or "." not in token:
        return None
    payload, sig = token.rsplit(".", 1)
    expected = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_unb64(payload))
    except Exception:
        return None
    if data.get("exp", 0) < time.time():
        return None
    return data


def login(username: str, password: str) -> dict | None:
    u = db.row("SELECT * FROM users WHERE username=?", ((username or "").strip().lower(),))
    if not u or not hmac.compare_digest(u["pw_hash"], _hash(password or "", u["salt"])):
        return None
    return {"username": u["username"], "name": u["name"], "role": u["role"]}


def public_user(data: dict) -> dict:
    return {"username": data["u"], "name": data["n"], "role": data["r"], "role_label": ROLES.get(data["r"], data["r"]),
            "scope": data.get("s")}
