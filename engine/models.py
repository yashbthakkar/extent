"""Plain data objects shared by the whole engine."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional


@dataclass
class Reservation:
    id: str
    tenant_id: str
    property_name: str
    tier: str                 # standard | luxury
    guest_name: str
    phone_last4: str
    channel: str              # direct | airbnb | vrbo
    status: str               # confirmed | checked_in | checked_out | cancelled
    check_in: date
    check_out: date
    total_paid: float
    already_refunded: float = 0.0
    balance_due: float = 0.0
    code_resends: int = 0
    unlocks: int = 0
    prev_night_vacant: bool = True
    source: str = ""            # lineage: where this row came from

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days


@dataclass
class Request:
    message: str
    now: datetime
    sender_name: str = ""
    sender_phone_last4: str = ""
    authenticated_channel: bool = True   # message arrived inside the booking's own thread
    confirmed: bool = False              # guest explicitly confirmed an irreversible step
    shadow: bool = False                 # shadow mode: decide + draft, never execute


@dataclass
class Action:
    kind: str                 # cancel_booking | refund | resend_code | remote_unlock |
                              # schedule_early_code | create_work_order | comp_credit |
                              # notify_human | log_note
    amount: float = 0.0
    params: dict[str, Any] = field(default_factory=dict)
    why: str = ""

    def label(self) -> str:
        amt = f" ${self.amount:,.2f}" if self.amount else ""
        return f"{self.kind}{amt}"


@dataclass
class Decision:
    action: Action
    verdict: str              # AUTO | APPROVAL | BLOCK
    approver: str = ""
    level: int = 0
    checks: list[dict] = field(default_factory=list)   # [{rule, ok, detail}]


@dataclass
class RunResult:
    run_id: str
    tenant_id: str
    reservation_id: str
    intent: str = ""
    intent_source: str = "rules"
    severity: str = ""
    outcome: str = ""
    reply: str = ""
    reply_source: str = "template"
    trace: list[dict] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    executed: list[dict] = field(default_factory=list)
    queue_id: Optional[str] = None
    facts: dict[str, Any] = field(default_factory=dict)
    confidence: dict[str, Any] = field(default_factory=dict)   # {bin, why, sources}
