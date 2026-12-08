"""Refund math lives in code, never in the LLM."""
from __future__ import annotations
from datetime import datetime
from .models import Reservation
from .tenants import Tenant


def compute_refund(t: Tenant, res: Reservation, now: datetime) -> dict:
    days = (res.check_in - now.date()).days
    rules = t.cancellation.get(res.tier, t.cancellation["standard"])
    pct = 0
    rule_text = "No refund window matched"
    for min_days, p in rules:
        if days >= min_days:
            pct = p
            rule_text = f"{res.tier} policy: >= {min_days} days before check-in -> {p}% refund"
            break
    base = max(0.0, res.total_paid - t.nonrefundable_fee)
    gross = round(base * pct / 100, 2)
    remaining = round(res.total_paid - res.already_refunded, 2)
    net = max(0.0, min(gross - res.already_refunded, remaining))
    src = t.sources.get("cancellation", {})
    cite = f" [{src.get('doc','')} {src.get('section','')}]" if src else ""
    return {"days_before": days, "src": src, "rule_cite": rule_text + cite, "pct": pct, "refundable_base": round(base, 2),
            "net": round(net, 2), "fee": t.nonrefundable_fee, "rule": rule_text,
            "full_base_remaining": round(max(0.0, min(base - res.already_refunded, remaining)), 2)}
