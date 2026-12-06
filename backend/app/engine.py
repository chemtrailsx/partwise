"""PartWise decision engine: stock search -> rules engine -> NumPy scoring.

The engine is deterministic. The LLM never makes the decision; it only explains it.
"""
from __future__ import annotations

import json
import math
from datetime import date

import numpy as np

from . import db
from .settings import money
from .rules import GRADE_ORDER, RuleSet

ROAD_FACTOR = 1.5  # straight-line -> approximate road distance in Bengaluru traffic
FEATURES = ["price", "wait", "co2", "warranty", "car_age_fit"]


def road_km(a: dict, b: dict) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return round(2 * 6371 * math.asin(math.sqrt(h)) * ROAD_FACTOR, 1)


def vehicle_context(v: dict) -> dict:
    today = date.today()
    age = round(today.year - v["year"] + (today.month - 6) / 12, 1)  # assume mid-year registration
    factory_active = date.fromisoformat(v["factory_warranty_until"]) >= today
    ext_until = v.get("ext_warranty_until")
    ext_active = bool(v["ext_warranty_active"]) and bool(ext_until) and date.fromisoformat(ext_until) >= today
    cats = v["ext_warranty_categories"]
    if isinstance(cats, str):
        cats = json.loads(cats or "[]")
    return {
        "make": (v.get("make_model") or "").split(" ")[0],
        "age_years": max(age, 0.0),
        "km": v["km"],
        "factory_warranty_active": factory_active,
        "factory_warranty_until": v["factory_warranty_until"],
        "ext_warranty_active": ext_active,
        "ext_warranty_categories": cats,
        "ext_warranty_until": ext_until,
    }


def _wait_days(km: float, is_home: bool, rules: RuleSet) -> int:
    if is_home:
        return 0
    return 0 if km <= rules.logistics.same_day_km else 1


def _co2(part: dict, condition: str, km: float, rules: RuleSet, oem_order: bool = False) -> float:
    base = part["new_co2_kg"]
    if condition == "remanufactured":
        base *= rules.co2.remanufactured_factor
    elif condition == "recycled":
        base *= rules.co2.recycled_factor
    transport = km * rules.co2.transport_kg_per_km
    if oem_order:
        transport += rules.co2.oem_logistics_kg
    return round(base + transport, 2)


def _age_fit(condition: str, age: float) -> float:
    """How well a part's expected life matches the car's remaining life."""
    if condition == "new":
        return float(np.clip(1 - (age - 3) / 12, 0.4, 1.0))
    return float(np.clip(age / 8, 0.15, 1.0))


def gather_options(part: dict, home: dict, rooftops: list[dict], vctx: dict, rules: RuleSet) -> tuple[dict, list[dict]]:
    """Stock search across every rooftop. Returns (best_new, used_candidates)."""
    stock = db.rows("SELECT * FROM inventory WHERE part_id=? AND qty>0", (part["id"],))
    graded = {r["inventory_id"]: json.loads(r["grading"] or "{}") for r in db.rows(
        "SELECT inventory_id, grading FROM part_photos WHERE inventory_id IN (SELECT id FROM inventory WHERE part_id=?)", (part["id"],))}
    roofs = {r["id"]: r for r in rooftops}
    new_opts, used = [], []
    for s in stock:
        r = roofs[s["rooftop_id"]]
        km = 0.0 if r["id"] == home["id"] else road_km(home, r)
        opt = {
            "id": f"inv-{s['id']}",
            "inventory_id": s["id"],
            "condition": s["condition"],
            "grade": s["grade"],
            "rooftop_id": r["id"],
            "rooftop": r["short"],
            "distance_km": km,
            "price": s["price"],
            "wait_days": _wait_days(km, r["id"] == home["id"], rules),
            "co2_kg": _co2(part, s["condition"], km, rules),
            "warranty_months": s["warranty_months"],
            "days_in_stock": s["days_in_stock"],
            "source": s["source"],
            "qty": s["qty"],
            "photo": f"/api/inventory/{s['id']}/photo" if s["id"] in graded else None,
            "ai_graded": ({k: graded[s["id"]].get(k) for k in ("ai_grade", "confidence", "summary", "defects")}
                          if s["id"] in graded else None),
        }
        (new_opts if s["condition"] == "new" else used).append(opt)

    # Marketplace: independent suppliers and carmakers' exchange programmes deliver to the store.
    mk = rules.marketplace
    kinds = [k for k, on in (("supplier", mk.include_suppliers), ("oem", mk.include_oem_exchange)) if on]
    if kinds:
        q = ",".join("?" * len(kinds))
        listings = db.rows(
            f"SELECT l.*, s.name AS supplier_name, s.kind, s.lat, s.lng, s.delivery_days, s.rating FROM supplier_listings l "
            f"JOIN suppliers s ON s.id=l.supplier_id WHERE l.part_id=? AND l.qty>0 AND s.active=1 AND s.rating>=? AND s.kind IN ({q})",
            (part["id"], mk.min_supplier_rating, *kinds))
        for l in listings:
            km = road_km(home, l)
            used.append({
                "id": f"sup-{l['id']}",
                "inventory_id": None,
                "listing_id": l["id"],
                "supplier_id": l["supplier_id"],
                "supplier_kind": l["kind"],
                "condition": l["condition"],
                "grade": l["grade"],
                "rooftop_id": None,
                "rooftop": l["supplier_name"],
                "distance_km": km,
                "price": l["price"],
                "wait_days": l["delivery_days"],
                "co2_kg": _co2(part, l["condition"], km, rules),
                "warranty_months": l["warranty_months"],
                "days_in_stock": 0,
                "source": "Carmaker exchange programme" if l["kind"] == "oem" else f"Marketplace supplier · ★{l['rating']}",
                "qty": l["qty"],
                "photo": None,
                "ai_graded": None,
            })

    # A factory order is always possible.
    new_opts.append({
        "id": f"oem-{part['id']}",
        "inventory_id": None,
        "condition": "new",
        "grade": None,
        "rooftop_id": None,
        "rooftop": "OEM factory order",
        "distance_km": 0.0,
        "price": part["new_price"],
        "wait_days": rules.logistics.oem_order_days,
        "co2_kg": _co2(part, "new", 0, rules, oem_order=True),
        "warranty_months": 24,
        "days_in_stock": 0,
        "source": "OEM",
        "qty": None,
    })
    best_new = min(new_opts, key=lambda o: (o["wait_days"], o["distance_km"], o["price"]))
    for o in [best_new, *used]:
        o["age_fit"] = round(_age_fit(o["condition"], vctx["age_years"]), 3)
    return best_new, used


def check_eligibility(opt: dict, best_new: dict, vctx: dict, rules: RuleSet) -> list[str]:
    rr = rules.recycled
    reasons = []
    if opt["condition"] not in rr.allowed_conditions:
        reasons.append(f"{opt['condition']} parts not allowed by policy")
    if vctx["age_years"] < rr.young_car_years:
        reasons.append(f"car is under {rr.young_car_years:g} years old: new-part policy")
    if opt["grade"] and GRADE_ORDER[opt["grade"]] < GRADE_ORDER[rr.min_grade]:
        reasons.append(f"grade {opt['grade']} is below minimum grade {rr.min_grade}")
    oem_made = opt.get("supplier_kind") == "oem" or opt.get("source") == "Reman exchange programme"
    if vctx.get("make") and vctx["make"].lower() in [m.lower() for m in rules.oem_policy.genuine_only_makes] and not oem_made:
        reasons.append(f"carmaker policy ({vctx['make']}): only carmaker-remanufactured parts may replace new")
    if not opt.get("supplier_id") and opt["distance_km"] > rr.max_transfer_km:  # suppliers deliver
        reasons.append(f"{opt['distance_km']:.0f} km away, over the {rr.max_transfer_km:g} km transfer limit")
    if opt["warranty_months"] < rr.min_warranty_months:
        reasons.append(f"{opt['warranty_months']}-month warranty, under the {rr.min_warranty_months}-month minimum")
    if rr.require_cheaper and opt["price"] >= best_new["price"]:
        reasons.append("not cheaper than new")
    if rr.require_greener and opt["co2_kg"] >= best_new["co2_kg"]:
        reasons.append("not greener than new")
    return reasons


def score(options: list[dict], weights: dict[str, float]) -> None:
    """Min-max normalise each feature across the candidate set, then weighted sum (0-100)."""
    if not options:
        return
    m = np.array([[o["price"], o["wait_days"], o["co2_kg"], o["warranty_months"], o["age_fit"]] for o in options], dtype=float)
    lo, hi = m.min(axis=0), m.max(axis=0)
    span = np.where(hi - lo == 0, 1.0, hi - lo)
    norm = (m - lo) / span
    norm[:, [0, 1, 2]] = 1 - norm[:, [0, 1, 2]]  # lower price/wait/CO2 is better
    norm[:, (hi - lo) == 0] = 1.0                # a tie gives full marks to everyone
    w = np.array([weights[f] for f in FEATURES])
    totals = norm @ w * 100
    for o, n, t in zip(options, norm, totals):
        o["normalized"] = {f: round(float(x), 3) for f, x in zip(FEATURES, n)}
        o["contribution"] = {f: round(float(x * weights[f] * 100), 1) for f, x in zip(FEATURES, n)}
        o["score"] = round(float(t), 1)


def analyze_line(part: dict, vehicle: dict, home: dict, rooftops: list[dict], rules: RuleSet,
                 weights_override: dict | None = None) -> dict:
    vctx = vehicle_context(vehicle)
    weights = weights_override or rules.scoring.weights.normalized()
    best_new, used = gather_options(part, home, rooftops, vctx, rules)
    hits: list[dict] = []
    is_safety = bool(part["safety_critical"]) or part["category"] in rules.safety.new_only_categories

    # ---- 1. Rules engine -------------------------------------------------
    decision = None
    recall = db.row(
        "SELECT * FROM recalls WHERE part_id=? AND ? LIKE '%' || make_model || '%' AND ? BETWEEN year_from AND year_to",
        (part["id"], vehicle.get("make_model", ""), vehicle.get("year", 0)))
    if recall:
        hits.append({"rule": "RECALL-01", "outcome": "recall",
                     "text": f"Open recall {recall['id']} for this vehicle: {recall['title']}. {recall['remedy']}, {money(0)}"})
        decision = "WARRANTY"
    elif is_safety:
        hits.append({"rule": "SAFETY-01", "outcome": "new_only",
                     "text": f"'{part['category']}' is a safety-critical category: only a new part is allowed"})
        decision = "NEW_ONLY"
    elif vctx["factory_warranty_active"] and part["category"] not in rules.warranty.factory_excluded_categories:
        hits.append({"rule": "WAR-01", "outcome": "warranty",
                     "text": f"Factory warranty active until {vctx['factory_warranty_until']}: warranty-approved part at {money(0)}"})
        decision = "WARRANTY"
    elif vctx["ext_warranty_active"] and part["category"] in vctx["ext_warranty_categories"]:
        hits.append({"rule": "WAR-02", "outcome": "warranty",
                     "text": f"Extended warranty covers '{part['category']}' until {vctx['ext_warranty_until']}: warranty-approved part at {money(0)}"})
        decision = "WARRANTY"
    else:
        hits.append({"rule": "SAFETY-01", "outcome": "pass", "text": "Not a safety-critical part"})
        hits.append({"rule": "WAR-01/02", "outcome": "pass", "text": "Not covered by any active warranty"})

    # ---- 2. Eligibility of recycled / remanufactured stock --------------
    for o in used:
        o["exclusions"] = ["safety-critical part: recycled not permitted"] if is_safety else (
            ["open recall: OEM replaces this part free"] if recall else
            ["covered by warranty: OEM-approved part used"] if decision == "WARRANTY" else
            check_eligibility(o, best_new, vctx, rules))
        o["eligible"] = not o["exclusions"]
    best_new["exclusions"], best_new["eligible"] = [], True

    if decision == "WARRANTY":
        best_new = {**best_new, "id": "warranty", "price": 0, "customer_pays": 0, "warranty_claim": True,
                    "list_price": part["new_price"]}

    candidates = [best_new] + [o for o in used if o["eligible"]]
    score(candidates, weights)
    # Remanufactured first: carmaker reman programmes lead, other remanufacturers next, salvage last.
    for o in candidates:
        if o["condition"] == "new":
            continue
        oem_made = o.get("supplier_kind") == "oem" or o.get("source") == "Reman exchange programme"
        bonus = rules.supply.oem_reman_bonus if oem_made else rules.supply.reman_bonus if o["condition"] == "remanufactured" else 0.0
        if bonus:
            o["contribution"]["source"] = round(bonus, 1)
            o["score"] = round(min(100.0, o["score"] + bonus), 1)
        o["supply_tier"] = "Carmaker reman" if oem_made else "Remanufactured" if o["condition"] == "remanufactured" else "Recycled"

    # ---- 3. Pick ---------------------------------------------------------
    if decision in ("NEW_ONLY", "WARRANTY"):
        pick = best_new
    else:
        pick = max(candidates, key=lambda o: o["score"])
        decision = "RECYCLED_RECOMMENDED" if pick["condition"] != "new" else "NEW_RECOMMENDED"
        if not any(o["eligible"] for o in used):
            hits.append({"rule": "STOCK-01", "outcome": "no_alternative",
                         "text": "No eligible recycled or remanufactured part in the network"})
        elif pick["condition"] == "new":
            hits.append({"rule": "SCORE-01", "outcome": "new_scored_higher",
                         "text": "Eligible alternatives exist but the new part scored higher"})
        else:
            hits.append({"rule": "SCORE-01", "outcome": "recycled_wins",
                         "text": f"{pick['condition'].capitalize()} part scored {pick['score']} vs new {best_new['score']}"})

    options = [best_new] + used
    for o in options:
        o["recommended"] = o["id"] == pick["id"]
        o.setdefault("score", None)
        o["kind"] = "warranty" if o.get("warranty_claim") else o["condition"]

    # Dealer economics: margin kept on each option, and cash released from idle (12+ month) stock.
    dm = rules.dealer
    for o in options:
        if o.get("warranty_claim"):
            pct = 0.0
        elif o["condition"] == "new":
            pct = dm.new_part_margin
        elif o.get("supplier_kind") == "oem":
            pct = dm.oem_exchange_margin
        elif o.get("supplier_kind") == "supplier":
            pct = dm.supplier_margin
        else:
            pct = dm.store_used_margin
        o["dealer_margin"] = int(round(o["price"] * pct))
        o["dealer_margin_pct"] = pct
        o["cash_released"] = o["price"] if o.get("inventory_id") and o.get("days_in_stock", 0) > 365 else 0
    labour = 0 if decision == "WARRANTY" else int(round(float(part.get("labor_hours") or 0) * rules.billing.labour_rate_inr_per_hour))

    # CO2 is an estimate: carry an uncertainty band from the factor ranges in rules.yaml.
    lo_r, hi_r = rules.co2.remanufactured_range, rules.co2.recycled_range
    for o in options:
        transport = o["co2_kg"] - part["new_co2_kg"] * (rules.co2.remanufactured_factor if o["condition"] == "remanufactured"
                                                       else rules.co2.recycled_factor if o["condition"] == "recycled" else 1.0)
        if o["condition"] == "remanufactured":
            lo_f, hi_f = lo_r
        elif o["condition"] == "recycled":
            lo_f, hi_f = hi_r
        else:
            lo_f = hi_f = 1.0
        o["co2_range"] = [round(part["new_co2_kg"] * lo_f + transport, 1), round(part["new_co2_kg"] * hi_f + transport, 1)]

    # Per-option impact vs the best new part, so every screen shows the same numbers.
    for o in options:
        if o is best_new or o.get("warranty_claim"):
            o["co2_saved_kg"], o["co2_saved_range"], o["green_points"] = 0.0, [0.0, 0.0], 0
            continue
        saved = round(best_new["co2_kg"] - o["co2_kg"], 1)
        o["co2_saved_kg"] = saved
        o["co2_saved_range"] = [round(best_new["co2_kg"] - o["co2_range"][1], 1), round(best_new["co2_kg"] - o["co2_range"][0], 1)]
        o["green_points"] = int(round(saved * rules.green_points.per_kg_co2 / 10.0) * 10) if saved > 0 else 0

    savings = (best_new["price"] - pick["price"]) if pick is not best_new else 0
    co2_saved = round(best_new["co2_kg"] - pick["co2_kg"], 1) if pick is not best_new else 0.0
    wait_saved = best_new["wait_days"] - pick["wait_days"] if pick is not best_new else 0
    pts = int(round(co2_saved * rules.green_points.per_kg_co2 / 10.0) * 10) if co2_saved > 0 else 0

    return {
        "decision": decision,
        "part": {k: part[k] for k in ("id", "name", "category", "safety_critical", "new_price")},
        "vehicle": vctx,
        "rule_hits": hits,
        "weights": weights,
        "options": options,
        "best_new_id": best_new["id"],
        "recommended_id": pick["id"],
        "savings_inr": savings,
        "co2_saved_kg": co2_saved,
        "wait_days_saved": wait_saved,
        "green_points": pts,
        "rules_version": rules.version,
        "blocked_alternatives": sum(1 for o in used if not o["eligible"]),
        "recall": {k: recall[k] for k in ("id", "title", "remedy")} if recall else None,
        "co2_saved_range": ([round(best_new["co2_kg"] - pick["co2_range"][1], 1), round(best_new["co2_kg"] - pick["co2_range"][0], 1)]
                            if pick is not best_new else [0.0, 0.0]),
        "labour_hours": float(part.get("labor_hours") or 0),
        "labour_inr": labour,
        "dealer": {"pick_margin": pick["dealer_margin"], "new_margin": best_new["dealer_margin"],
                   "margin_delta": pick["dealer_margin"] - best_new["dealer_margin"], "cash_released": pick["cash_released"]},
    }


def option_by_id(payload: dict, option_id: str) -> dict | None:
    return next((o for o in payload["options"] if o["id"] == option_id), None)


def impact_of(payload: dict, option_id: str, rules: RuleSet) -> dict:
    """Savings / CO2 / points if the customer ends up with `option_id`."""
    opt = option_by_id(payload, option_id)
    new = option_by_id(payload, payload["best_new_id"])
    if opt is None or new is None or opt["id"] == new["id"]:
        return {"savings_inr": 0, "co2_saved_kg": 0.0, "co2_saved_range": [0.0, 0.0], "wait_days_saved": 0, "green_points": 0}
    co2 = round(new["co2_kg"] - opt["co2_kg"], 1)
    return {
        "savings_inr": new["price"] - opt["price"],
        "co2_saved_kg": co2,
        "wait_days_saved": new["wait_days"] - opt["wait_days"],
        "co2_saved_range": opt.get("co2_saved_range") or [co2, co2],
        "green_points": int(round(co2 * rules.green_points.per_kg_co2 / 10.0) * 10) if co2 > 0 else 0,
    }
