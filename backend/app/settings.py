"""Current rules and region helpers shared by every module (money, distance, tax labels)."""
from __future__ import annotations

from . import db
from .rules import RuleSet, parse_rules

_cache: dict = {"key": None, "rules": None}


def current_rules() -> RuleSet:
    r = db.row("SELECT version, yaml FROM rules_versions ORDER BY version DESC LIMIT 1")
    key = (r["version"], len(r["yaml"]))
    if _cache["key"] != key:
        _cache["key"], _cache["rules"] = key, parse_rules(r["yaml"])
    return _cache["rules"]


def region():
    return current_rules().region


def money(n: float) -> str:
    """Format an amount in the region's currency, e.g. ₹3,500 (Indian grouping) or $3,500."""
    reg = region()
    n = int(round(n))
    s = str(abs(n))
    if reg.currency == "INR" and len(s) > 3:
        head, tail = s[:-3], s[-3:]
        out = []
        while len(head) > 2:
            out.insert(0, head[-2:])
            head = head[:-2]
        if head:
            out.insert(0, head)
        s = ",".join(out) + "," + tail
    elif reg.currency != "INR":
        s = f"{abs(n):,}"
    return ("-" if n < 0 else "") + reg.symbol + s


def dist(km: float) -> str:
    """Distance in the region's unit, e.g. '8 km' or '5 mi'."""
    if region().distance_unit == "mi":
        return f"{round(km * 0.621371)} mi"
    return f"{round(km)} km"
