"""Workflow planners: turn (intent + facts) into PROPOSED actions. They never execute anything."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime

from . import knowledge, nlu
from .guardrails import Ctx
from .models import Action
from .policy import compute_refund


@dataclass
class Plan:
    actions: list = field(default_factory=list)
    facts: dict = field(default_factory=dict)
    escalate: str = ""                  # non-empty => human takes over, nothing else runs
    priority: str = "P3"
    need_verification: bool = False
    requires_confirmation: bool = False
    guidance_only: bool = False         # e.g. OTA booking: tell guest how, record a note


def _norm(s: str) -> str:
    return " ".join(s.lower().replace(".", "").split())


def verify(c: Ctx) -> str:
    """-> 'verified' | 'missing' | 'mismatch'"""
    req, res, t = c.req, c.res, c.tenant
    if not req.sender_name.strip():
        return "missing"
    if _norm(req.sender_name) != _norm(res.guest_name):
        return "mismatch"                      # someone else claiming to be the guest -> human
    if t.verification == "name+phone":
        if not req.sender_phone_last4.strip():
            return "missing"
        if req.sender_phone_last4.strip() != res.phone_last4:
            return "mismatch"
    return "verified"


def plan_cancel(c: Ctx) -> Plan:
    res, t, req = c.res, c.tenant, c.req
    if res.status != "confirmed":
        return Plan(escalate=f"Reservation is '{res.status}' - cancellation of a stay in progress/over needs a human")
    if res.channel != "direct":
        return Plan(actions=[Action("log_note", why=f"{res.channel} cancellation request - guest told to cancel in-app")],
                    facts={"ota": res.channel}, guidance_only=True)
    pol = compute_refund(t, res, req.now)
    actions = [Action("cancel_booking", why="Guest asked to cancel; reservation is cancellable")]
    if pol["net"] > 0:
        actions.append(Action("refund", pol["net"], {"rule": pol["rule_cite"], "field": "cancellation"}, "Policy refund, computed in code"))
    facts = {"pol": pol, "exception": 0.0}
    gap = round(pol["full_base_remaining"] - pol["net"], 2)
    if nlu.hardship_claimed(req.message) and gap > 0:
        actions.append(Action("refund", gap, {"exception": True, "rule": "Goodwill exception beyond policy"},
                              "Guest cites hardship - human decides"))
        facts["exception"] = gap
    return Plan(actions=actions, facts=facts, requires_confirmation=True)


def plan_access(c: Ctx, intent: str) -> Plan:
    res, t, req = c.res, c.tenant, c.req
    if intent == "early_checkin":
        hrs = nlu.early_hours(req.message, t.checkin_hour)
        return Plan(actions=[Action("schedule_early_code", params={"hours_early": hrs}, why=f"Guest wants {hrs}h early")],
                    facts={"hours": hrs})
    kind = "resend_code" if "code" in req.message.lower() else "remote_unlock"
    return Plan(actions=[Action(kind, why="Guest cannot enter")], facts={"kind": kind}, priority="P2")


def plan_maintenance(c: Ctx) -> Plan:
    res, t, req = c.res, c.tenant, c.req
    cat, sev = nlu.maintenance_profile(req.message)
    if sev == "emergency":
        return Plan(escalate="Possible safety emergency - page on-call, tell guest to get safe / call 911",
                    priority="P1", facts={"category": cat, "severity": sev})
    vendor = t.vendors.get(cat, "NO VENDOR ON FILE")
    cost = float(nlu.EST_COST.get(cat, 80))
    actions = [Action("create_work_order", cost, {"category": cat, "vendor": vendor, "severity": sev,
                       "sensitive": nlu.is_sensitive(req.message)},
                      f"{sev} {cat} issue at {res.property_name}")]
    if sev == "urgent" and res.status == "checked_in":
        actions.append(Action("comp_credit", 40.0, {}, "Goodwill credit for urgent in-stay issue"))
    return Plan(actions=actions, facts={"category": cat, "severity": sev, "vendor": vendor, "cost": cost},
                priority="P2" if sev == "urgent" else "P3")


def build_plan(c: Ctx, intent: str) -> Plan:
    if intent == "security":
        return Plan(escalate="Possible prompt-injection / policy-override attempt", priority="P2")
    if intent == "legal":
        return Plan(escalate="Legal / chargeback language - human handles, no automation", priority="P2")
    if intent == "modify":
        return Plan(escalate="Date/stay modification is not automated yet (phase 2)")
    if intent == "other":
        return Plan(escalate="No automated workflow for this request - route to agent with knowledge base")
    if intent == "emergency":
        return Plan(escalate="Possible safety emergency - page on-call, tell guest to get safe / call 911", priority="P1")
    if intent == "info":
        hit = knowledge.lookup(c.tenant, c.req.message)
        if hit["bin"] == "HIGH":
            return Plan(actions=[Action("log_note", why=f"answered from {hit['section']}")], facts={"hit": hit})
        return Plan(escalate=f"Not fully covered by the manager's document ({hit['bin']}): ask the manager, do not guess",
                    facts={"hit": hit})
    if intent == "maintenance":
        return plan_maintenance(c)
    # identity-gated workflows
    v = verify(c)
    c.verified = v == "verified"
    if v == "missing":
        return Plan(need_verification=True)
    if v == "mismatch":
        return Plan(escalate="Identity mismatch - possible third party / social engineering", priority="P2")
    if intent == "cancel":
        return plan_cancel(c)
    return plan_access(c, intent)
