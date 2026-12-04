"""Photo-based part grading.

A parts clerk photographs a used part (trade-in, salvage, insurance write-off). A vision
model grades its visible condition against a fixed rubric; deterministic rules then decide
what PartWise may do with it:

* anything the AI flags as structurally damaged, or not the stated part, is REJECTED;
* safety-critical categories are never stocked for fitting (SAFETY-01), whatever the grade;
* low-confidence results are marked for a human check;
* price and warranty are suggested from the grade, never invented by the model.

The clerk always confirms the final grade before the part enters stock, and both the
AI grade and the human grade are written to the audit log.
"""
from __future__ import annotations

from . import llm
from .rules import GRADE_ORDER, RuleSet

SCHEMA = {
    "type": "object",
    "properties": {
        "is_car_part": {"type": "boolean"},
        "detected_part": {"type": "string", "description": "What the photo shows, in a few words."},
        "matches_stated_part": {"type": "boolean", "description": "Does the photo show the part the clerk said it is?"},
        "grade": {"type": "string", "enum": ["A", "B", "C", "REJECT"]},
        "confidence": {"type": "number", "description": "0 to 1: how sure you are of the grade from these photos."},
        "defects": {"type": "array", "items": {"type": "string"}, "description": "Visible issues, short phrases."},
        "positives": {"type": "array", "items": {"type": "string"}, "description": "Visible signs of good condition."},
        "summary": {"type": "string", "description": "One or two plain sentences a customer could read."},
        "photo_quality": {"type": "string", "enum": ["good", "usable", "poor"]},
        "retake_advice": {"type": "string", "description": "If photo quality is not good: what to photograph instead. Else empty."},
    },
    "required": ["is_car_part", "detected_part", "matches_stated_part", "grade", "confidence", "defects", "summary", "photo_quality"],
}

SYSTEM = (
    "You inspect photos of used automotive parts for a dealership's parts department and grade "
    "their VISIBLE condition. Rubric:\n"
    "A = like new: clean, no visible wear, corrosion, cracks or damage.\n"
    "B = minor cosmetic wear only: light scratches, light surface dust or discoloration; fully intact.\n"
    "C = functional but worn: heavy wear, moderate surface rust, dents or scuffs that don't break the part.\n"
    "REJECT = cracks, breaks, deep or structural corrosion, burn or melt marks, missing pieces, "
    "leaks, bent mounting points, or anything that could make it unsafe.\n"
    "Grade only what you can see; if the photos can't show the condition, lower your confidence and "
    "ask for a better photo. Be strict: when unsure between two grades, choose the worse one. "
    "If the image is not a car part, set is_car_part to false and grade REJECT."
)

# Suggested resale price as a share of the new price, and warranty, by condition and grade.
PRICE_FACTOR = {
    ("remanufactured", "A"): 0.60, ("remanufactured", "B"): 0.52, ("remanufactured", "C"): 0.42,
    ("recycled", "A"): 0.55, ("recycled", "B"): 0.45, ("recycled", "C"): 0.35,
}
WARRANTY = {("remanufactured", "A"): 12, ("remanufactured", "B"): 12, ("remanufactured", "C"): 6,
            ("recycled", "A"): 6, ("recycled", "B"): 6, ("recycled", "C"): 3}

LOW_CONFIDENCE = 0.6


def available() -> bool:
    return llm.vision_model() is not None


def grade(images: list[str], part: dict, condition: str, rules: RuleSet) -> dict:
    ai = llm.chat_json_vision(
        SYSTEM,
        f"The clerk says this is a used '{part['name']}' (category: {part['category']}), "
        f"offered as a {condition} part. Grade it from these {len(images)} photo(s).",
        images, SCHEMA)

    g = str(ai.get("grade", "REJECT")).upper().strip()
    if g not in ("A", "B", "C", "REJECT"):
        g = "REJECT"
    try:
        conf = max(0.0, min(1.0, float(ai.get("confidence", 0))))
    except (TypeError, ValueError):
        conf = 0.0
    defects = [str(x)[:120] for x in (ai.get("defects") or [])][:8]
    positives = [str(x)[:120] for x in (ai.get("positives") or [])][:6]

    checks: list[dict] = []
    final = g
    if not ai.get("is_car_part", True):
        final = "REJECT"
        checks.append({"rule": "PHOTO-01", "level": "block", "text": "The photo doesn't show a car part"})
    elif ai.get("matches_stated_part") is False:
        final = "REJECT"
        checks.append({"rule": "PHOTO-02", "level": "block",
                       "text": f"Photo looks like '{ai.get('detected_part', 'something else')}', not a {part['name'].lower()}"})
    is_safety = bool(part["safety_critical"]) or part["category"] in rules.safety.new_only_categories
    if is_safety:
        checks.append({"rule": "SAFETY-01", "level": "block",
                       "text": f"'{part['category']}' is safety-critical: never stocked for fitting, whatever the grade"})
    if final != "REJECT" and GRADE_ORDER[final] < GRADE_ORDER[rules.recycled.min_grade]:
        checks.append({"rule": "GRADE-01", "level": "warn",
                       "text": f"Grade {final} is below the dealer minimum {rules.recycled.min_grade}: it can be stocked but PartWise won't recommend it"})
    needs_human = conf < LOW_CONFIDENCE or ai.get("photo_quality") == "poor"
    if needs_human:
        checks.append({"rule": "PHOTO-03", "level": "warn", "text": "Low confidence or poor photo: a technician must inspect before stocking"})

    sellable = final != "REJECT" and not is_safety
    suggestion = None
    if sellable:
        factor = PRICE_FACTOR[(condition, final)]
        suggestion = {"price": int(round(part["new_price"] * factor, -2)), "warranty_months": WARRANTY[(condition, final)],
                      "price_share_of_new": factor}
    return {
        "ai_grade": g,
        "grade": final,
        "confidence": round(conf, 2),
        "detected_part": str(ai.get("detected_part", ""))[:80],
        "matches_stated_part": ai.get("matches_stated_part"),
        "defects": defects,
        "positives": positives,
        "summary": str(ai.get("summary", ""))[:300],
        "photo_quality": ai.get("photo_quality", "usable"),
        "retake_advice": str(ai.get("retake_advice", "") or "")[:200],
        "checks": checks,
        "needs_human_check": needs_human,
        "sellable": sellable,
        "suggestion": suggestion,
        "model": llm.vision_model(),
    }
