"""BRONZE (documents) -> SILVER (extracted fields + quotes) -> GOLD (human-approved policy pack).
This module builds a Tenant from a pack, and validates extracted fields so every rule is traceable to a quote."""
from __future__ import annotations
import json
import re
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parent.parent / "gold"
REQUIRED = ["cancellation", "refund_tiers"]
KNOWN = ["checkin_hour", "checkout_hour", "cancellation", "nonrefundable_fee", "refund_tiers", "daily_refund_cap",
         "exception_approver", "ota_rule", "verification", "max_code_resends", "max_unlocks", "remote_unlock",
         "early_access", "workorder_tiers", "vendors", "credit_tiers", "emergency_rule", "sensitive_rule"]

_STRICT = [{"up_to": 0, "approver": None}, {"up_to": None, "approver": "Manager review"}]
DEFAULTS = {   # anything the document does not say falls back to the STRICTEST behaviour
    "checkin_hour": 15, "checkout_hour": 11, "nonrefundable_fee": 0, "daily_refund_cap": 500,
    "exception_approver": "Manager review", "verification": "name+phone", "max_code_resends": 1, "max_unlocks": 0,
    "remote_unlock": {"mode": "APPROVAL", "approver": "Manager review"},
    "early_access": {"auto_hours": 0, "approver": "Manager review"},
    "workorder_tiers": _STRICT, "credit_tiers": _STRICT, "vendors": {}}


def approver_level(name: str) -> int:
    n = (name or "").lower()
    return 4 if "finance" in n else 3 if "owner" in n else 2


def _tiers(spec: list) -> list:
    out = []
    for t in spec:
        up = float("inf") if t["up_to"] is None else float(t["up_to"])
        ap = t.get("approver")
        out.append((up, "APPROVAL" if ap else "AUTO", ap or "", approver_level(ap) if ap else 0))
    return out


def build_tenant(meta: dict, fields: dict, pack: dict):
    """fields: {name: {"value":..., "section":..., "quote":...}}  -> Tenant (missing fields -> strict defaults)"""
    from .tenants import Tenant
    v, sources = {}, {}
    for k in KNOWN:
        if k in fields and fields[k].get("value") is not None:
            v[k] = fields[k]["value"]
            sources[k] = {"doc": pack["doc"], "section": fields[k].get("section", ""), "quote": fields[k].get("quote", ""),
                          "version": pack["version"], "origin": "document"}
        elif k in DEFAULTS:
            v[k] = DEFAULTS[k]
            sources[k] = {"doc": "STRICT DEFAULT", "section": "-", "quote": "Not stated in the document, so the strictest behaviour is used.",
                          "version": pack["version"], "origin": "default"}
    canc = v["cancellation"]
    cancellation = {"standard": [tuple(x) for x in canc["standard"]]}
    cancellation["luxury"] = [tuple(x) for x in (canc.get("luxury") or canc["standard"])]
    ru, ea = v["remote_unlock"], v["early_access"]
    return Tenant(
        id=meta["id"], name=meta["name"], units=meta["units"], persona=meta.get("persona", ""), stack=meta.get("stack", {}),
        checkin_hour=int(v["checkin_hour"]), checkout_hour=int(v["checkout_hour"]), cancellation=cancellation,
        nonrefundable_fee=float(v["nonrefundable_fee"]), refund_tiers=_tiers(v["refund_tiers"]),
        daily_refund_cap=float(v["daily_refund_cap"]), exception_approver=v["exception_approver"],
        exception_level=approver_level(v["exception_approver"]), verification=v["verification"],
        max_code_resends=int(v["max_code_resends"]), max_unlocks=int(v["max_unlocks"]),
        remote_unlock=ru["mode"], unlock_approver=ru.get("approver") or "", unlock_level=approver_level(ru["approver"]) if ru.get("approver") else 0,
        early_auto_hours=float(ea["auto_hours"]), early_approver=ea["approver"], early_level=approver_level(ea["approver"]),
        workorder_tiers=_tiers(v["workorder_tiers"]), credit_tiers=_tiers(v["credit_tiers"]), vendors=dict(v["vendors"]),
        on_call=meta.get("on_call", "On-call"), notes=meta.get("notes", []), sources=sources, pack=pack)


def load_gold_packs() -> dict:
    out = {}
    for p in sorted(GOLD_DIR.glob("*.json")):
        d = json.loads(p.read_text())
        t = build_tenant(d["meta"], d["fields"], d["pack"])
        out[t.id] = t
    return out


# ------------------------------------------------------------------ SILVER validation (grounding check)
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def _nums(x) -> set:
    return set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3})", "", str(x))))


def _val_ok(field: str, val) -> str:
    """-> '' if schema ok else reason"""
    try:
        if field in ("checkin_hour", "checkout_hour"): return "" if 0 <= int(val) <= 23 else "hour out of range"
        if field in ("nonrefundable_fee", "daily_refund_cap", "max_code_resends", "max_unlocks"): return "" if float(val) >= 0 else "negative"
        if field == "verification": return "" if val in ("name", "name+phone") else "must be name or name+phone"
        if field == "cancellation":
            return "" if isinstance(val, dict) and val.get("standard") and all(len(r) == 2 and 0 <= r[1] <= 100 for r in val["standard"]) else "bad tiers"
        if field in ("refund_tiers", "workorder_tiers", "credit_tiers"):
            ok = isinstance(val, list) and val and all({"up_to", "approver"} <= set(t) for t in val) and val[-1]["up_to"] is None
            return "" if ok else "tiers must end with up_to=null"
        if field == "remote_unlock": return "" if val.get("mode") in ("AUTO", "APPROVAL") else "mode must be AUTO or APPROVAL"
        if field == "early_access": return "" if "auto_hours" in val and val.get("approver") else "needs auto_hours + approver"
        if field == "vendors": return "" if isinstance(val, dict) else "must be object"
        return ""
    except Exception as e:
        return f"schema error: {e}"


def validate(raw: dict, doc_text: str) -> list[dict]:
    """raw: {field: {value, section, quote}} from an LLM or cache. Returns report rows. A field is ACCEPTED only if
    (1) schema ok, (2) its quote appears VERBATIM in the document, (3) every non-zero number in the value appears in the quote."""
    doc_n, rows = _norm(doc_text), []
    for f in KNOWN:
        r = raw.get(f)
        if not r or r.get("value") is None:
            rows.append({"field": f, "value": None, "section": "", "quote": "", "status": "missing", "reason": "not in document",
                         "required": f in REQUIRED}); continue
        val, quote = r.get("value"), r.get("quote", "")
        reason = _val_ok(f, val)
        if not reason and (not quote or _norm(quote) not in doc_n): reason = "quote is not verbatim in the document"
        if not reason and f in ("checkin_hour", "checkout_hour"):          # 15 is "3:00 PM" in the text
            q = _nums(quote)
            if str(int(val)) not in q and str(int(val) % 12 or 12) not in q:
                reason = "hour not supported by quote"
        elif not reason and f not in ("ota_rule", "emergency_rule", "sensitive_rule", "vendors", "verification", "exception_approver", "remote_unlock"):
            miss = {n for n in _nums(json.dumps(val)) if float(n) != 0} - _nums(quote)
            if miss:
                reason = f"numbers {sorted(miss)} not supported by quote"
        rows.append({"field": f, "value": val, "section": r.get("section", ""), "quote": quote,
                     "status": "rejected" if reason else "accepted", "reason": reason, "required": f in REQUIRED})
    return rows
