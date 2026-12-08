"""Deterministic guardrails. The LLM never reaches this layer's decisions.
evaluate(action) -> Decision(AUTO | APPROVAL | BLOCK) with a visible checklist."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any

from .models import Action, Decision, Reservation, Request
from .tenants import Tenant


@dataclass
class Ctx:
    tenant: Tenant
    res: Reservation
    req: Request
    world: Any
    verified: bool = False


def _chk(rule: str, ok: bool, detail: str, t: Tenant = None, *fields: str) -> dict:
    """Every rule check can carry the document source(s) it came from (the gold-layer provenance)."""
    src = [t.sources[f] | {"field": f} for f in fields if t and f in t.sources]
    return {"rule": rule, "ok": ok, "detail": detail, "src": src}


def _tier(tiers: list, amount: float):
    for t in tiers:
        if amount <= t[0]:
            return t
    return tiers[-1]


def stay_window(t: Tenant, res: Reservation):
    return (datetime.combine(res.check_in, time(t.checkin_hour)),
            datetime.combine(res.check_out, time(t.checkout_hour)))


def hard_stop(a: Action, t: Tenant, res: Reservation) -> str:
    """Re-checked at approval time, because the world can change while a request waits."""
    if a.kind == "refund":
        remaining = res.total_paid - res.already_refunded
        if a.amount > remaining + 0.001:
            return f"refund ${a.amount:,.2f} now exceeds remaining ${remaining:,.2f}"
        if res.channel != "direct":
            return "booking is not a direct booking"
    if a.kind == "cancel_booking" and res.status != "confirmed":
        return f"reservation is now '{res.status}'"
    return ""


def evaluate(a: Action, c: Ctx) -> Decision:
    fn = {"refund": _refund, "cancel_booking": _cancel, "resend_code": _access,
          "remote_unlock": _access, "schedule_early_code": _access,
          "create_work_order": _workorder, "comp_credit": _credit}.get(a.kind)
    if fn is None:                                   # notify_human, log_note: safe by construction
        return Decision(a, "AUTO", checks=[_chk("Read-only / notification action", True, "no money, no door")])
    return fn(a, c)


# ---------------------------------------------------------------- money
def _refund(a: Action, c: Ctx) -> Decision:
    t, res, w = c.tenant, c.res, c.world
    remaining = round(res.total_paid - res.already_refunded, 2)
    checks = [
        _chk("Refund <= amount paid minus already refunded", 0 < a.amount <= remaining + 0.001,
             f"${a.amount:,.2f} vs ${remaining:,.2f} remaining"),
        _chk("Direct booking (we hold the payment)", res.channel == "direct", f"channel = {res.channel}", t, "ota_rule"),
        _chk("Amount computed by policy engine, not by guest or LLM", True, a.params.get("rule", ""), t, "cancellation", "nonrefundable_fee"),
    ]
    if not all(x["ok"] for x in checks):
        return Decision(a, "BLOCK", checks=checks)
    today = w.refunded_today.get(t.id, 0.0)
    cap_ok = today + a.amount <= t.daily_refund_cap
    checks.append(_chk("Tenant daily refund cap", cap_ok,
                       f"${today:,.2f} already today + ${a.amount:,.2f} vs cap ${t.daily_refund_cap:,.0f}", t, "daily_refund_cap"))
    _, verdict, approver, level = _tier(t.refund_tiers, a.amount)
    checks.append(_chk("Refund approval tier", verdict == "AUTO",
                       f"${a.amount:,.2f} -> {'auto' if verdict == 'AUTO' else approver}", t, "refund_tiers"))
    if a.params.get("exception"):
        verdict = "APPROVAL"
        if level < t.exception_level:
            approver, level = t.exception_approver, t.exception_level
        checks.append(_chk("Exception to policy always needs a human", False, "goodwill refund beyond policy", t, "exception_approver"))
    if not cap_ok:
        verdict, approver, level = "APPROVAL", t.refund_tiers[-1][2] or "Manager review", t.refund_tiers[-1][3]
    return Decision(a, verdict, approver, level, checks)


def _cancel(a: Action, c: Ctx) -> Decision:
    res = c.res
    checks = [
        _chk("Reservation is cancellable (confirmed, pre-arrival)", res.status == "confirmed", f"status = {res.status}"),
        _chk("Guest identity verified", c.verified, "name/phone check", c.tenant, "verification"),
        _chk("Guest explicitly confirmed (irreversible step)", c.req.confirmed or c.req.shadow,
             "confirmed" if c.req.confirmed else "waiting for guest YES"),
    ]
    hard = checks[0]["ok"] and checks[1]["ok"]
    return Decision(a, "AUTO" if hard else "BLOCK", checks=checks)


def _credit(a: Action, c: Ctx) -> Decision:
    _, verdict, approver, level = _tier(c.tenant.credit_tiers, a.amount)
    return Decision(a, verdict, approver, level,
                    [_chk("Goodwill credit tier", verdict == "AUTO",
                          f"${a.amount:,.2f} -> {'auto' if verdict == 'AUTO' else approver}", c.tenant, "credit_tiers")])


# ---------------------------------------------------------------- spend
def _workorder(a: Action, c: Ctx) -> Decision:
    t = c.tenant
    cat = a.params.get("category", "general")
    vendor_ok = cat in t.vendors
    checks = [_chk("Vendor on approved list for this category", vendor_ok, a.params.get("vendor", "none"), t, "vendors")]
    _, verdict, approver, level = _tier(t.workorder_tiers, a.amount)
    checks.append(_chk("Not-to-exceed within auto limit", verdict == "AUTO",
                       f"NTE ${a.amount:,.0f} -> {'auto' if verdict == 'AUTO' else approver}", t, "workorder_tiers"))
    sensitive = bool(a.params.get("sensitive"))
    checks.append(_chk("Not a health/liability issue (bed bugs, mold, sewage...)", not sensitive,
                       "sensitive - human decides scope and vendor" if sensitive else "routine repair", t, "sensitive_rule"))
    if not vendor_ok or sensitive:
        verdict, approver, level = "APPROVAL", "Owner (SMS)" if t.id == "palm" else "Ops dispatcher (24/7)", 3
    return Decision(a, verdict, approver, level, checks)


# ---------------------------------------------------------------- door access
def _access(a: Action, c: Ctx) -> Decision:
    t, res, req = c.tenant, c.res, c.req
    start, end = stay_window(t, res)
    checks = [
        _chk("Guest identity verified", c.verified,
             "name match" + (" + phone last-4" if t.verification == "name+phone" else ""), t, "verification"),
        _chk("Reservation active (confirmed or checked-in)", res.status in ("confirmed", "checked_in"), f"status = {res.status}"),
        _chk("Paid in full", res.balance_due <= 0, f"balance due ${res.balance_due:,.2f}"),
    ]
    if a.kind in ("resend_code", "remote_unlock"):
        checks.append(_chk("Inside stay window (never outside check-in -> check-out)",
                           start <= req.now <= end, f"{start:%b %d %H:%M} -> {end:%b %d %H:%M}, now {req.now:%b %d %H:%M}", t, "checkin_hour", "checkout_hour"))
    if a.kind == "resend_code":
        checks.append(_chk("Code re-send cap (abuse / lock-fault signal)", res.code_resends < t.max_code_resends,
                           f"{res.code_resends} of {t.max_code_resends} used", t, "max_code_resends"))
    if a.kind == "remote_unlock":
        checks.append(_chk("Remote-unlock cap per stay", res.unlocks < t.max_unlocks, f"{res.unlocks} of {t.max_unlocks} used", t, "max_unlocks"))
    if a.kind == "schedule_early_code":
        checks.append(_chk("Before departure", req.now < end, f"check-out {end:%b %d %H:%M}"))
    if not all(x["ok"] for x in checks):
        return Decision(a, "BLOCK", checks=checks)

    if a.kind == "remote_unlock" and t.remote_unlock == "APPROVAL":
        checks.append(_chk("Tenant requires human approval for remote unlock", False, t.unlock_approver, t, "remote_unlock"))
        return Decision(a, "APPROVAL", t.unlock_approver, t.unlock_level, checks)
    if a.kind == "schedule_early_code":
        hrs = a.params.get("hours_early", 0)
        ok_vac, ok_hrs = res.prev_night_vacant, hrs <= t.early_auto_hours
        checks.append(_chk("Previous night vacant (no overlap with another guest)", ok_vac,
                           "vacant" if ok_vac else "previous guest may still be in unit", t, "early_access"))
        checks.append(_chk("Within auto early-access limit", ok_hrs, f"{hrs}h requested vs {t.early_auto_hours}h auto", t, "early_access"))
        if not (ok_vac and ok_hrs):
            return Decision(a, "APPROVAL", t.early_approver, t.early_level, checks)
    return Decision(a, "AUTO", checks=checks)
