"""Tenant = one property manager's policy pack. Built from the GOLD layer (gold/*.json), never hand-typed."""
from __future__ import annotations
from dataclasses import dataclass, field

INF = float("inf")
# tier tuple: (max_amount, verdict, approver, level)  -- level = seniority of approver


@dataclass
class Tenant:
    id: str
    name: str
    units: int
    persona: str
    stack: dict
    checkin_hour: int
    checkout_hour: int
    cancellation: dict            # tier -> [(min_days_before, refund_pct)]
    nonrefundable_fee: float
    refund_tiers: list
    daily_refund_cap: float
    exception_approver: str
    exception_level: int
    verification: str             # "name" | "name+phone"
    max_code_resends: int
    max_unlocks: int
    remote_unlock: str            # AUTO | APPROVAL
    unlock_approver: str
    unlock_level: int
    early_auto_hours: float
    early_approver: str
    early_level: int
    workorder_tiers: list
    credit_tiers: list
    vendors: dict
    on_call: str
    notes: list = field(default_factory=list)
    sources: dict = field(default_factory=dict)   # field -> {doc, section, quote, version, origin}
    pack: dict = field(default_factory=dict)      # {doc, version, approved_by, approved_at}



from .packs import load_gold_packs   # noqa: E402  (after Tenant is defined)

TENANTS = load_gold_packs()
