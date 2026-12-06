"""PartWise API (FastAPI). Serves the built React app too, so one process runs the demo."""
from __future__ import annotations

import base64
import contextvars
import json
import os
import re
import secrets
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError, field_validator

from . import auth, co2data, db, engine, explainer, grading, learning, llm, seed, speech, translate
from .rules import GRADE_ORDER, RuleSet, Weights, parse_rules, set_version

app = FastAPI(title="PartWise API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

SUBSCRIPTION_PER_ROOFTOP_INR = 15000  # Tekion ARC add-on, per month


_seeded = False


CURRENT_USER: contextvars.ContextVar[dict | None] = contextvars.ContextVar("current_user", default=None)

# Customer-facing and sign-in endpoints need no staff login.
PUBLIC = [
    ("GET", r"^/api/meta$"), ("POST", r"^/api/auth/login$"), ("GET", r"^/api/auth/demo$"),
    ("POST", r"^/api/intake$"), ("POST", r"^/api/transcribe$"),
    ("GET", r"^/api/customer/[^/]+$"), ("POST", r"^/api/customer/[^/]+/choose$"),
    ("GET", r"^/api/inventory/\d+/photo$"),
    ("POST", r"^/api/survey$"),
    ("GET", r"^/api/co2/sources$"),
]
# Who may do what (admin may do everything). Any other /api call needs any signed-in staff member.
ROLE_RULES = [
    ("GET", r"^/api/ros$", {"advisor", "technician"}),
    ("GET", r"^/api/ros/[^/]+$", {"advisor", "technician"}),
    ("GET", r"^/api/idle-matches$", {"advisor"}),
    ("GET", r"^/api/vehicles$", {"advisor"}),
    ("GET", r"^/api/dashboard$", {"advisor"}),
    ("GET", r"^/api/survey/summary$", {"advisor"}),
    ("GET", r"^/api/sms$", {"advisor"}),
    ("GET", r"^/api/tech-checks$", {"advisor", "technician"}),
    ("GET", r"^/api/marketplace$", {"parts"}),
    ("GET", r"^/api/graded$", {"parts"}),
    ("GET", r"^/api/report$", set()),
    ("GET", r"^/api/audit$", set()),
    ("POST", r"^/api/ros$", {"advisor"}),
    ("POST", r"^/api/ros/[^/]+/analyze$", {"advisor"}),
    ("POST", r"^/api/ros/[^/]+/approve$", {"advisor"}),
    ("POST", r"^/api/ros/[^/]+/lines$", {"advisor", "technician"}),
    ("DELETE", r"^/api/ros/[^/]+/lines/\d+$", {"advisor", "technician"}),
    ("POST", r"^/api/ros/[^/]+/inspection-complete$", {"technician"}),
    ("POST", r"^/api/ros/[^/]+/lines/\d+/inspect$", {"technician"}),
    ("POST", r"^/api/ros/[^/]+/inspect-all$", {"technician"}),
    ("POST", r"^/api/parts$", {"advisor", "technician", "parts"}),
    ("POST", r"^/api/grade$", {"parts"}),
    ("POST", r"^/api/inventory$", {"parts"}),
    ("POST", r"^/api/marketplace/listings$", {"parts"}),
    ("POST", r"^/api/marketplace/suppliers/[^/]+/toggle$", set()),
    ("GET", r"^/api/rules$", set()),
    ("POST", r"^/api/rules/preview$", set()),
    ("GET", r"^/api/learning$", set()),
    ("POST", r"^/api/admin/reset$", set()),
    ("POST", r"^/api/admin/presenter$", set()),
    ("GET", r"^/api/events$", {"advisor", "technician"}),
    ("GET", r"^/api/bay$", {"technician"}),
    ("POST", r"^/api/ros/[^/]+/photos$", {"technician"}),
    ("GET", r"^/api/ros/[^/]+/photos/\d+$", {"advisor", "technician"}),
    ("GET", r"^/api/fitted$", {"advisor", "technician"}),
    ("GET", r"^/api/claims$", {"advisor", "technician"}),
    ("POST", r"^/api/claims$", {"advisor", "technician"}),
    ("GET", r"^/api/reliability$", {"advisor", "technician", "oem"}),
    ("GET", r"^/api/oem$", {"oem"}),
]
# A carmaker partner is outside the dealership: it may only reach these.
OEM_ALLOWED = [r"^/api/oem$", r"^/api/reliability$", r"^/api/auth/", r"^/api/meta$"]
ROLE_WORDS = {"advisor": "a service advisor", "technician": "a technician", "parts": "a parts clerk"}


def _required(method: str, path: str):
    """None = public; 'staff' = any signed-in staff; set() = admin only; set of roles otherwise."""
    if not path.startswith("/api/"):
        return None
    for m, rx in PUBLIC:
        if m == method and re.match(rx, path):
            return None
    for m, rx, roles in ROLE_RULES:
        if m == method and re.match(rx, path):
            return roles
    return "staff"


def who(fallback: str = "Staff") -> str:
    u = CURRENT_USER.get()
    return u["n"] if u else fallback


@app.middleware("http")
async def _seed_and_authorize(request: Request, call_next):
    """Seed on first request (serverless hosts may skip ASGI startup events), then check the staff login."""
    global _seeded
    if not _seeded:
        seed.ensure_seeded()
        _seeded = True
    need = _required(request.method, request.url.path)
    if need is None or request.method == "OPTIONS":
        return await call_next(request)
    header = request.headers.get("authorization", "")
    user = auth.verify(header[7:] if header.lower().startswith("bearer ") else None)
    if not user:
        return JSONResponse({"detail": "Please sign in"}, status_code=401)
    if user["r"] == "oem" and not any(re.match(rx, request.url.path) for rx in OEM_ALLOWED):
        return JSONResponse({"detail": "Carmaker partners can only open the carmaker portal."}, status_code=403)
    if need != "staff" and user["r"] != "admin" and user["r"] not in need:
        allowed = " or ".join(ROLE_WORDS.get(r, r) for r in sorted(need)) if need else "the dealer admin"
        return JSONResponse({"detail": f"Only {allowed} can do this. You're signed in as {auth.ROLES.get(user['r'], user['r'])}."}, status_code=403)
    CURRENT_USER.set(user)
    return await call_next(request)


class LoginBody(BaseModel):
    username: str
    password: str


@app.post("/api/auth/login")
def auth_login(body: LoginBody):
    u = auth.login(body.username, body.password)
    if not u:
        raise HTTPException(401, "Wrong username or password")
    token = auth.issue(u)
    with db.tx() as c:
        db.audit(c, None, u["name"], "SIGNED_IN", {"role": u["role"]})
    return {"token": token, "user": auth.public_user(auth.verify(token))}


@app.get("/api/auth/me")
def auth_me():
    return auth.public_user(CURRENT_USER.get())


@app.get("/api/auth/demo")
def auth_demo():
    """Demo accounts for the login page (hidden when DEMO_PASSWORD is set)."""
    if not auth.demo_hint_enabled():
        return {"enabled": False}
    return {"enabled": True, "password": auth.demo_password(),
            "users": [{"username": u, "name": n, "role": r, "role_label": auth.ROLES[r]} for u, n, r in auth.DEMO_USERS]}


class SwitchBody(BaseModel):
    username: str


@app.post("/api/auth/switch")
def auth_switch(body: SwitchBody):
    """Demo convenience: a signed-in user jumps to another demo role (only while demo accounts are shown)."""
    if not auth.demo_hint_enabled():
        raise HTTPException(403, "Role switching is only available in demo mode")
    u = auth.login(body.username, auth.demo_password())
    if not u:
        raise HTTPException(404, "Unknown demo user")
    token = auth.issue(u)
    return {"token": token, "user": auth.public_user(auth.verify(token))}


# ---------------------------------------------------------------- helpers
from .settings import current_rules, money  # noqa: E402  (shared with engine/explainer)


def presenter_on() -> bool:
    r = db.row("SELECT value FROM app_settings WHERE key='presenter'")
    return bool(r and r["value"] == "1")


def home_rooftop() -> dict:
    return db.row("SELECT * FROM rooftops WHERE is_home=1")


def get_vehicle(vid: str) -> dict:
    v = db.row("SELECT * FROM vehicles WHERE id=?", (vid,))
    v["ext_warranty_categories"] = json.loads(v["ext_warranty_categories"] or "[]")
    return v


def latest_rec(line_id: int) -> dict | None:
    r = db.row("SELECT * FROM recommendations WHERE ro_line_id=? ORDER BY id DESC LIMIT 1", (line_id,))
    if r:
        r["payload"] = json.loads(r["payload"])
        r["explanation"] = json.loads(r["explanation"])
    return r


def ro_detail(ro_id: str) -> dict:
    ro = db.row("SELECT * FROM repair_orders WHERE id=?", (ro_id,))
    if not ro and db.refresh():  # created on another serverless instance
        ro = db.row("SELECT * FROM repair_orders WHERE id=?", (ro_id,))
    if not ro:
        raise HTTPException(404, "Repair order not found")
    v = get_vehicle(ro["vehicle_id"])
    cust = db.row("SELECT * FROM customers WHERE id=?", (v["customer_id"],))
    lines = db.rows(
        "SELECT l.*, p.name AS part_name, p.category, p.safety_critical, p.new_price, p.labor_hours "
        "FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE ro_id=? ORDER BY l.id", (ro_id,))
    for l in lines:
        l["recommendation"] = latest_rec(l["id"])
        l["tech_checks"] = json.loads(l["tech_checks"]) if l.get("tech_checks") else None
    ro["diagnosis"] = json.loads(ro["diagnosis"]) if ro.get("diagnosis") else None
    ro["awaiting_inspection"] = awaiting_inspection(ro)
    ro["vehicle"] = {**v, "context": engine.vehicle_context(v)}
    ro["customer"] = cust
    ro["lines"] = lines
    ro["rooftop"] = db.row("SELECT * FROM rooftops WHERE id=?", (ro["rooftop_id"],))
    ro["transfers"] = db.rows("SELECT * FROM transfers WHERE ro_id=? ORDER BY id", (ro_id,))
    ro["billing"] = current_rules().billing.model_dump()
    ro["photos"] = [{"id": p["id"], "note": p["note"], "taken_by": p["taken_by"], "at": p["created_at"],
                     "url": f"/api/ros/{ro_id}/photos/{p['id']}"}
                    for p in db.rows("SELECT id, note, taken_by, created_at FROM ro_photos WHERE ro_id=? ORDER BY id", (ro_id,))]
    ro["sms"] = db.rows("SELECT * FROM sms_outbox WHERE ro_id=? ORDER BY id DESC", (ro_id,))
    return ro


def awaiting_inspection(ro: dict) -> bool:
    """An online booking is only a description. Nobody prices parts until a technician has seen the car."""
    return ro.get("source") == "customer" and not ro.get("inspected_at") and not presenter_on()


def analyze_ro(ro_id: str, actor: str = "PartWise engine") -> dict:
    ro = db.row("SELECT * FROM repair_orders WHERE id=?", (ro_id,))
    if not ro:
        raise HTTPException(404, "Repair order not found")
    if ro["status"] in ("customer_approved", "closed"):
        raise HTTPException(409, "Customer has already decided on this repair order")
    if awaiting_inspection(ro):
        raise HTTPException(409, "Awaiting vehicle inspection: a technician must see the car and enter the parts first")
    rules = current_rules()
    vehicle = get_vehicle(ro["vehicle_id"])
    rooftops = db.rows("SELECT * FROM rooftops")
    home = db.row("SELECT * FROM rooftops WHERE id=?", (ro["rooftop_id"],))
    lines = db.rows("SELECT * FROM ro_lines WHERE ro_id=?", (ro_id,))
    if not lines:
        raise HTTPException(422, "Add at least one part line before running PartWise")
    results = []
    for l in lines:
        part = db.row("SELECT * FROM parts WHERE id=?", (l["part_id"],))
        payload = engine.analyze_line(part, vehicle, home, rooftops, rules)
        expl, mode, facts = explainer.explain(payload)
        payload["llm_facts"] = facts
        results.append((l, payload, expl, mode))
    with db.tx() as c:
        for l, payload, expl, mode in results:
            c.execute(
                "INSERT INTO recommendations (ro_line_id, rules_version, decision, payload, explanation, llm_mode, created_at) VALUES (?,?,?,?,?,?,?)",
                (l["id"], rules.version, payload["decision"], json.dumps(payload, ensure_ascii=False),
                 json.dumps(expl, ensure_ascii=False), mode, db.now()))
            c.execute("UPDATE ro_lines SET status='recommended', approved_option=NULL, override_reason=NULL WHERE id=?", (l["id"],))
            db.audit(c, ro_id, actor, "RULES_EVALUATED", {"line": l["id"], "part": payload["part"]["name"], "rules_version": rules.version, "hits": payload["rule_hits"]})
            db.audit(c, ro_id, actor, "OPTIONS_SCORED", {
                "line": l["id"], "part": payload["part"]["name"], "weights": payload["weights"],
                "scores": [{"option": o["id"], "type": o["kind"], "from": o["rooftop"], "score": o["score"], "eligible": o["eligible"], "excluded": o["exclusions"]} for o in payload["options"]]})
            db.audit(c, ro_id, "AI explainer", "EXPLANATION_GENERATED", {"line": l["id"], "mode": mode, "llm_input_has_pii": False})
        c.execute("UPDATE repair_orders SET status='recommended' WHERE id=?", (ro_id,))
    return ro_detail(ro_id)


def send_sms(to: str, body: str) -> str:
    """Twilio when configured; otherwise the message lands in the demo outbox."""
    sid, token, frm = (os.environ.get(k) for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM"))
    if not (sid and token and frm):
        return "simulated"
    try:
        data = urllib.parse.urlencode({"To": to.replace(" ", ""), "From": frm, "Body": body}).encode()
        req = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", data=data)
        req.add_header("Authorization", "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode())
        urllib.request.urlopen(req, timeout=10)
        return "sent via Twilio"
    except Exception as e:
        return f"twilio failed ({type(e).__name__}), kept in outbox"


# ---------------------------------------------------------------- meta
@app.get("/api/meta")
def meta():
    rules = current_rules()
    return {
        "dealer_group": rules.region.dealer_group,
        "region": rules.region.model_dump(),
        "presenter": presenter_on(),
        "home": home_rooftop(),
        "rooftops": db.rows("SELECT * FROM rooftops"),
        "llm": llm.info(),
        "voice": speech.available(),
        "vision": grading.available(),
        "rules_version": rules.version,
        "twilio": bool(os.environ.get("TWILIO_ACCOUNT_SID")),
    }


@app.post("/api/admin/reset")
def reset_demo(region: str | None = None):
    """Reload the sample data. region=IN (Bengaluru dealer group) or US (Dallas-Fort Worth dealer group)."""
    region = (region or seed.current_region()).upper()
    if region not in ("IN", "US"):
        raise HTTPException(422, "region must be IN or US")
    # Keep the session secret, presenter mode and survey answers (real evidence) across a demo reset.
    keep = {r["key"]: r["value"] for r in db.rows("SELECT * FROM app_settings")}
    survey = db.rows("SELECT * FROM survey_responses")
    db.reset()
    seed.seed(region)
    with db.tx() as c:
        for k, v in keep.items():
            c.execute("INSERT OR REPLACE INTO app_settings VALUES (?,?)", (k, v))
        for r in survey:
            c.execute(f"INSERT INTO survey_responses ({','.join(r)}) VALUES ({','.join('?' * len(r))})", tuple(r.values()))
    return {"ok": True, "region": region}


@app.post("/api/admin/presenter")
def set_presenter(on: bool = True):
    """Presenter mode: trimmed navigation, larger text, technician step not required on stage."""
    with db.tx() as c:
        c.execute("INSERT OR REPLACE INTO app_settings VALUES ('presenter', ?)", ("1" if on else "0",))
        db.audit(c, None, who("Dealer admin"), "PRESENTER_MODE", {"on": on})
    return {"presenter": on}


# ---------------------------------------------------------------- validation survey (real evidence)
class SurveyBody(BaseModel):
    role: str = Field(min_length=2, max_length=40)
    accept_reman: str          # yes / maybe / no
    accept_recycled: str       # yes / maybe / no
    discount_needed: int = Field(ge=0, le=90)   # % cheaper than new needed to switch
    min_warranty_months: int = Field(ge=0, le=60)
    top_factor: str            # price / warranty / wait / environment / trust in dealer
    comment: str = Field(default="", max_length=500)
    region: str = "IN"


@app.post("/api/survey")
def survey_submit(body: SurveyBody):
    for f, allowed in (("accept_reman", {"yes", "maybe", "no"}), ("accept_recycled", {"yes", "maybe", "no"}),
                       ("top_factor", {"price", "warranty", "wait", "environment", "trust"})):
        if getattr(body, f) not in allowed:
            raise HTTPException(422, f"{f} must be one of {', '.join(sorted(allowed))}")
    with db.tx() as c:
        c.execute("INSERT INTO survey_responses (created_at, role, region, accept_reman, accept_recycled, discount_needed, min_warranty_months, top_factor, comment) VALUES (?,?,?,?,?,?,?,?,?)",
                  (db.now(), body.role, body.region, body.accept_reman, body.accept_recycled, body.discount_needed,
                   body.min_warranty_months, body.top_factor, body.comment.strip()))
    return {"ok": True}


@app.get("/api/survey/summary")
def survey_summary():
    rows = db.rows("SELECT * FROM survey_responses ORDER BY id DESC")
    n = len(rows)

    def share(field, value):
        return round(sum(1 for r in rows if r[field] == value) / n, 3) if n else 0

    by_role = defaultdict(int)
    for r in rows:
        by_role[r["role"]] += 1
    factors = defaultdict(int)
    for r in rows:
        factors[r["top_factor"]] += 1
    disc = sorted(r["discount_needed"] for r in rows)
    return {
        "n": n,
        "accept_reman": {k: share("accept_reman", k) for k in ("yes", "maybe", "no")},
        "accept_recycled": {k: share("accept_recycled", k) for k in ("yes", "maybe", "no")},
        "median_discount_needed": disc[n // 2] if n else None,
        "median_warranty_months": sorted(r["min_warranty_months"] for r in rows)[n // 2] if n else None,
        "top_factor": dict(factors),
        "by_role": dict(by_role),
        "comments": [{"role": r["role"], "comment": r["comment"], "at": r["created_at"]} for r in rows if r["comment"]][:12],
    }


# ---------------------------------------------------------------- repair orders
@app.get("/api/ros")
def list_ros():
    ros = db.rows(
        "SELECT r.*, v.make_model, v.year, v.km, c.name AS customer_name "
        "FROM repair_orders r JOIN vehicles v ON v.id=r.vehicle_id JOIN customers c ON c.id=v.customer_id "
        "ORDER BY r.created_at DESC")
    for r in ros:
        r["awaiting_inspection"] = awaiting_inspection(r)
        lines = db.rows("SELECT l.id, p.name FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE ro_id=?", (r["id"],))
        r["parts"] = [l["name"] for l in lines]
        decisions = [latest_rec(l["id"]) for l in lines]
        r["decisions"] = [d["decision"] for d in decisions if d]
        r["potential_savings"] = sum(d["payload"]["savings_inr"] for d in decisions if d)
        r["potential_co2"] = round(sum(d["payload"]["co2_saved_kg"] for d in decisions if d), 1)
    return ros


@app.get("/api/ros/{ro_id}")
def get_ro(ro_id: str):
    return ro_detail(ro_id)


class NewLine(BaseModel):
    part_id: str
    labor_desc: str = ""


class NewVehicle(BaseModel):
    customer_name: str = Field(min_length=1)
    phone: str = Field(min_length=5)
    make_model: str = Field(min_length=1)
    body: str = "hatchback"
    year: int = Field(ge=1990, le=2027)
    km: int = Field(ge=0)
    factory_warranty_until: str | None = None  # blank = unknown, assume 3 years from model year
    ext_warranty_active: bool = False
    ext_warranty_categories: list[str] = []
    ext_warranty_until: str | None = None

    @field_validator("factory_warranty_until", "ext_warranty_until")
    @classmethod
    def _iso_date(cls, v):
        if v in (None, ""):
            return None
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ValueError("use a YYYY-MM-DD date")
        return v

    @field_validator("customer_name", "make_model", "phone")
    @classmethod
    def _strip(cls, v: str):
        v = v.strip()
        if not v:
            raise ValueError("required")
        return v


def _insert_vehicle(c, nv: NewVehicle) -> tuple[str, str]:
    cid = "C" + secrets.token_hex(3)
    vid = "V" + secrets.token_hex(3)
    # Unknown factory warranty: assume the common 3-year term from the model year.
    fw = nv.factory_warranty_until or f"{nv.year + 3}-06-30"
    ext_until = nv.ext_warranty_until if nv.ext_warranty_active else None
    c.execute("INSERT INTO customers VALUES (?,?,?,?)", (cid, nv.customer_name, nv.phone, 0))
    c.execute("INSERT INTO vehicles VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (vid, cid, nv.make_model, nv.body, nv.year, nv.km, "—", fw,
               int(nv.ext_warranty_active and bool(ext_until)), json.dumps(nv.ext_warranty_categories), ext_until))
    return cid, vid


def _next_ro_id() -> str:
    last = db.row("SELECT id FROM repair_orders ORDER BY CAST(SUBSTR(id,4) AS INTEGER) DESC LIMIT 1")
    return f"RO-{int(last['id'][3:]) + 1 if last else 24817}"


class NewRO(BaseModel):
    vehicle_id: str | None = None
    new_vehicle: NewVehicle | None = None
    complaint: str = ""
    advisor: str = "Sneha K."
    lines: list[NewLine] = Field(min_length=1)
    analyze: bool = True


@app.post("/api/ros")
def create_ro(body: NewRO):
    if not body.vehicle_id and not body.new_vehicle:
        raise HTTPException(422, "Pick an existing vehicle or describe a new one")
    for l in body.lines:
        if not db.row("SELECT 1 AS x FROM parts WHERE id=?", (l.part_id,)):
            raise HTTPException(422, f"Unknown part {l.part_id}")
    ro_id = _next_ro_id()
    with db.tx() as c:
        vid = body.vehicle_id
        if body.new_vehicle:
            _, vid = _insert_vehicle(c, body.new_vehicle)
        elif not db.row("SELECT 1 AS x FROM vehicles WHERE id=?", (vid,)):
            raise HTTPException(422, "Unknown vehicle")
        c.execute("INSERT INTO repair_orders (id, rooftop_id, vehicle_id, advisor, status, complaint, created_at) VALUES (?,?,?,?,?,?,?)",
                  (ro_id, home_rooftop()["id"], vid, who(body.advisor), "open", body.complaint, db.now()))
        for l in body.lines:
            c.execute("INSERT INTO ro_lines (ro_id, part_id, labor_desc) VALUES (?,?,?)", (ro_id, l.part_id, l.labor_desc))
        db.audit(c, ro_id, "Tekion ARC", "RO_CREATED", {"lines": [l.part_id for l in body.lines]})
    return analyze_ro(ro_id) if body.analyze else ro_detail(ro_id)


class IntakeBody(BaseModel):
    vehicle: NewVehicle
    complaint: str = Field(min_length=5, max_length=2000)
    complaint_en: str | None = Field(default=None, max_length=2000)  # English version of a voice note
    voice: bool = False
    language: str | None = None


@app.post("/api/transcribe")
async def transcribe(request: Request):
    """Voice note (raw audio body) -> transcript in the customer's language + English."""
    audio = await request.body()
    try:
        return speech.transcribe(audio, request.headers.get("content-type", "audio/webm"))
    except speech.SpeechError as e:
        raise HTTPException(422, str(e))


@app.post("/api/intake")
def intake(body: IntakeBody):
    """Customer self-service booking: their details + their own description of the problem."""
    english = (body.complaint_en or "").strip()
    # The customer's words are recorded as the concern. Nothing guesses parts from them: a technician inspects the car.
    dx = {"voice": {"language": body.language or "unknown", "english": english or body.complaint}} if body.voice else {}
    ro_id = _next_ro_id()
    token = secrets.token_urlsafe(6)
    with db.tx() as c:
        _, vid = _insert_vehicle(c, body.vehicle)
        c.execute("INSERT INTO repair_orders (id, rooftop_id, vehicle_id, advisor, status, complaint, created_at, customer_token, source, diagnosis) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (ro_id, home_rooftop()["id"], vid, "Unassigned", "open", body.complaint.strip(), db.now(), token,
                   "customer", json.dumps(dx, ensure_ascii=False)))
        db.audit(c, ro_id, "Customer", "ONLINE_BOOKING", {"complaint_chars": len(body.complaint), "voice": body.voice, "language": body.language})
    return {"ro_id": ro_id, "token": token}


class NewPart(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    category: str
    new_price: int = Field(gt=0, le=5_000_000)
    labor_hours: float = Field(default=1.0, ge=0, le=40)


CATEGORIES = ["electrical", "hvac", "engine", "transmission", "body", "brakes", "steering", "airbags", "suspension", "tyres", "seatbelts"]


def _co2_per_price() -> float:
    ratios = sorted(p["new_co2_kg"] / p["new_price"] for p in db.rows("SELECT * FROM parts")
                    if co2data.PART_SOURCES.get(p["id"], ("EST",))[0] != "EST" and p["new_price"])
    return ratios[len(ratios) // 2] if ratios else 0.005


@app.get("/api/co2/sources")
def co2_sources():
    """Every part's CO2 figures and where each number comes from (public: it is methodology, not data)."""
    rules = current_rules()
    rows = []
    for p in db.rows("SELECT * FROM parts ORDER BY category, name"):
        src, item, note = co2data.PART_SOURCES.get(p["id"], ("EST", "", "Added by an advisor: estimated from price"))
        reman_sourced = p["id"] in rules.co2.remanufactured_by_part
        rows.append({
            "id": p["id"], "name": p["name"], "category": p["category"], "safety_critical": bool(p["safety_critical"]),
            "new_co2_kg": p["new_co2_kg"], "new_source": src, "source_item": item, "note": note,
            "reman_factor": rules.co2.reman_factor(p["id"]), "reman_source": "BORG" if reman_sourced else "BORG_AVG",
            "reman_detail": co2data.BORG_REMAN.get(p["id"], ""),
        })
    return {
        "parts": rows, "sources": co2data.SOURCES,
        "recycled_factor": rules.co2.recycled_factor, "recycled_range": rules.co2.recycled_range,
        "remanufactured_factor": rules.co2.remanufactured_factor, "remanufactured_range": rules.co2.remanufactured_range,
        "transport_kg_per_km": rules.co2.transport_kg_per_km, "oem_logistics_kg": rules.co2.oem_logistics_kg,
        "price_estimate_kg_per_unit": round(_co2_per_price(), 5),
        "published": sum(1 for r in rows if r["new_source"] != "EST"), "total": len(rows),
    }


@app.post("/api/parts")
def add_part(body: NewPart):
    """Add a part that isn't in the catalog yet (e.g. from a real customer job)."""
    if body.category not in CATEGORIES:
        raise HTTPException(422, f"category must be one of {', '.join(CATEGORIES)}")
    rules = current_rules()
    pid = "CUS-" + secrets.token_hex(2).upper()
    # No published figure for a new part: estimate from price, using the median CO2 per unit of price
    # across the catalogue parts that do have a published (VRA 2024) figure.
    co2 = round(max(0.5, body.new_price * _co2_per_price()), 1)
    safety = int(body.category in rules.safety.new_only_categories)
    with db.tx() as c:
        c.execute("INSERT INTO parts VALUES (?,?,?,?,?,?,?)", (pid, body.name.strip(), body.category, safety, body.new_price, co2, body.labor_hours))
        db.audit(c, None, "Advisor", "PART_ADDED", {"id": pid, "name": body.name, "category": body.category, "co2_estimate_kg": co2})
    return db.row("SELECT * FROM parts WHERE id=?", (pid,))


def _editable(ro_id: str) -> dict:
    ro = db.row("SELECT * FROM repair_orders WHERE id=?", (ro_id,))
    if not ro:
        raise HTTPException(404, "Repair order not found")
    if ro["status"] in ("awaiting_customer", "customer_approved", "closed"):
        raise HTTPException(409, "Lines are locked once the estimate is sent to the customer")
    return ro


class LineBody(BaseModel):
    part_id: str
    labor_desc: str = ""


@app.post("/api/ros/{ro_id}/lines")
def add_line(ro_id: str, body: LineBody):
    _editable(ro_id)
    part = db.row("SELECT * FROM parts WHERE id=?", (body.part_id,))
    if not part:
        raise HTTPException(422, "Unknown part")
    with db.tx() as c:
        c.execute("INSERT INTO ro_lines (ro_id, part_id, labor_desc) VALUES (?,?,?)",
                  (ro_id, body.part_id, body.labor_desc or f"Replace {part['name'].lower()}"))
        c.execute("UPDATE repair_orders SET status='open' WHERE id=?", (ro_id,))
        db.audit(c, ro_id, who("Staff"), "LINE_ADDED", {"part": part["name"]})
    return ro_detail(ro_id)


@app.delete("/api/ros/{ro_id}/lines/{line_id}")
def delete_line(ro_id: str, line_id: int):
    _editable(ro_id)
    line = db.row("SELECT l.*, p.name FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE l.id=? AND l.ro_id=?", (line_id, ro_id))
    if not line:
        raise HTTPException(404, "Line not found")
    with db.tx() as c:
        c.execute("DELETE FROM recommendations WHERE ro_line_id=?", (line_id,))
        c.execute("DELETE FROM ro_lines WHERE id=?", (line_id,))
        c.execute("UPDATE repair_orders SET status='open' WHERE id=?", (ro_id,))
        db.audit(c, ro_id, who("Staff"), "LINE_REMOVED", {"part": line["name"]})
    return ro_detail(ro_id)


@app.post("/api/ros/{ro_id}/inspection-complete")
def inspection_complete(ro_id: str):
    """The technician has seen the car and entered the parts it needs. PartWise can now compare options."""
    ro = _editable(ro_id)
    if not db.row("SELECT 1 AS x FROM ro_lines WHERE ro_id=? LIMIT 1", (ro_id,)):
        raise HTTPException(409, "Enter the parts the car needs first")
    with db.tx() as c:
        c.execute("UPDATE repair_orders SET inspected_at=? WHERE id=?", (db.now(), ro_id))
        db.audit(c, ro_id, who("Technician"), "INSPECTION_COMPLETED", {})
    return ro_detail(ro_id)


@app.post("/api/ros/{ro_id}/analyze")
def analyze(ro_id: str):
    return analyze_ro(ro_id)


class Approval(BaseModel):
    line_id: int
    option_id: str
    override_reason: str | None = None


class ApproveBody(BaseModel):
    approvals: list[Approval]
    advisor: str = "Sneha K."


@app.post("/api/ros/{ro_id}/approve")
def approve(ro_id: str, body: ApproveBody, request: Request):
    ro = ro_detail(ro_id)
    if ro["status"] not in ("recommended", "awaiting_customer"):
        raise HTTPException(409, f"Cannot approve a repair order in status '{ro['status']}'")
    by_line = {l["id"]: l for l in ro["lines"]}
    if {a.line_id for a in body.approvals} != set(by_line):
        raise HTTPException(422, "Approve every line on the repair order")
    if current_rules().workflow.require_technician_check and not presenter_on():
        pending = [l["part_name"] for l in ro["lines"] if l.get("tech_status") != "confirmed"]
        if pending:
            raise HTTPException(422, "A technician must confirm these lines first: " + ", ".join(pending))
    token = ro["customer_token"] or secrets.token_urlsafe(6)
    with db.tx() as c:
        for a in body.approvals:
            rec = by_line[a.line_id]["recommendation"]
            if not rec:
                raise HTTPException(422, "Run PartWise before approving")
            opt = engine.option_by_id(rec["payload"], a.option_id)
            if not opt:
                raise HTTPException(422, f"Unknown option {a.option_id}")
            if rec["decision"] in ("NEW_ONLY", "WARRANTY") and a.option_id != rec["payload"]["recommended_id"]:
                raise HTTPException(422, f"{by_line[a.line_id]['part_name']}: policy does not allow an override here")
            if opt.get("exclusions"):
                raise HTTPException(422, f"Option excluded by rules: {', '.join(opt['exclusions'])}")
            overridden = a.option_id != rec["payload"]["recommended_id"]
            if overridden and not (a.override_reason or "").strip():
                raise HTTPException(422, "An override needs a reason (it is written to the audit log)")
            c.execute("UPDATE ro_lines SET approved_option=?, override_reason=?, status='approved' WHERE id=?",
                      (a.option_id, a.override_reason if overridden else None, a.line_id))
            db.audit(c, ro_id, who(body.advisor), "ADVISOR_OVERRIDE" if overridden else "ADVISOR_APPROVED",
                     {"line": a.line_id, "part": by_line[a.line_id]["part_name"], "option": a.option_id,
                      "recommended": rec["payload"]["recommended_id"], "reason": a.override_reason if overridden else None})
        link = str(request.base_url).rstrip("/") + f"/c/{token}"
        name = ro["customer"]["name"].split()[0]
        sms_body = (f"{current_rules().region.dealer_group.replace(' Group', '')}: Hi {name}, your {ro['vehicle']['make_model']} estimate ({ro_id}) is ready. "
                    f"Compare part options, see your savings & CO2 impact, and choose here: {link}")
        status = send_sms(ro["customer"]["phone"], sms_body)
        c.execute("INSERT INTO sms_outbox (ro_id, to_phone, body, link, status, created_at) VALUES (?,?,?,?,?,?)",
                  (ro_id, ro["customer"]["phone"], sms_body, f"/c/{token}", status, db.now()))
        c.execute("UPDATE repair_orders SET status='awaiting_customer', customer_token=?, approved_at=?, advisor=? WHERE id=?",
                  (token, db.now(), who(ro["advisor"]), ro_id))
        db.audit(c, ro_id, "Twilio", "SMS_SENT", {"to": "masked", "status": status})
    return ro_detail(ro_id)


# ---------------------------------------------------------------- customer app
def _customer_view(ro: dict) -> dict:
    rules = current_rules()
    if ro["status"] in ("open", "recommended"):
        return {
            "ro_id": ro["id"], "status": "reviewing", "dealer": ro["rooftop"]["name"],
            "vehicle": f"{ro['vehicle']['year']} {ro['vehicle']['make_model']}",
            "customer_first_name": ro["customer"]["name"].split()[0], "green_points": ro["customer"]["green_points"],
            "reward_threshold": rules.green_points.reward_threshold, "reward_name": rules.green_points.reward_name,
            "complaint": ro["complaint"],
            "rooftops": len(db.rows("SELECT id FROM rooftops")),
            "lines": [], "ledger": [],
        }
    out_lines = []
    for l in ro["lines"]:
        rec = l["recommendation"]
        p = rec["payload"]
        approved = engine.option_by_id(p, l["approved_option"] or p["recommended_id"])
        best_new = engine.option_by_id(p, p["best_new_id"])
        choices = [approved] if approved["id"] == best_new["id"] else [approved, best_new]
        if rec["decision"] == "NEW_RECOMMENDED":
            alt = max((o for o in p["options"] if o["eligible"] and o["condition"] != "new"),
                      key=lambda o: o["score"] or 0, default=None)
            if alt:
                choices.append(alt)
        fixed = rec["decision"] in ("NEW_ONLY", "WARRANTY")
        out_lines.append({
            "line_id": l["id"], "part": l["part_name"], "decision": rec["decision"], "fixed": fixed,
            "recommended_id": approved["id"], "chosen_id": l["chosen_option"],
            "message": rec["explanation"]["customer_message"],
            "inspected": l.get("tech_status") == "confirmed", "inspected_by": l.get("tech_by"),
            "labour_inr": p.get("labour_inr", 0), "recall": p.get("recall"), "acknowledged": bool(l.get("customer_ack")),
            "options": [{
                "id": o["id"], "kind": o["kind"], "grade": o["grade"], "price": o["price"],
                "wait_days": o["wait_days"], "warranty_months": o["warranty_months"],
                "co2_kg": o["co2_kg"], "from": o["rooftop"], "distance_km": o["distance_km"],
                "photo": o.get("photo"), "ai_summary": (o.get("ai_graded") or {}).get("summary"),
                **engine.impact_of(p, o["id"], rules),
            } for o in choices],
        })
    cust = ro["customer"]
    return {
        "ro_id": ro["id"], "status": ro["status"], "dealer": ro["rooftop"]["name"],
        "vehicle": f"{ro['vehicle']['year']} {ro['vehicle']['make_model']}",
        "customer_first_name": cust["name"].split()[0], "green_points": cust["green_points"],
        "reward_threshold": rules.green_points.reward_threshold, "reward_name": rules.green_points.reward_name,
        "billing": rules.billing.model_dump(),
        "lines": out_lines,
        "ledger": db.rows("SELECT points, co2_kg, note, created_at FROM green_ledger WHERE customer_id=? ORDER BY id DESC", (cust["id"],)),
    }


def _ro_by_token(token: str) -> dict:
    r = db.row("SELECT id FROM repair_orders WHERE customer_token=?", (token,))
    if not r and db.refresh():  # created on another serverless instance
        r = db.row("SELECT id FROM repair_orders WHERE customer_token=?", (token,))
    if not r:
        raise HTTPException(404, "This link has expired or is invalid")
    return ro_detail(r["id"])


def _preferred_lang(ro: dict) -> str:
    voice = (ro.get("diagnosis") or {}).get("voice") or {}
    return translate.VOICE_TO_LANG.get(str(voice.get("language", "")).lower(), "en")


def _localize(view: dict, lang: str) -> dict:
    """Translate the sentences on the customer page; labels are translated in the frontend."""
    if lang not in translate.LANGS:
        return view
    refs: list[tuple] = []
    for l in view["lines"]:
        refs.append((l, "message"))
        for o in l["options"]:
            if o.get("ai_summary"):
                refs.append((o, "ai_summary"))
    refs.append((view, "reward_name"))
    if view.get("summary"):
        refs.append((view, "summary"))
    texts = [d[k] for d, k in refs]
    for (d, k), t in zip(refs, translate.translate_texts(texts, lang)):
        d[k] = t
    return view


@app.get("/api/customer/{token}")
def customer_view(token: str, lang: str | None = None, preview: bool = False):
    ro = _ro_by_token(token)
    if ro["status"] == "awaiting_customer" and not ro.get("customer_viewed_at") and not preview:
        with db.tx() as c:  # first time the customer opens the estimate: tell the advisor
            c.execute("UPDATE repair_orders SET customer_viewed_at=? WHERE id=?", (db.now(), ro["id"]))
            db.audit(c, ro["id"], "Customer", "CUSTOMER_VIEWED", {})
    view = _customer_view(ro)
    view["preferred_lang"] = _preferred_lang(ro)
    langs = current_rules().region.languages
    view["languages"] = langs
    if view["preferred_lang"] not in langs:
        view["preferred_lang"] = "en"
    view["lang"] = lang if lang in langs else view["preferred_lang"]
    return _localize(view, view["lang"])


class ChooseBody(BaseModel):
    choices: dict[int, str]
    acknowledged: list[int] = []  # lines where the customer confirmed they understand the used part


@app.post("/api/customer/{token}/choose")
def customer_choose(token: str, body: ChooseBody):
    ro = _ro_by_token(token)
    if ro["status"] != "awaiting_customer":
        raise HTTPException(409, "You have already confirmed this estimate")
    rules = current_rules()
    view = {l["line_id"]: l for l in _customer_view(ro)["lines"]}
    by_line = {l["id"]: l for l in ro["lines"]}
    total_points, total_co2 = 0, 0.0
    with db.tx() as c:
        for line_id, vl in view.items():
            option_id = vl["recommended_id"] if vl["fixed"] else body.choices.get(line_id, vl["recommended_id"])
            if option_id not in {o["id"] for o in vl["options"]}:
                raise HTTPException(422, "Invalid option")
            chosen_opt = next(o for o in vl["options"] if o["id"] == option_id)
            if chosen_opt["kind"] in ("recycled", "remanufactured"):
                if line_id not in body.acknowledged:
                    raise HTTPException(422, f"Please confirm you understand the {chosen_opt['kind']} {vl['part'].lower()} before continuing")
                ack = (f"Customer acknowledged: tested {chosen_opt['kind']} part"
                       f"{' grade ' + chosen_opt['grade'] if chosen_opt.get('grade') else ''}, {chosen_opt['warranty_months']}-month written warranty")
                c.execute("UPDATE ro_lines SET customer_ack=? WHERE id=?", (ack + " · " + db.now(), line_id))
                db.audit(c, ro["id"], "Customer", "CUSTOMER_ACKNOWLEDGED", {"part": vl["part"], "statement": ack})
            line = by_line[line_id]
            p = line["recommendation"]["payload"]
            opt = engine.option_by_id(p, option_id)
            imp = engine.impact_of(p, option_id, rules)
            c.execute("UPDATE ro_lines SET chosen_option=?, status='customer_approved' WHERE id=?", (option_id, line_id))
            fee = 0
            idle_value = 0
            if opt.get("inventory_id"):
                inv = c.execute("SELECT * FROM inventory WHERE id=?", (opt["inventory_id"],)).fetchone()
                if inv is None or inv["qty"] < 1:
                    raise HTTPException(409, f"{line['part_name']}: that part was just sold to another order. Please refresh.")
                c.execute("UPDATE inventory SET qty=qty-1 WHERE id=?", (opt["inventory_id"],))
                if opt["rooftop_id"] != ro["rooftop_id"]:
                    fee = rules.logistics.transfer_fee_inr
                    c.execute("INSERT INTO transfers (ro_id, line_id, inventory_id, part_id, from_rooftop, to_rooftop, status, fee, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                              (ro["id"], line_id, opt["inventory_id"], line["part_id"], opt["rooftop_id"], ro["rooftop_id"],
                               "requested", fee, db.now()))
                    db.audit(c, ro["id"], "PartWise → ARC", "TRANSFER_REQUESTED",
                             {"part": line["part_name"], "from": opt["rooftop"], "to": ro["rooftop"]["short"], "fee": fee})
                if inv["days_in_stock"] > 365:
                    idle_value = opt["price"]
            elif opt.get("listing_id"):
                lst = c.execute("SELECT * FROM supplier_listings WHERE id=?", (opt["listing_id"],)).fetchone()
                if lst is None or lst["qty"] < 1:
                    raise HTTPException(409, f"{line['part_name']}: the supplier just sold out. Please refresh.")
                c.execute("UPDATE supplier_listings SET qty=qty-1 WHERE id=?", (opt["listing_id"],))
                c.execute("INSERT INTO supplier_orders (ro_id, line_id, listing_id, supplier_id, part_id, price, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                          (ro["id"], line_id, opt["listing_id"], opt["supplier_id"], line["part_id"], opt["price"], "ordered", db.now()))
                db.audit(c, ro["id"], "PartWise → Marketplace", "SUPPLIER_ORDER_PLACED",
                         {"part": line["part_name"], "supplier": opt["rooftop"], "price": opt["price"], "delivery_days": opt["wait_days"]})
            elif opt["id"].startswith("oem-"):
                db.audit(c, ro["id"], "PartWise → ARC", "OEM_ORDER_PLACED", {"part": line["part_name"]})
            # Learning signal: was a green part offered next to new, and did the customer take it?
            feats, accepted = None, None
            if not vl["fixed"]:
                offered = [engine.option_by_id(p, o["id"]) for o in vl["options"]]
                greens = [o for o in offered if o and o["condition"] != "new"]
                new_opt = engine.option_by_id(p, p["best_new_id"])
                if greens and new_opt:
                    g = opt if opt["condition"] != "new" else greens[0]
                    feats = learning.decision_features(g, new_opt)
                    accepted = int(opt["condition"] != "new")
            source_kind = "new" if opt["condition"] == "new" else (opt.get("supplier_kind") or "store")
            c.execute("INSERT INTO outcomes (ro_id, line_id, rooftop_id, part_id, category, decision, chosen_condition, had_alternative, savings_inr, co2_saved_kg, wait_days_saved, idle_value_moved, transfer_fee, created_at, features, accepted, make, source_kind, dealer_margin, co2_saved_low, co2_saved_high) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (ro["id"], line_id, ro["rooftop_id"], line["part_id"], line["category"], line["recommendation"]["decision"],
                       opt["condition"], int(any(o["eligible"] and o["condition"] != "new" for o in p["options"])),
                       imp["savings_inr"], imp["co2_saved_kg"], imp["wait_days_saved"], idle_value, fee, db.now(),
                       json.dumps(feats) if feats else None, accepted,
                       ro["vehicle"]["make_model"].split()[0], source_kind, opt.get("dealer_margin", 0),
                       imp["co2_saved_range"][0], imp["co2_saved_range"][1]))
            db.audit(c, ro["id"], "Customer", "CUSTOMER_CHOSE",
                     {"part": line["part_name"], "option": option_id, "type": opt["kind"], "savings_inr": imp["savings_inr"], "co2_saved_kg": imp["co2_saved_kg"]})
            db.audit(c, ro["id"], "PartWise → ARC", "ARC_WRITEBACK",
                     {"endpoint": f"PATCH /arc/v1/repair-orders/{ro['id']}/lines/{line_id}", "part_source": opt["kind"], "price": opt["price"]})
            total_points += imp["green_points"]
            total_co2 += imp["co2_saved_kg"]
        if total_points:
            c.execute("UPDATE customers SET green_points=green_points+? WHERE id=?", (total_points, ro["customer"]["id"]))
            c.execute("INSERT INTO green_ledger (customer_id, ro_id, points, co2_kg, note, created_at) VALUES (?,?,?,?,?,?)",
                      (ro["customer"]["id"], ro["id"], total_points, round(total_co2, 1), "Greener part choice", db.now()))
            db.audit(c, ro["id"], "Green Points ledger", "POINTS_AWARDED", {"points": total_points, "co2_kg": round(total_co2, 1)})
        c.execute("UPDATE repair_orders SET status='customer_approved', customer_decided_at=? WHERE id=?", (db.now(), ro["id"]))
        db.audit(c, ro["id"], "Customer", "CUSTOMER_CONFIRMED", {"points": total_points, "co2_kg": round(total_co2, 1)})
    return {"points_awarded": total_points, "co2_saved_kg": round(total_co2, 1), "view": _customer_view(ro_detail(ro["id"]))}


# ---------------------------------------------------------------- catalog / network
# ---------------------------------------------------------------- technician check
class InspectBody(BaseModel):
    status: str  # confirmed | not_needed
    note: str = ""
    checks: dict[str, bool] = {}
    technician: str = "Ravi (Technician)"


TECH_CHECKS = {
    "diagnosis": "Fault confirmed on the vehicle",
    "fitment": "Part number / fitment matches this vehicle",
    "condition": "Used part bench-tested and matches its grade",
}


def _set_tech(c, ro_id: str, line: dict, body: InspectBody):
    c.execute("UPDATE ro_lines SET tech_status='confirmed', tech_note=?, tech_checks=?, tech_by=?, tech_at=? WHERE id=?",
              (body.note[:300], json.dumps(body.checks), who(body.technician), db.now(), line["id"]))
    db.audit(c, ro_id, who(body.technician), "TECH_CONFIRMED", {"line": line["id"], "part": line["part_name"], "checks": body.checks, "note": body.note})


@app.post("/api/ros/{ro_id}/lines/{line_id}/inspect")
def inspect_line(ro_id: str, line_id: int, body: InspectBody):
    """Technician confirms a line after inspecting the car, or removes a part that isn't needed."""
    _editable(ro_id)
    line = db.row("SELECT l.*, p.name AS part_name FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE l.id=? AND l.ro_id=?", (line_id, ro_id))
    if not line:
        raise HTTPException(404, "Line not found")
    if body.status == "not_needed":
        with db.tx() as c:
            db.audit(c, ro_id, who(body.technician), "TECH_REJECTED_LINE", {"part": line["part_name"], "note": body.note})
        return delete_line(ro_id, line_id)
    if body.status != "confirmed":
        raise HTTPException(422, "status must be confirmed or not_needed")
    if not body.checks.get("diagnosis"):
        raise HTTPException(422, "Confirm the fault on the vehicle before confirming the line")
    with db.tx() as c:
        _set_tech(c, ro_id, line, body)
    return ro_detail(ro_id)


@app.post("/api/ros/{ro_id}/inspect-all")
def inspect_all(ro_id: str, body: InspectBody):
    """Confirm every pending line in one go (all checks ticked)."""
    _editable(ro_id)
    lines = db.rows("SELECT l.*, p.name AS part_name FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE l.ro_id=? AND (l.tech_status IS NULL OR l.tech_status!='confirmed')", (ro_id,))
    body.checks = {k: True for k in TECH_CHECKS}
    with db.tx() as c:
        for line in lines:
            _set_tech(c, ro_id, line, body)
    return ro_detail(ro_id)


@app.get("/api/tech-checks")
def tech_checks():
    return TECH_CHECKS


# ---------------------------------------------------------------- idle-stock matching
@app.get("/api/idle-matches")
def idle_matches():
    """Parts sitting unsold for 12+ months that fit a repair order waiting today."""
    rules = current_rules()
    rr = rules.recycled
    roofs = {r["id"]: r for r in db.rows("SELECT * FROM rooftops")}
    out = []
    ros = db.rows("SELECT r.*, v.make_model, v.year, c.name AS customer FROM repair_orders r JOIN vehicles v ON v.id=r.vehicle_id "
                  "JOIN customers c ON c.id=v.customer_id WHERE r.status IN ('open','recommended')")
    for ro in ros:
        vctx = engine.vehicle_context(get_vehicle(ro["vehicle_id"]))
        if vctx["age_years"] < rr.young_car_years:
            continue
        home = roofs[ro["rooftop_id"]]
        for l in db.rows("SELECT l.id, l.part_id, p.name, p.category, p.safety_critical, p.new_price FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE l.ro_id=?", (ro["id"],)):
            if l["safety_critical"] or l["category"] in rules.safety.new_only_categories:
                continue
            covered = (vctx["factory_warranty_active"] and l["category"] not in rules.warranty.factory_excluded_categories) or \
                      (vctx["ext_warranty_active"] and l["category"] in vctx["ext_warranty_categories"])
            if covered:  # warranty jobs use OEM-approved new parts
                continue
            for s in db.rows("SELECT * FROM inventory WHERE part_id=? AND qty>0 AND condition!='new' AND days_in_stock>365", (l["part_id"],)):
                km = 0.0 if s["rooftop_id"] == home["id"] else engine.road_km(home, roofs[s["rooftop_id"]])
                if km > rr.max_transfer_km or (s["grade"] and GRADE_ORDER[s["grade"]] < GRADE_ORDER[rr.min_grade]) \
                        or s["warranty_months"] < rr.min_warranty_months or s["price"] >= l["new_price"]:
                    continue
                out.append({"ro_id": ro["id"], "status": ro["status"], "customer": ro["customer"], "vehicle": f"{ro['year']} {ro['make_model']}",
                            "source": ro.get("source"), "part": l["name"], "inventory_id": s["id"], "rooftop": roofs[s["rooftop_id"]]["short"],
                            "distance_km": km, "condition": s["condition"], "grade": s["grade"], "price": s["price"],
                            "new_price": l["new_price"], "savings": l["new_price"] - s["price"], "days_in_stock": s["days_in_stock"]})
    out.sort(key=lambda m: -m["days_in_stock"] * m["price"])
    return {"matches": out, "idle_value": sum(m["price"] for m in out), "count": len(out)}


# ---------------------------------------------------------------- marketplace
@app.get("/api/marketplace")
def marketplace():
    sups = db.rows("SELECT * FROM suppliers ORDER BY kind DESC, rating DESC")
    for s in sups:
        s["listings"] = db.row("SELECT COUNT(*) AS n, COALESCE(SUM(qty),0) AS units FROM supplier_listings WHERE supplier_id=? AND qty>0", (s["id"],))
        s["orders"] = db.row("SELECT COUNT(*) AS n, COALESCE(SUM(price),0) AS value FROM supplier_orders WHERE supplier_id=?", (s["id"],))
    listings = db.rows("SELECT l.*, p.name AS part_name, p.new_price, s.name AS supplier_name, s.kind FROM supplier_listings l "
                       "JOIN parts p ON p.id=l.part_id JOIN suppliers s ON s.id=l.supplier_id ORDER BY p.name")
    orders = db.rows("SELECT o.*, p.name AS part_name, s.name AS supplier_name FROM supplier_orders o JOIN parts p ON p.id=o.part_id "
                     "JOIN suppliers s ON s.id=o.supplier_id ORDER BY o.id DESC LIMIT 20")
    active = [s for s in sups if s["active"]]
    return {"suppliers": sups, "listings": listings, "orders": orders,
            "listing_fees_month": sum(s["listing_fee_month"] for s in active),
            "rules": current_rules().marketplace.model_dump()}


class ListingBody(BaseModel):
    supplier_id: str
    part_id: str
    condition: str
    grade: str
    price: int = Field(gt=0)
    warranty_months: int = Field(ge=0, le=60)
    qty: int = Field(ge=1, le=500)


@app.post("/api/marketplace/listings")
def add_listing(body: ListingBody):
    """Supplier portal: list remanufactured or recycled stock for every dealer in the group."""
    sup = db.row("SELECT * FROM suppliers WHERE id=?", (body.supplier_id,))
    part = db.row("SELECT * FROM parts WHERE id=?", (body.part_id,))
    if not sup or not part:
        raise HTTPException(422, "Unknown supplier or part")
    if part["safety_critical"] or part["category"] in current_rules().safety.new_only_categories:
        raise HTTPException(422, "Safety-critical parts can't be listed as used (SAFETY-01)")
    if body.condition not in ("recycled", "remanufactured") or body.grade not in ("A", "B", "C"):
        raise HTTPException(422, "Only grade A, B or C recycled/remanufactured parts can be listed")
    if body.price >= part["new_price"]:
        raise HTTPException(422, "A listed part must cost less than new")
    with db.tx() as c:
        c.execute("INSERT INTO supplier_listings (supplier_id, part_id, condition, grade, price, warranty_months, qty, created_at) VALUES (?,?,?,?,?,?,?,?)",
                  (body.supplier_id, body.part_id, body.condition, body.grade, body.price, body.warranty_months, body.qty, db.now()))
        db.audit(c, None, sup["name"], "SUPPLIER_LISTING_ADDED", {"part": part["name"], "price": body.price, "qty": body.qty})
    return marketplace()


@app.post("/api/marketplace/suppliers/{sid}/toggle")
def toggle_supplier(sid: str):
    s = db.row("SELECT * FROM suppliers WHERE id=?", (sid,))
    if not s:
        raise HTTPException(404, "Unknown supplier")
    with db.tx() as c:
        c.execute("UPDATE suppliers SET active=? WHERE id=?", (0 if s["active"] else 1, sid))
        db.audit(c, None, who("Dealer admin"), "SUPPLIER_TOGGLED", {"supplier": s["name"], "active": not s["active"]})
    return marketplace()


# ---------------------------------------------------------------- ESG / CO2 report
@app.get("/api/report")
def esg_report(days: int = 90, make: str | None = None):
    """CO2 and circularity report for a dealer group or a carmaker partner (filter by make)."""
    days = max(7, min(days, 365))
    since = (datetime.now() - timedelta(days=days)).isoformat()
    q, args = "SELECT * FROM outcomes WHERE created_at>=?", [since]
    if make:
        q += " AND make=?"
        args.append(make)
    rows = db.rows(q, args)
    green = [r for r in rows if r["chosen_condition"] != "new"]
    with_alt = [r for r in rows if r["had_alternative"]]
    rules = current_rules()
    roofs = {r["id"]: r["name"] for r in db.rows("SELECT * FROM rooftops")}

    def group(key):
        g = defaultdict(lambda: {"co2": 0.0, "parts": 0, "savings": 0, "lines": 0})
        for r in rows:
            k = key(r) or "Unknown"
            g[k]["lines"] += 1
            if r["chosen_condition"] != "new":
                g[k]["co2"] += r["co2_saved_kg"]
                g[k]["parts"] += 1
                g[k]["savings"] += r["savings_inr"]
        return sorted([{"name": k, **{kk: (round(vv, 1) if isinstance(vv, float) else vv) for kk, vv in v.items()}} for k, v in g.items()],
                      key=lambda x: -x["co2"])

    monthly = defaultdict(float)
    for r in green:
        monthly[r["created_at"][:7]] += r["co2_saved_kg"]
    sources = defaultdict(int)
    for r in green:
        sources[r.get("source_kind") or "store"] += 1
    return {
        "dealer_group": rules.region.dealer_group,
        "prepared_for": f"{make} (carmaker partner)" if make else f"{rules.region.dealer_group} (dealer group)",
        "reporting": rules.region.reporting,
        "co2_range": {"remanufactured": rules.co2.remanufactured_range, "recycled": rules.co2.recycled_range},
        "period": {"from": since[:10], "to": datetime.now().date().isoformat(), "days": days},
        "generated_at": db.now(),
        "rules_version": rules.version,
        "totals": {
            "co2_avoided_kg": round(sum(r["co2_saved_kg"] for r in rows), 1),
            "co2_avoided_low": round(sum(r["co2_saved_low"] if r.get("co2_saved_low") is not None else r["co2_saved_kg"] for r in rows), 1),
            "co2_avoided_high": round(sum(r["co2_saved_high"] if r.get("co2_saved_high") is not None else r["co2_saved_kg"] for r in rows), 1),
            "co2_per_green_part": round(sum(r["co2_saved_kg"] for r in green) / len(green), 1) if green else 0,
            "parts_reused": len(green),
            "remanufactured": sum(1 for r in green if r["chosen_condition"] == "remanufactured"),
            "recycled": sum(1 for r in green if r["chosen_condition"] == "recycled"),
            "lines_analyzed": len(rows),
            "uptake": round(len(green) / len(with_alt), 3) if with_alt else 0,
            "customer_savings_inr": sum(r["savings_inr"] for r in rows),
            "idle_stock_recovered_inr": sum(r["idle_value_moved"] for r in rows),
            "safety_lines_new_only": sum(1 for r in rows if r["decision"] == "NEW_ONLY"),
        },
        "by_rooftop": group(lambda r: roofs.get(r["rooftop_id"])),
        "by_category": group(lambda r: r["category"]),
        "by_make": group(lambda r: r.get("make")),
        "by_source": dict(sources),
        "monthly_co2": [{"month": k, "co2": round(v, 1)} for k, v in sorted(monthly.items())],
        "makes": [r["make"] for r in db.rows("SELECT DISTINCT make FROM outcomes WHERE make IS NOT NULL ORDER BY make")],
        "methodology": {
            "remanufactured_factor": rules.co2.remanufactured_factor,
            "remanufactured_by_part": rules.co2.remanufactured_by_part,
            "recycled_factor": rules.co2.recycled_factor,
            "transport_kg_per_km": rules.co2.transport_kg_per_km,
            "oem_logistics_kg": rules.co2.oem_logistics_kg,
        },
    }


# ---------------------------------------------------------------- live alerts
ALERT_EVENTS = ("ONLINE_BOOKING", "INSPECTION_COMPLETED", "CUSTOMER_VIEWED", "CUSTOMER_CONFIRMED", "CLAIM_LOGGED", "ADVISOR_APPROVED")


def _alert_text(e: dict) -> str:
    d = json.loads(e["detail"] or "{}")
    ro = e["ro_id"] or ""
    return {
        "ONLINE_BOOKING": f"New online booking {ro}: a car is waiting for inspection",
        "INSPECTION_COMPLETED": f"{e['actor']} finished inspecting {ro}",
        "CUSTOMER_VIEWED": f"The customer opened the estimate for {ro}",
        "CUSTOMER_CONFIRMED": f"The customer confirmed {ro}" + (f" · +{d.get('points')} Green Points" if d.get("points") else ""),
        "CLAIM_LOGGED": f"Comeback logged on {ro}: {d.get('part', '')}",
        "ADVISOR_APPROVED": f"{e['actor']} sent the estimate for {ro} to the customer",
    }.get(e["event"], e["event"])


@app.get("/api/events")
def events(after: int | None = None):
    """Alert feed for the advisor and technician screens. First call returns only the cursor."""
    last = db.row("SELECT COALESCE(MAX(id), 0) AS m FROM audit_log")["m"]
    if after is None:
        return {"last_id": last, "events": []}
    q = ",".join("?" * len(ALERT_EVENTS))
    rows = db.rows(f"SELECT * FROM audit_log WHERE id>? AND event IN ({q}) ORDER BY id LIMIT 30", (after, *ALERT_EVENTS))
    seen, out = set(), []
    for e in rows:
        key = (e["event"], e["ro_id"])
        if key in seen:  # one alert per repair order per kind (approvals are logged per line)
            continue
        seen.add(key)
        out.append({"id": e["id"], "ts": e["ts"], "ro_id": e["ro_id"], "event": e["event"], "text": _alert_text(e)})
    return {"last_id": last, "events": out}


# ---------------------------------------------------------------- technician bay mode
@app.get("/api/bay")
def bay():
    """Cars the technician still has to look at: awaiting inspection, or lines not yet confirmed."""
    out = []
    for r in db.rows("SELECT r.*, v.make_model, v.year, v.km FROM repair_orders r JOIN vehicles v ON v.id=r.vehicle_id "
                     "WHERE r.status IN ('open','recommended') ORDER BY r.created_at"):
        lines = db.rows("SELECT l.id, l.tech_status, p.name FROM ro_lines l JOIN parts p ON p.id=l.part_id WHERE l.ro_id=?", (r["id"],))
        pending = [l for l in lines if l["tech_status"] != "confirmed"]
        needs_inspection = awaiting_inspection(r)
        if not needs_inspection and not pending:
            continue
        out.append({"ro_id": r["id"], "vehicle": f"{r['year']} {r['make_model']}", "km": r["km"], "complaint": r["complaint"],
                    "source": r.get("source"), "awaiting_inspection": needs_inspection, "lines": len(lines),
                    "pending_lines": len(pending), "created_at": r["created_at"],
                    "photos": db.row("SELECT COUNT(*) AS n FROM ro_photos WHERE ro_id=?", (r["id"],))["n"]})
    return out


class PhotoBody(BaseModel):
    image: str
    note: str = Field(default="", max_length=200)
    line_id: int | None = None


@app.post("/api/ros/{ro_id}/photos")
def add_ro_photo(ro_id: str, body: PhotoBody):
    """Technician photographs the fault on the car; the advisor sees it on the repair order."""
    _editable(ro_id)
    mime, raw = _decode_image(body.image)
    with db.tx() as c:
        c.execute("INSERT INTO ro_photos (ro_id, line_id, mime, data, note, taken_by, created_at) VALUES (?,?,?,?,?,?,?)",
                  (ro_id, body.line_id, mime, raw, body.note.strip(), who("Technician"), db.now()))
        db.audit(c, ro_id, who("Technician"), "INSPECTION_PHOTO", {"note": body.note})
    return ro_detail(ro_id)


@app.get("/api/ros/{ro_id}/photos/{pid}", include_in_schema=False)
def ro_photo(ro_id: str, pid: int):
    r = db.row("SELECT mime, data FROM ro_photos WHERE id=? AND ro_id=?", (pid, ro_id))
    if not r:
        raise HTTPException(404, "No photo")
    return Response(content=r["data"], media_type=r["mime"], headers={"Cache-Control": "private, max-age=3600"})


# ---------------------------------------------------------------- warranty comebacks & reliability
@app.get("/api/fitted")
def fitted_parts(q: str = ""):
    """Parts fitted through PartWise (live jobs), to log a comeback against."""
    rows = db.rows("SELECT o.id, o.ro_id, o.part_id, o.chosen_condition, o.source_kind, o.created_at, o.make, p.name AS part_name "
                   "FROM outcomes o JOIN parts p ON p.id=o.part_id WHERE o.line_id IS NOT NULL ORDER BY o.id DESC LIMIT 100")
    ql = q.strip().lower()
    return [r for r in rows if not ql or ql in r["ro_id"].lower() or ql in r["part_name"].lower()][:30]


class ClaimBody(BaseModel):
    outcome_id: int
    reason: str = Field(min_length=3, max_length=200)
    resolution: str = "Replaced under warranty"
    cost: int = Field(default=0, ge=0)


@app.post("/api/claims")
def log_claim(body: ClaimBody):
    o = db.row("SELECT o.*, p.name AS part_name FROM outcomes o JOIN parts p ON p.id=o.part_id WHERE o.id=?", (body.outcome_id,))
    if not o:
        raise HTTPException(404, "Fitted part not found")
    if body.resolution not in ("Replaced under warranty", "Repaired", "No fault found"):
        raise HTTPException(422, "resolution must be: Replaced under warranty, Repaired or No fault found")
    with db.tx() as c:
        c.execute("INSERT INTO part_claims (outcome_id, ro_id, part_id, make, condition, source_kind, fitted_at, claimed_at, reason, resolution, cost, logged_by, simulated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,0)",
                  (o["id"], o["ro_id"], o["part_id"], o.get("make"), o["chosen_condition"], o.get("source_kind"), o["created_at"],
                   db.now(), body.reason.strip(), body.resolution, body.cost, who("Staff")))
        db.audit(c, o["ro_id"], who("Staff"), "CLAIM_LOGGED", {"part": o["part_name"], "condition": o["chosen_condition"], "reason": body.reason})
    return {"ok": True}


@app.get("/api/claims")
def list_claims():
    return db.rows("SELECT c.*, p.name AS part_name FROM part_claims c JOIN parts p ON p.id=c.part_id ORDER BY c.claimed_at DESC LIMIT 60")


def _reliability(make: str | None = None, days: int = 365) -> dict:
    since = (datetime.now() - timedelta(days=days)).isoformat()
    mf, args = ("AND o.make=?", [make]) if make else ("", [])
    fitted = db.rows(f"SELECT o.id, o.chosen_condition, o.category, o.line_id FROM outcomes o WHERE o.created_at>=? "
                     f"AND o.decision!='WARRANTY' {mf}", (since, *args))
    claims = db.rows(f"SELECT c.*, o.category FROM part_claims c JOIN outcomes o ON o.id=c.outcome_id "
                     f"WHERE o.created_at>=? AND o.decision!='WARRANTY' {mf}", (since, *args))
    def block(cond):
        f = [x for x in fitted if x["chosen_condition"] == cond]
        cl = [x for x in claims if x["condition"] == cond]
        real = [x for x in cl if not x["simulated"]]
        return {"fitted": len(f), "claims": len(cl), "rate": round(len(cl) / len(f), 4) if f else None,
                "real_claims": len(real), "no_fault": sum(1 for x in cl if x["resolution"] == "No fault found")}
    by_cat = defaultdict(lambda: {"fitted": 0, "claims": 0})
    for x in fitted:
        if x["chosen_condition"] != "new":
            by_cat[x["category"]]["fitted"] += 1
    for x in claims:
        if x["condition"] != "new":
            by_cat[x["category"]]["claims"] += 1
    return {
        "days": days, "make": make,
        "by_condition": {c: block(c) for c in ("new", "remanufactured", "recycled")},
        "green_by_category": sorted([{"category": k, **v, "rate": round(v["claims"] / v["fitted"], 4) if v["fitted"] else None}
                                     for k, v in by_cat.items()], key=lambda r: -(r["fitted"])),
        "simulated_claims": sum(1 for x in claims if x["simulated"]),
        "real_claims": sum(1 for x in claims if not x["simulated"]),
    }


@app.get("/api/reliability")
def reliability(days: int = 365):
    u = CURRENT_USER.get() or {}
    return _reliability(u.get("s") if u.get("r") == "oem" else None, max(30, min(days, 730)))


# ---------------------------------------------------------------- carmaker partner portal
@app.get("/api/oem")
def oem_portal(days: int = 365):
    u = CURRENT_USER.get() or {}
    make = u.get("s")
    if not make:
        raise HTTPException(403, "No carmaker assigned to this account")
    days = max(30, min(days, 730))
    since = (datetime.now() - timedelta(days=days)).isoformat()
    rows = db.rows("SELECT o.*, p.name AS part_name, p.new_price FROM outcomes o JOIN parts p ON p.id=o.part_id "
                   "WHERE o.make=? AND o.created_at>=?", (make, since))
    green = [r for r in rows if r["chosen_condition"] != "new"]
    oem_reman = [r for r in green if r.get("source_kind") == "oem"]
    roofs = {r["id"]: r["short"] for r in db.rows("SELECT id, short FROM rooftops")}
    by_store = defaultdict(lambda: {"lines": 0, "green": 0, "oem": 0})
    for r in rows:
        b = by_store[roofs.get(r["rooftop_id"], r["rooftop_id"])]
        b["lines"] += 1
        b["green"] += r["chosen_condition"] != "new"
        b["oem"] += r.get("source_kind") == "oem"
    demand = defaultdict(lambda: {"green": 0, "oem": 0, "part_id": None})
    for r in green:
        d = demand[r["part_name"]]
        d["green"] += 1
        d["oem"] += r.get("source_kind") == "oem"
        d["part_id"] = r["part_id"]
    listed = {r["part_id"] for r in db.rows("SELECT DISTINCT l.part_id FROM supplier_listings l JOIN suppliers s ON s.id=l.supplier_id WHERE s.kind='oem'")}
    recalls = db.rows("SELECT * FROM recalls WHERE make_model LIKE ?", (make + "%",))
    return {
        "make": make, "days": days, "dealer_group": current_rules().region.dealer_group,
        "totals": {
            "lines": len(rows), "green_parts": len(green), "carmaker_reman": len(oem_reman),
            "carmaker_share_of_green": round(len(oem_reman) / len(green), 3) if green else 0,
            "uptake": round(len(green) / max(1, sum(1 for r in rows if r["had_alternative"])), 3),
            "co2_avoided_kg": round(sum(r["co2_saved_kg"] for r in rows), 1),
            "customer_savings": sum(r["savings_inr"] for r in rows),
            # Estimated at what the dealer pays the carmaker: retail price minus the dealer's reman margin.
            "carmaker_reman_revenue": int(round(sum((r["new_price"] - r["savings_inr"]) * (1 - current_rules().dealer.oem_exchange_margin) for r in oem_reman))),
            "carmaker_reman_retail": sum(r["new_price"] - r["savings_inr"] for r in oem_reman),
        },
        "by_store": [{"store": k, **v, "green_share": round(v["green"] / v["lines"], 3) if v["lines"] else 0} for k, v in by_store.items()],
        "parts": sorted([{"part": k, **v, "in_carmaker_catalogue": v["part_id"] in listed} for k, v in demand.items()], key=lambda x: -x["green"])[:12],
        "catalogue_gaps": [k for k, v in sorted(demand.items(), key=lambda kv: -kv[1]["green"]) if v["part_id"] not in listed][:6],
        "recalls": [{k: r[k] for k in ("id", "make_model", "year_from", "year_to", "title")} for r in recalls],
        "reliability": _reliability(make, days),
    }


# ---------------------------------------------------------------- photo grading
IMG_RE = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)$")
MAX_IMG_BYTES = 1_500_000


def _decode_image(data_url: str) -> tuple[str, bytes]:
    m = IMG_RE.match(data_url or "")
    if not m:
        raise HTTPException(422, "Photos must be JPEG, PNG or WebP")
    raw = base64.b64decode(m.group(2))
    if len(raw) > MAX_IMG_BYTES:
        raise HTTPException(422, "Photo too large: keep each under 1.5 MB")
    return m.group(1), raw


class GradeBody(BaseModel):
    part_id: str
    condition: str = "recycled"
    images: list[str] = Field(min_length=1, max_length=3)


@app.post("/api/grade")
def grade_photos(body: GradeBody):
    """AI grades a used part from 1-3 photos; rules decide what may be done with it."""
    if body.condition not in ("recycled", "remanufactured"):
        raise HTTPException(422, "condition must be recycled or remanufactured")
    part = db.row("SELECT * FROM parts WHERE id=?", (body.part_id,))
    if not part:
        raise HTTPException(422, "Unknown part")
    for u in body.images:
        _decode_image(u)
    if not grading.available():
        raise HTTPException(503, "Photo grading needs an AI key with a vision model")
    try:
        result = grading.grade(body.images, part, body.condition, current_rules())
    except llm.LLMError as e:
        raise HTTPException(502, f"Vision model error: {e}")
    with db.tx() as c:
        db.audit(c, None, "AI grader", "PHOTO_GRADED", {"part": part["name"], "ai_grade": result["ai_grade"], "grade": result["grade"],
                                                       "confidence": result["confidence"], "checks": [k["rule"] for k in result["checks"]]})
    return result


class StockBody(BaseModel):
    rooftop_id: str
    part_id: str
    condition: str
    grade: str
    price: int = Field(gt=0)
    warranty_months: int = Field(ge=0, le=60)
    source: str = "Trade-in salvage"
    photo: str
    grading: dict
    graded_by: str = "Parts clerk"


@app.post("/api/inventory")
def add_stock(body: StockBody):
    """Put a graded used part into stock, with its photo and the AI grading attached."""
    part = db.row("SELECT * FROM parts WHERE id=?", (body.part_id,))
    if not part or not db.row("SELECT 1 AS x FROM rooftops WHERE id=?", (body.rooftop_id,)):
        raise HTTPException(422, "Unknown part or rooftop")
    rules = current_rules()
    if part["safety_critical"] or part["category"] in rules.safety.new_only_categories:
        raise HTTPException(422, "Safety-critical parts are never stocked for fitting (SAFETY-01)")
    if body.condition not in ("recycled", "remanufactured") or body.grade not in ("A", "B", "C"):
        raise HTTPException(422, "Only grade A, B or C recycled/remanufactured parts can be stocked")
    if body.grading.get("grade") == "REJECT":
        raise HTTPException(422, "The AI rejected this part; it can't be stocked")
    if body.price >= part["new_price"]:
        raise HTTPException(422, "A used part must cost less than new")
    mime, raw = _decode_image(body.photo)
    ai_grade = body.grading.get("ai_grade")
    with db.tx() as c:
        cur = c.execute("INSERT INTO inventory (rooftop_id, part_id, condition, grade, qty, price, warranty_months, days_in_stock, source) VALUES (?,?,?,?,?,?,?,?,?)",
                        (body.rooftop_id, body.part_id, body.condition, body.grade, 1, body.price, body.warranty_months, 0, body.source))
        inv_id = cur.lastrowid
        keep = {k: body.grading.get(k) for k in ("ai_grade", "grade", "confidence", "summary", "defects", "positives", "model")}
        keep["final_grade"] = body.grade
        c.execute("INSERT INTO part_photos VALUES (?,?,?,?,?)", (inv_id, mime, raw, json.dumps(keep, ensure_ascii=False), db.now()))
        db.audit(c, None, who(body.graded_by), "PART_STOCKED", {"inventory_id": inv_id, "part": part["name"], "rooftop": body.rooftop_id,
                                                           "ai_grade": ai_grade, "final_grade": body.grade,
                                                           "human_override": ai_grade not in (None, body.grade), "price": body.price})
    return {"inventory_id": inv_id, "photo": f"/api/inventory/{inv_id}/photo"}


@app.get("/api/inventory/{inv_id}/photo", include_in_schema=False)
def stock_photo(inv_id: int):
    r = db.row("SELECT mime, data FROM part_photos WHERE inventory_id=?", (inv_id,))
    if not r and db.refresh():
        r = db.row("SELECT mime, data FROM part_photos WHERE inventory_id=?", (inv_id,))
    if not r:
        raise HTTPException(404, "No photo")
    return Response(content=r["data"], media_type=r["mime"], headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/graded")
def graded_parts():
    rows = db.rows(
        "SELECT i.id, i.rooftop_id, i.part_id, i.condition, i.grade, i.price, i.warranty_months, i.qty, ph.grading, ph.created_at, "
        "p.name AS part_name, p.new_price, r.short AS rooftop FROM part_photos ph JOIN inventory i ON i.id=ph.inventory_id "
        "JOIN parts p ON p.id=i.part_id JOIN rooftops r ON r.id=i.rooftop_id ORDER BY ph.created_at DESC LIMIT 30")
    for r in rows:
        r["grading"] = json.loads(r["grading"] or "{}")
        r["photo"] = f"/api/inventory/{r['id']}/photo"
    return rows


@app.get("/api/catalog")
def catalog():
    return db.rows("SELECT * FROM parts ORDER BY name")


@app.get("/api/vehicles")
def vehicles():
    vs = db.rows("SELECT v.*, c.name AS customer_name FROM vehicles v JOIN customers c ON c.id=v.customer_id ORDER BY c.name")
    for v in vs:
        v["ext_warranty_categories"] = json.loads(v["ext_warranty_categories"] or "[]")
    return vs


@app.get("/api/network")
def network():
    home = home_rooftop()
    roofs = db.rows("SELECT * FROM rooftops")
    inv = db.rows("SELECT i.*, p.name AS part_name, p.category, p.new_price FROM inventory i JOIN parts p ON p.id=i.part_id WHERE qty>0")
    out = []
    for r in roofs:
        mine = [i for i in inv if i["rooftop_id"] == r["id"]]
        idle = [i for i in mine if i["days_in_stock"] > 365]
        out.append({
            **r, "distance_km": 0 if r["id"] == home["id"] else engine.road_km(home, r),
            "units": sum(i["qty"] for i in mine),
            "units_by_condition": {k: sum(i["qty"] for i in mine if i["condition"] == k) for k in ("new", "remanufactured", "recycled")},
            "stock_value": sum(i["qty"] * i["price"] for i in mine),
            "idle_value": sum(i["qty"] * i["price"] for i in idle),
            "idle_items": sorted(idle, key=lambda i: -i["qty"] * i["price"])[:5],
        })
    transfers = db.rows("SELECT t.*, p.name AS part_name FROM transfers t JOIN parts p ON p.id=t.part_id ORDER BY t.id DESC")
    return {"home": home, "rooftops": out, "inventory": inv, "transfers": transfers,
            "max_transfer_km": current_rules().recycled.max_transfer_km}


# ---------------------------------------------------------------- dashboard
@app.get("/api/dashboard")
def dashboard(days: int = 90):
    since = (datetime.now() - timedelta(days=days)).isoformat()
    rows = db.rows("SELECT * FROM outcomes WHERE created_at>=? ORDER BY created_at", (since,))
    green = [r for r in rows if r["chosen_condition"] != "new"]
    with_alt = [r for r in rows if r["had_alternative"]]
    weekly: dict[str, dict] = defaultdict(lambda: {"co2": 0.0, "savings": 0, "lines": 0, "green": 0, "days": set()})
    for r in rows:
        d = datetime.fromisoformat(r["created_at"])
        wk = (d - timedelta(days=d.weekday())).date().isoformat()
        w = weekly[wk]
        w["co2"] += r["co2_saved_kg"]
        w["savings"] += r["savings_inr"]
        w["lines"] += 1
        w["green"] += r["chosen_condition"] != "new"
        w["days"].add(d.date())
    roofs = {r["id"]: r["short"] for r in db.rows("SELECT * FROM rooftops")}
    by_roof = defaultdict(lambda: {"co2": 0.0, "savings": 0, "alt": 0, "green": 0})
    by_cat = defaultdict(lambda: {"co2": 0.0, "count": 0})
    mix = defaultdict(int)
    for r in rows:
        b = by_roof[roofs.get(r["rooftop_id"], r["rooftop_id"])]
        b["co2"] += r["co2_saved_kg"]
        b["savings"] += r["savings_inr"]
        b["alt"] += r["had_alternative"]
        b["green"] += r["chosen_condition"] != "new"
        if r["chosen_condition"] != "new":
            by_cat[r["category"]]["co2"] += r["co2_saved_kg"]
            by_cat[r["category"]]["count"] += 1
        mix[r["decision"]] += 1
    n_roofs = len(roofs)
    transfer_fees = sum(r["transfer_fee"] for r in rows)
    months = max(days / 30, 1)
    return {
        "days": days,
        "kpis": {
            "lines_analyzed": len(rows),
            "co2_saved_kg": round(sum(r["co2_saved_kg"] for r in rows), 1),
            "co2_saved_low": round(sum(r["co2_saved_low"] if r.get("co2_saved_low") is not None else r["co2_saved_kg"] for r in rows), 1),
            "co2_saved_high": round(sum(r["co2_saved_high"] if r.get("co2_saved_high") is not None else r["co2_saved_kg"] for r in rows), 1),
            "co2_per_green_part": round(sum(r["co2_saved_kg"] for r in green) / len(green), 1) if green else 0,
            "customer_savings_inr": sum(r["savings_inr"] for r in rows),
            "recycled_uptake": round(len(green) / len(with_alt), 3) if with_alt else 0,
            "wait_days_avoided": sum(r["wait_days_saved"] for r in rows),
            "idle_value_moved": sum(r["idle_value_moved"] for r in rows),
            "dealer_margin_inr": sum(r.get("dealer_margin") or 0 for r in rows),
            "avg_margin_green_inr": round(sum(r.get("dealer_margin") or 0 for r in green) / len(green)) if green else 0,
            "avg_margin_new_inr": round(sum(r.get("dealer_margin") or 0 for r in [x for x in rows if x["chosen_condition"] == "new" and x["decision"] != "WARRANTY"])
                                        / max(1, len([x for x in rows if x["chosen_condition"] == "new" and x["decision"] != "WARRANTY"]))),
            "savings_per_ro_line": round(sum(r["savings_inr"] for r in green) / len(green)) if green else 0,
            "green_parts_fitted": len(green),
        },
        "weekly": [{"week": k, "co2": round(v["co2"], 1), "co2_per_day": round(v["co2"] / len(v["days"]), 1), "savings": v["savings"], "lines": v["lines"],
                    "uptake": round(v["green"] / v["lines"], 3) if v["lines"] else 0} for k, v in sorted(weekly.items())],
        "by_rooftop": [{"rooftop": k, "co2": round(v["co2"], 1), "savings": v["savings"],
                        "uptake": round(v["green"] / v["alt"], 3) if v["alt"] else 0} for k, v in by_roof.items()],
        "by_category": sorted([{"category": k, "co2": round(v["co2"], 1), "count": v["count"]} for k, v in by_cat.items()], key=lambda x: -x["co2"]),
        "decision_mix": [{"decision": k, "count": v} for k, v in mix.items()],
        "tekion_revenue": {
            "subscription_inr": int(current_rules().region.subscription_per_rooftop_month * n_roofs * months),
            "transfer_fees_inr": transfer_fees,
            "rooftops": n_roofs,
            "per_rooftop_month": current_rules().region.subscription_per_rooftop_month,
            "listing_fees_inr": int(sum(s["listing_fee_month"] for s in db.rows("SELECT listing_fee_month FROM suppliers WHERE active=1")) * months),
            "suppliers": len(db.rows("SELECT id FROM suppliers WHERE active=1")),
        },
        "recent": db.rows("SELECT o.*, p.name AS part_name FROM outcomes o JOIN parts p ON p.id=o.part_id WHERE line_id IS NOT NULL ORDER BY o.id DESC LIMIT 10"),
    }


# ---------------------------------------------------------------- rules
@app.get("/api/rules")
def get_rules():
    r = db.row("SELECT * FROM rules_versions ORDER BY version DESC LIMIT 1")
    return {**r, "parsed": parse_rules(r["yaml"]).model_dump(),
            "history": db.rows("SELECT version, created_at, author, note FROM rules_versions ORDER BY version DESC")}


class RulesBody(BaseModel):
    yaml: str
    author: str = "Dealer admin"
    note: str = ""


def publish_rules(body: RulesBody):
    """Not exposed over HTTP: rules are changed by head office in the rules file, never through the app."""
    try:
        parsed = parse_rules(body.yaml)
    except ValidationError as e:
        raise HTTPException(422, "; ".join(f"{'.'.join(map(str, er['loc']))}: {er['msg']}" for er in e.errors()))
    except Exception as e:
        raise HTTPException(422, f"Invalid YAML: {e}")
    last = db.row("SELECT MAX(version) AS v FROM rules_versions")["v"]
    version = last + 1
    text = set_version(body.yaml, version)
    with db.tx() as c:
        c.execute("INSERT INTO rules_versions VALUES (?,?,?,?,?)", (version, text, db.now(), who(body.author), body.note or parsed.note))
        db.audit(c, None, who(body.author), "RULES_PUBLISHED", {"version": version, "note": body.note})
    return get_rules()


@app.get("/api/learning")
def learning_report():
    """What customers' accept/decline decisions say about the scoring weights."""
    return learning.analyse(current_rules().scoring.weights.normalized())


class PreviewBody(BaseModel):
    ro_id: str
    weights: Weights


@app.post("/api/rules/preview")
def preview(body: PreviewBody):
    """What-if: re-score a repair order with different weights, without saving anything."""
    rules = current_rules()
    ro = db.row("SELECT * FROM repair_orders WHERE id=?", (body.ro_id,))
    if not ro:
        raise HTTPException(404, "Repair order not found")
    vehicle = get_vehicle(ro["vehicle_id"])
    rooftops = db.rows("SELECT * FROM rooftops")
    home = db.row("SELECT * FROM rooftops WHERE id=?", (ro["rooftop_id"],))
    out = []
    for l in db.rows("SELECT * FROM ro_lines WHERE ro_id=?", (body.ro_id,)):
        part = db.row("SELECT * FROM parts WHERE id=?", (l["part_id"],))
        base = engine.analyze_line(part, vehicle, home, rooftops, rules)
        what = engine.analyze_line(part, vehicle, home, rooftops, rules, weights_override=body.weights.normalized())
        out.append({"part": part["name"], "current": _brief(base), "what_if": _brief(what)})
    return out


def _brief(p: dict) -> dict:
    rec = engine.option_by_id(p, p["recommended_id"])
    return {"decision": p["decision"], "option": f"{rec['kind']} · {rec['rooftop']}", "price": rec["price"],
            "savings": p["savings_inr"], "co2_saved": p["co2_saved_kg"],
            "scores": [{"label": f"{o['kind']} · {o['rooftop']}", "score": o["score"]} for o in p["options"] if o["score"] is not None]}


# ---------------------------------------------------------------- audit / sms
@app.get("/api/audit")
def audit_log(ro_id: str | None = None, limit: int = 300):
    if ro_id:
        rs = db.rows("SELECT * FROM audit_log WHERE ro_id=? ORDER BY id DESC LIMIT ?", (ro_id, limit))
    else:
        rs = db.rows("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
    for r in rs:
        r["detail"] = json.loads(r["detail"])
    return rs


@app.get("/api/sms")
def sms():
    return db.rows("SELECT * FROM sms_outbox ORDER BY id DESC")


# ---------------------------------------------------------------- static frontend
DIST = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.isdir(os.path.join(DIST, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    f = os.path.join(DIST, path)
    if path and os.path.isfile(f):
        return FileResponse(f)
    index = os.path.join(DIST, "index.html")
    if os.path.isfile(index):
        return FileResponse(index)
    return {"message": "PartWise API is running. Build the frontend (npm run build) or use the Vite dev server on :5173."}
