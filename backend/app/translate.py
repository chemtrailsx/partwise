"""Translate customer-facing text into Hindi or Kannada.

Only the dynamic sentences (AI explanations, photo summaries, reward names) go to the LLM;
the page's fixed labels are translated by hand in the frontend. A guard keeps every number
and rupee amount identical to the English: any translation that changes a figure is
dropped and the English sentence is shown instead. Results are cached.
"""
from __future__ import annotations

import hashlib
import json
import re

from . import db, llm

LANGS = {"hi": "Hindi (Devanagari script)", "kn": "Kannada (Kannada script)", "es": "Spanish (Latin American)"}
VOICE_TO_LANG = {"hindi": "hi", "hi": "hi", "kannada": "kn", "kn": "kn", "spanish": "es", "es": "es"}

SYSTEM = (
    "You translate short customer messages from a car dealership into the requested "
    "language. Use simple, everyday words a car owner would use. Keep every number, rupee amount "
    "(₹ or $), unit (km, mi, kg, CO₂) and part name meaning exactly as given; write numbers with the same "
    "digits (0-9), never spelled out. Return the translations in the same order."
)
SCHEMA = {"type": "object", "properties": {"translations": {"type": "array", "items": {"type": "string"}}},
          "required": ["translations"]}

_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> list[str]:
    return sorted(n.replace(",", "") for n in _NUM.findall(text))


def _key(text: str, lang: str) -> str:
    return "tr:" + lang + ":" + hashlib.sha256(text.encode()).hexdigest()


def translate_texts(texts: list[str], lang: str) -> list[str]:
    """Translated texts in order; any that can't be translated safely stay in English."""
    if lang not in LANGS or not texts:
        return texts
    out = list(texts)
    todo = []
    for i, t in enumerate(texts):
        if not t or not t.strip():
            continue
        hit = db.row("SELECT value FROM llm_cache WHERE key=?", (_key(t, lang),))
        if hit:
            out[i] = json.loads(hit["value"])
        else:
            todo.append(i)
    if not todo or not llm.available():
        return out
    try:
        res = llm.chat_json(SYSTEM, json.dumps({"target_language": LANGS[lang], "texts": [texts[i] for i in todo]}, ensure_ascii=False), SCHEMA)
        tr = res.get("translations") or []
    except Exception:
        return out
    if len(tr) != len(todo):
        return out
    with db.tx() as c:
        for i, t in zip(todo, tr):
            t = str(t).strip()
            if t and _numbers(t) == _numbers(texts[i]):  # figures must survive translation unchanged
                out[i] = t
                c.execute("INSERT OR REPLACE INTO llm_cache VALUES (?,?)", (_key(texts[i], lang), json.dumps(t, ensure_ascii=False)))
    return out
