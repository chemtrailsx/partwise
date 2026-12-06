"""PartWise behaviour tests: safety, warranty, recall, eligibility, scoring, money, roles and the full flow."""
from app import explainer, main, translate


def analyze(client, staff, ro_id):
    r = client.post(f"/api/ros/{ro_id}/analyze", headers=staff["sneha"])
    assert r.status_code == 200, r.text
    return {l["part_name"]: l for l in r.json()["lines"]}


def payload(line):
    return line["recommendation"]["payload"]


def pick(line):
    p = payload(line)
    return next(o for o in p["options"] if o["id"] == p["recommended_id"])


# ---------------------------------------------------------------- rules engine
def test_safety_parts_are_always_new(client, staff):
    lines = analyze(client, staff, "RO-24817")
    brake = payload(lines["Brake pads (front set)"])
    assert brake["decision"] == "NEW_ONLY"
    assert pick(lines["Brake pads (front set)"])["condition"] == "new"
    # a recycled brake set exists in the network but must be blocked
    assert any(o["condition"] == "recycled" and not o["eligible"] for o in brake["options"])


def test_extended_warranty_gives_free_part(client, staff):
    ac = analyze(client, staff, "RO-24817")["AC compressor"]
    assert payload(ac)["decision"] == "WARRANTY"
    assert pick(ac)["price"] == 0
    assert payload(ac)["labour_inr"] == 0


def test_factory_warranty_on_young_car(client, staff):
    lines = analyze(client, staff, "RO-24819")
    assert payload(lines["Infotainment head unit"])["decision"] == "WARRANTY"
    # body parts are excluded from factory warranty, and a car under 2 years gets new parts
    mirror = payload(lines["Side mirror assembly"])
    assert mirror["decision"] == "NEW_RECOMMENDED"
    assert all("under 2 years" in " ".join(o["exclusions"]) for o in mirror["options"] if o["condition"] != "new")


def test_open_recall_overrides_everything(client, staff):
    starter = analyze(client, staff, "RO-24818")["Starter motor"]
    p = payload(starter)
    assert p["decision"] == "WARRANTY" and p["recall"]["id"] == "RC-2025-014"
    assert pick(starter)["price"] == 0
    assert "recall" in starter["recommendation"]["explanation"]["customer_message"].lower()


def test_hero_alternator_matches_the_deck(client, staff):
    alt = analyze(client, staff, "RO-24817")["Alternator"]
    p = payload(alt)
    assert p["decision"] == "RECYCLED_RECOMMENDED"
    assert pick(alt)["rooftop"] == "Indiranagar" and pick(alt)["price"] == 4500
    assert p["savings_inr"] == 3500 and p["green_points"] == 140
    assert 65 <= p["co2_saved_kg"] <= 75   # VRA 2024: a new alternator ~83.6 kg CO2e; a tested used one ~8% of that + transport
    excluded = {o["rooftop"]: " ".join(o["exclusions"]) for o in p["options"] if not o["eligible"]}
    assert "grade C" in excluded["Electronic City"]
    assert "transfer limit" in excluded["Hoskote"]


def test_low_rated_supplier_is_not_offered(client, staff):
    radiator = analyze(client, staff, "RO-24820")["Radiator"]
    assert not any(o.get("supplier_id") == "SUP-QKP" for o in payload(radiator)["options"])


def test_marketplace_fills_a_gap(client, staff):
    pump = analyze(client, staff, "RO-24820")["Water pump"]
    assert pick(pump).get("supplier_id") == "SUP-RGN"


def test_recommended_used_part_is_always_cheaper_and_greener(client, staff):
    for ro in ("RO-24817", "RO-24818", "RO-24820", "RO-24821", "RO-24822"):
        for line in analyze(client, staff, ro).values():
            p = payload(line)
            if p["decision"] == "RECYCLED_RECOMMENDED":
                new = next(o for o in p["options"] if o["id"] == p["best_new_id"])
                assert pick(line)["price"] < new["price"]
                assert pick(line)["co2_kg"] < new["co2_kg"]


# ---------------------------------------------------------------- money
def test_labour_and_dealer_margin(client, staff):
    lines = analyze(client, staff, "RO-24818")
    head = payload(lines["Headlamp assembly"])
    assert head["labour_inr"] == round(0.8 * 950)
    assert head["dealer"]["pick_margin"] == round(4700 * 0.45)
    assert head["dealer"]["cash_released"] == 4700  # 610 days in stock


# ---------------------------------------------------------------- AI guards
def test_grounding_guard_rejects_invented_prices():
    facts = {"savings_vs_new": "₹3,500", "recommended": {"customer_price": "₹4,500"}}
    ok = {"advisor_reason": "Saves ₹3,500, costs ₹4,500,", "customer_message": "Cheaper.", "key_factors": []}
    bad = {"advisor_reason": "Saves ₹9,999", "customer_message": "", "key_factors": []}
    assert explainer._grounded(ok, facts)
    assert not explainer._grounded(bad, facts)


def test_translation_guard_requires_same_numbers():
    assert translate._numbers("costs ₹4,500 and saves ₹3,500") == translate._numbers("₹4,500 खर्च, ₹3,500 बचत")
    assert translate._numbers("₹4,500") != translate._numbers("₹4,000")


# ---------------------------------------------------------------- access control
def test_staff_pages_need_sign_in(client):
    assert client.get("/api/ros").status_code == 401
    assert client.get("/api/ros", headers={"Authorization": "Bearer forged.token"}).status_code == 401
    assert client.get("/api/meta").status_code == 200  # public


def test_roles_are_enforced(client, staff):
    assert client.post("/api/ros/RO-24817/analyze", headers=staff["ravi"]).status_code == 403
    assert client.post("/api/admin/reset", headers=staff["sneha"]).status_code == 403
    assert client.post("/api/ros/RO-24817/inspect-all", headers=staff["sneha"], json={"status": "confirmed"}).status_code == 403
    assert client.post("/api/ros/RO-24817/analyze", headers=staff["admin"]).status_code == 200


def test_wrong_password_rejected(client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "nope"}).status_code == 401


# ---------------------------------------------------------------- full journey
def test_full_customer_journey(client, staff):
    # customer books in their own words
    r = client.post("/api/intake", json={
        "vehicle": {"customer_name": "Test Customer", "phone": "+91 90000 11111", "make_model": "Maruti Swift", "year": 2015, "km": 120000},
        "complaint": "The headlight is cracked and the car won't start, clicking sound"})
    assert r.status_code == 200
    ro_id, token = r.json()["ro_id"], r.json()["token"]
    assert client.get(f"/api/customer/{token}").json()["status"] == "reviewing"

    # the technician sees the car and enters the parts; only then can PartWise run
    assert client.get(f"/api/ros/{ro_id}", headers=staff["sneha"]).json()["lines"] == []  # a description does not create part lines
    assert client.post(f"/api/ros/{ro_id}/analyze", headers=staff["sneha"]).status_code == 409
    catalog = {p["name"]: p["id"] for p in client.get("/api/catalog", headers=staff["ravi"]).json()}
    for name in ("Headlamp assembly", "Starter motor"):  # the technician enters what the car needs
        assert client.post(f"/api/ros/{ro_id}/lines", headers=staff["ravi"], json={"part_id": catalog[name]}).status_code == 200
    assert client.post(f"/api/ros/{ro_id}/inspection-complete", headers=staff["ravi"]).status_code == 200
    lines = client.post(f"/api/ros/{ro_id}/analyze", headers=staff["sneha"]).json()["lines"]
    approvals = {"approvals": [{"line_id": l["id"], "option_id": l["recommendation"]["payload"]["recommended_id"]} for l in lines]}
    # the technician must confirm first
    assert client.post(f"/api/ros/{ro_id}/approve", headers=staff["sneha"], json=approvals).status_code == 422
    client.post(f"/api/ros/{ro_id}/inspect-all", headers=staff["ravi"], json={"status": "confirmed"})
    assert client.post(f"/api/ros/{ro_id}/approve", headers=staff["sneha"], json=approvals).json()["status"] == "awaiting_customer"

    view = client.get(f"/api/customer/{token}").json()
    assert all(l["inspected"] for l in view["lines"])
    used = [l["line_id"] for l in view["lines"] if not l["fixed"]]
    # used parts need the customer's acknowledgement
    assert client.post(f"/api/customer/{token}/choose", json={"choices": {}}).status_code == 422
    done = client.post(f"/api/customer/{token}/choose", json={"choices": {}, "acknowledged": used}).json()
    assert done["points_awarded"] > 0
    assert client.post(f"/api/customer/{token}/choose", json={"choices": {}, "acknowledged": used}).status_code == 409

    events = {e["event"] for e in client.get(f"/api/audit?ro_id={ro_id}", headers=staff["admin"]).json()}
    assert {"ONLINE_BOOKING", "TECH_CONFIRMED", "ADVISOR_APPROVED", "CUSTOMER_ACKNOWLEDGED", "CUSTOMER_CHOSE"} <= events


def test_idle_matches_skip_warranty_jobs(client, staff):
    m = client.get("/api/idle-matches", headers=staff["sneha"]).json()["matches"]
    assert not any(x["ro_id"] == "RO-24817" and x["part"] == "AC compressor" for x in m)
    assert any(x["part"] == "Manual gearbox" for x in m)


def test_learning_and_report_are_ready(client, staff):
    L = client.get("/api/learning", headers=staff["admin"]).json()
    # Accuracy is measured on held-out decisions only; on simulated data it may not beat the baseline, and that is reported as-is.
    assert L["ready"] and 0 <= L["accuracy"] <= 1 and "held-out" in L["accuracy_note"]
    assert L["suggested_weights"]["co2"] >= L["current_weights"]["co2"] - 1e-6  # CO2 floor
    rep = client.get("/api/report?days=90", headers=staff["admin"]).json()
    assert rep["totals"]["co2_avoided_kg"] > 0 and rep["totals"]["parts_reused"] > 0


def test_safety_parts_cannot_be_stocked_or_listed(client, staff):
    img = "data:image/png;base64,iVBORw0KGgo="
    r = client.post("/api/inventory", headers=staff["asha"], json={"rooftop_id": "KOR", "part_id": "BRK-DSC-F", "condition": "recycled",
                                                                 "grade": "A", "price": 1000, "warranty_months": 6, "photo": img, "grading": {}})
    assert r.status_code == 422
    r = client.post("/api/marketplace/listings", headers=staff["asha"], json={"supplier_id": "SUP-RGN", "part_id": "BRK-PAD-F", "condition": "recycled",
                                                                           "grade": "A", "price": 900, "warranty_months": 6, "qty": 1})
    assert r.status_code == 422


# ---------------------------------------------------------------- regions, supply, policy, evidence
def test_us_region_same_story_in_dollars(client, staff):
    assert client.post("/api/admin/reset?region=US", headers=staff["admin"]).json()["region"] == "US"
    meta = client.get("/api/meta").json()
    assert meta["region"]["currency"] == "USD" and meta["dealer_group"] == "Summit Auto Group"
    lines = analyze(client, staff, "RO-24817")
    alt = lines["Alternator"]
    assert payload(alt)["decision"] == "RECYCLED_RECOMMENDED" and pick(alt)["rooftop"] == "Richardson"
    assert "$" in alt["recommendation"]["explanation"]["advisor_reason"] and "mi)" in alt["recommendation"]["explanation"]["advisor_reason"]
    assert payload(lines["Brake pads (front set)"])["decision"] == "NEW_ONLY"
    assert payload(analyze(client, staff, "RO-24818")["Starter motor"])["recall"]["id"] == "RC-25V-014"
    excluded = {o["rooftop"]: " ".join(o["exclusions"]) for o in payload(alt)["options"] if not o["eligible"]}
    assert "transfer limit" in excluded["Denton"]


def test_remanufactured_first_bonus(client, staff):
    gbx = analyze(client, staff, "RO-24822")["Manual gearbox"]
    p = pick(gbx)
    assert p["condition"] == "remanufactured" and p["contribution"].get("source", 0) > 0
    assert p["supply_tier"] == "Carmaker reman"


def test_carmaker_policy_blocks_salvage_for_listed_make(client, staff):
    text = client.get("/api/rules", headers=staff["admin"]).json()["yaml"].replace("genuine_only_makes: []", "genuine_only_makes: [Honda]")
    main.publish_rules(main.RulesBody(yaml=text))  # head office edits the rules file; the app has no route for it
    head = payload(analyze(client, staff, "RO-24818")["Headlamp assembly"])
    assert head["decision"] == "NEW_RECOMMENDED"
    assert any("carmaker policy" in " ".join(o["exclusions"]) for o in head["options"])


def test_co2_is_reported_as_a_range(client, staff):
    alt = payload(analyze(client, staff, "RO-24817")["Alternator"])
    lo, hi = alt["co2_saved_range"]
    assert lo < alt["co2_saved_kg"] <= hi


def test_survey_is_public_and_summarised(client, staff):
    body = {"role": "Car owner", "accept_reman": "yes", "accept_recycled": "maybe", "discount_needed": 30,
            "min_warranty_months": 6, "top_factor": "warranty", "comment": "Only with a warranty"}
    assert client.post("/api/survey", json=body).status_code == 200
    assert client.get("/api/survey/summary").status_code == 401
    s = client.get("/api/survey/summary", headers=staff["sneha"]).json()
    assert s["n"] == 1 and s["accept_reman"]["yes"] == 1.0
    # survey answers are real evidence: they survive a demo reset
    client.post("/api/admin/reset", headers=staff["admin"])
    assert client.get("/api/survey/summary", headers=staff["sneha"]).json()["n"] == 1


def test_presenter_mode_skips_technician_step(client, staff):
    assert client.post("/api/admin/presenter?on=true", headers=staff["sneha"]).status_code == 403
    client.post("/api/admin/presenter?on=true", headers=staff["admin"])
    lines = client.post("/api/ros/RO-24817/analyze", headers=staff["sneha"]).json()["lines"]
    body = {"approvals": [{"line_id": l["id"], "option_id": l["recommendation"]["payload"]["recommended_id"]} for l in lines]}
    assert client.post("/api/ros/RO-24817/approve", headers=staff["sneha"], json=body).json()["status"] == "awaiting_customer"
    client.post("/api/admin/presenter?on=false", headers=staff["admin"])


def test_nobody_can_change_rules_or_weights_over_the_api(client, staff):
    for name, who in staff.items():
        # the carmaker account is stopped at the door (403) before the missing route is reached
        allowed = (403, 404, 405) if name == "meera" else (404, 405)
        assert client.put("/api/rules", headers=who, json={"yaml": "version: 1"}).status_code in allowed
        assert client.post("/api/learning/apply", headers=who, json={}).status_code in allowed
    for who in ("sneha", "ravi", "asha", "meera"):  # only the dealer admin may even read them
        assert client.get("/api/rules", headers=staff[who]).status_code == 403
        assert client.get("/api/learning", headers=staff[who]).status_code == 403
        assert client.post("/api/rules/preview", headers=staff[who], json={}).status_code == 403


def test_online_booking_waits_for_a_technician_to_see_the_car(client, staff):
    booking = {"vehicle": {"customer_name": "Test Customer", "phone": "9999900000", "make_model": "Hyundai i20", "year": 2017, "km": 90000},
               "complaint": "Car makes a grinding noise when I brake"}
    ro_id = client.post("/api/intake", json=booking).json()["ro_id"]
    assert client.get(f"/api/ros/{ro_id}", headers=staff["sneha"]).json()["awaiting_inspection"] is True
    assert client.post(f"/api/ros/{ro_id}/analyze", headers=staff["sneha"]).status_code == 409  # description alone is not enough
    assert client.post(f"/api/ros/{ro_id}/inspection-complete", headers=staff["sneha"]).status_code == 403  # advisors can't inspect
    part = client.get("/api/catalog", headers=staff["ravi"]).json()[0]["id"]
    assert client.post(f"/api/ros/{ro_id}/lines", headers=staff["ravi"], json={"part_id": part}).status_code == 200  # technician enters the part
    assert client.post(f"/api/ros/{ro_id}/inspection-complete", headers=staff["ravi"]).status_code == 200
    assert client.get(f"/api/ros/{ro_id}", headers=staff["sneha"]).json()["awaiting_inspection"] is False
    assert client.post(f"/api/ros/{ro_id}/analyze", headers=staff["sneha"]).status_code == 200


# who may read each page's data: (endpoint, roles that get through). The dealer admin always does.
READ_ACCESS = [
    ("/api/ros", {"sneha", "ravi"}),
    ("/api/ros/RO-24817", {"sneha", "ravi"}),
    ("/api/idle-matches", {"sneha"}),
    ("/api/dashboard", {"sneha"}),
    ("/api/network", {"sneha", "ravi", "asha"}),
    ("/api/catalog", {"sneha", "ravi", "asha"}),
    ("/api/graded", {"asha"}),
    ("/api/marketplace", {"asha"}),
    ("/api/report", set()),
    ("/api/audit", set()),
    ("/api/rules", set()),
]


def test_each_role_can_read_only_its_own_pages(client, staff):
    for path, allowed in READ_ACCESS:
        for user in ("sneha", "ravi", "asha", "admin"):
            code = client.get(path, headers=staff[user]).status_code
            if user == "admin" or user in allowed:
                assert code == 200, f"{user} should read {path}, got {code}"
            else:
                assert code == 403, f"{user} must not read {path}, got {code}"
    assert client.get("/api/ros").status_code == 401  # signed out


# ---------------------------------------------------------------- bay mode, live alerts, comebacks, carmaker portal
IMG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def _book(client):
    r = client.post("/api/intake", json={"vehicle": {"customer_name": "Bay Test", "phone": "+91 90000 55555", "make_model": "Hyundai Creta",
                                                     "year": 2016, "km": 100000}, "complaint": "clicking when starting"}).json()
    return r["ro_id"], r["token"]


def test_bay_lists_cars_and_takes_photos(client, staff):
    ro_id, _ = _book(client)
    bay = {b["ro_id"]: b for b in client.get("/api/bay", headers=staff["ravi"]).json()}
    assert bay[ro_id]["awaiting_inspection"]
    assert client.get("/api/bay", headers=staff["sneha"]).status_code == 403
    ro = client.post(f"/api/ros/{ro_id}/photos", headers=staff["ravi"], json={"image": IMG, "note": "Terminal corroded"}).json()
    assert ro["photos"][0]["taken_by"] == "Ravi M."
    assert client.get(ro["photos"][0]["url"], headers=staff["sneha"]).status_code == 200


def test_live_alerts_follow_the_job(client, staff):
    cursor = client.get("/api/events", headers=staff["sneha"]).json()["last_id"]
    ro_id, token = _book(client)
    client.post(f"/api/ros/{ro_id}/lines", headers=staff["ravi"], json={"part_id": "STM-1180"})
    client.post(f"/api/ros/{ro_id}/inspect-all", headers=staff["ravi"], json={"status": "confirmed"})
    client.post(f"/api/ros/{ro_id}/inspection-complete", headers=staff["ravi"])
    lines = client.post(f"/api/ros/{ro_id}/analyze", headers=staff["sneha"]).json()["lines"]
    client.post(f"/api/ros/{ro_id}/approve", headers=staff["sneha"],
                json={"approvals": [{"line_id": l["id"], "option_id": l["recommendation"]["payload"]["recommended_id"]} for l in lines]})
    client.get(f"/api/customer/{token}?preview=1")       # the advisor's preview must not count as "opened"
    assert client.get(f"/api/events?after={cursor}", headers=staff["sneha"]).json()["events"][-1]["event"] != "CUSTOMER_VIEWED"
    view = client.get(f"/api/customer/{token}").json()
    client.post(f"/api/customer/{token}/choose", json={"choices": {}, "acknowledged": [l["line_id"] for l in view["lines"] if not l["fixed"]]})
    kinds = [e["event"] for e in client.get(f"/api/events?after={cursor}", headers=staff["sneha"]).json()["events"]]
    assert kinds == ["ONLINE_BOOKING", "INSPECTION_COMPLETED", "ADVISOR_APPROVED", "CUSTOMER_VIEWED", "CUSTOMER_CONFIRMED"]


def test_comebacks_feed_reliability(client, staff):
    before = client.get("/api/reliability", headers=staff["sneha"]).json()
    assert before["simulated_claims"] > 0 and before["by_condition"]["new"]["fitted"] > 0
    lines = analyze(client, staff, "RO-24817")
    client.post("/api/ros/RO-24817/inspect-all", headers=staff["ravi"], json={"status": "confirmed"})
    ro = client.post("/api/ros/RO-24817/approve", headers=staff["sneha"],
                     json={"approvals": [{"line_id": l["id"], "option_id": payload(l)["recommended_id"]} for l in lines.values()]}).json()
    view = client.get(f"/api/customer/{ro['customer_token']}").json()
    client.post(f"/api/customer/{ro['customer_token']}/choose", json={"choices": {}, "acknowledged": [l["line_id"] for l in view["lines"] if not l["fixed"]]})
    alt = next(f for f in client.get("/api/fitted?q=RO-24817", headers=staff["sneha"]).json() if f["part_name"] == "Alternator")
    assert client.post("/api/claims", headers=staff["ravi"], json={"outcome_id": alt["id"], "reason": "Noise returned"}).status_code == 200
    after = client.get("/api/reliability", headers=staff["sneha"]).json()
    assert after["real_claims"] == before["real_claims"] + 1


def test_carmaker_portal_is_scoped_to_its_make(client, staff):
    o = client.get("/api/oem", headers=staff["meera"]).json()
    assert o["make"] == "Hyundai" and o["totals"]["lines"] > 0
    assert any(r["make_model"].startswith("Hyundai") for r in o["recalls"])
    assert client.get("/api/ros", headers=staff["meera"]).status_code == 403
    assert client.get("/api/dashboard", headers=staff["meera"]).status_code == 403
    assert client.get("/api/oem", headers=staff["sneha"]).status_code == 403


# ---------------------------------------------------------------- statistics are consistent everywhere
def test_history_follows_the_engine_formulas(client, staff):
    from app import db as _db
    rows = _db.rows("SELECT * FROM outcomes")
    green = [r for r in rows if r["chosen_condition"] != "new"]
    assert green
    for r in green:
        assert r["co2_saved_kg"] > 0                                     # never "greener" when it isn't
        assert r["co2_saved_low"] <= r["co2_saved_kg"] <= r["co2_saved_high"]
        assert r["idle_value_moved"] in (0,) or r["idle_value_moved"] > 0
    for r in rows:
        if r["chosen_condition"] == "new":
            assert r["co2_saved_kg"] == 0 and r["savings_inr"] == 0


def test_dashboard_report_and_ranges_agree(client, staff):
    k = client.get("/api/dashboard?days=90", headers=staff["admin"]).json()["kpis"]
    t = client.get("/api/report?days=90", headers=staff["admin"]).json()["totals"]
    assert k["co2_saved_kg"] == t["co2_avoided_kg"]
    assert k["customer_savings_inr"] == t["customer_savings_inr"]
    assert k["idle_value_moved"] == t["idle_stock_recovered_inr"]
    assert t["co2_avoided_low"] <= t["co2_avoided_kg"] <= t["co2_avoided_high"]


def test_every_screen_uses_the_same_part_figures(client, staff):
    alt = payload(analyze(client, staff, "RO-24817")["Alternator"])
    chosen = next(o for o in alt["options"] if o["recommended"])
    assert (chosen["co2_saved_kg"], chosen["green_points"]) == (alt["co2_saved_kg"], alt["green_points"])
    lo, hi = chosen["co2_saved_range"]
    assert lo <= chosen["co2_saved_kg"] <= hi


def test_learning_accuracy_is_measured_on_held_out_data(client, staff):
    L = client.get("/api/learning", headers=staff["admin"]).json()
    assert "held-out" in L["accuracy_note"]


def test_every_catalogue_co2_figure_has_a_source(client):
    """No unlabelled CO2 numbers: each part is either published (with the source's own figure) or marked an estimate."""
    from app import co2data, seed
    vra = {"ALT-2290": 83.6, "STM-1180": 37.2, "ACC-5510": 73.2, "GBX-6000": 886.2, "DRP-1450": 324.6, "HLA-9500": 27.2}
    for pid, *_rest in seed.PARTS:
        assert pid in co2data.PART_SOURCES, pid
    for pid, kg in vra.items():
        assert next(p[5] for p in seed.PARTS if p[0] == pid) == kg
    r = client.get("/api/co2/sources").json()   # public methodology endpoint
    assert r["published"] >= 18 and r["total"] >= 22
    alt = next(p for p in r["parts"] if p["id"] == "ALT-2290")
    assert alt["new_source"] == "VRA" and alt["reman_source"] == "BORG" and abs(alt["reman_factor"] - 11.5 / 62) < 0.002
    wp = next(p for p in r["parts"] if p["id"] == "WPM-3310")
    assert wp["new_source"] == "EST" and wp["reman_source"] == "BORG_AVG"
