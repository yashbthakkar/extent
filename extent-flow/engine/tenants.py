"""Two property-manager configs. SAME engine, DIFFERENT policy/tools/approvals.
Tool names are illustrative assumptions, not claims about any real customer."""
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


PALM = Tenant(
    id="palm", name="Palm Cottage Stays", units=16,
    persona="Owner-operator. Owner is the approver, by text message.",
    stack={"PMS": "Hostaway (assumed)", "Locks": "Smart locks via one API",
           "Tickets": "Shared inbox + Google Sheet", "Payments": "Owner's Stripe account",
           "Approvals": "Owner via SMS", "Escalation": "Owner's phone"},
    checkin_hour=16, checkout_hour=10,
    cancellation={"standard": [(7, 100), (3, 50), (0, 0)], "luxury": [(7, 100), (3, 50), (0, 0)]},
    nonrefundable_fee=0.0,
    refund_tiers=[(300, "AUTO", "", 0), (INF, "APPROVAL", "Owner (SMS)", 3)],
    daily_refund_cap=1500,
    exception_approver="Owner (SMS)", exception_level=3,
    verification="name",
    max_code_resends=3, max_unlocks=2,
    remote_unlock="AUTO", unlock_approver="", unlock_level=0,
    early_auto_hours=3, early_approver="Owner (SMS)", early_level=3,
    workorder_tiers=[(150, "AUTO", "", 0), (INF, "APPROVAL", "Owner (SMS)", 3)],
    credit_tiers=[(0, "AUTO", "", 0), (INF, "APPROVAL", "Owner (SMS)", 3)],
    vendors={"plumbing": "Joe's Plumbing", "hvac": "Island Air", "electrical": "Bright Electric",
             "appliance": "Fix-It Fred", "wifi": "Island Tech", "general": "Handyman Hal",
             "cleaning": "Coastal Cleaners"},   # no pest vendor on purpose -> approval
    on_call="Owner mobile",
    notes=["One simple cancellation policy",
           "Owner approves anything over $300 by SMS",
           "Name check is enough to verify a guest",
           "Remote unlock is auto-approved (owner trusts the flow)",
           "No pest vendor on file, so pest issues always go to the owner"],
)

SUMMIT = Tenant(
    id="summit", name="Summit Coast Collection", units=500,
    persona="Large operator. Tiered policies, shift leads, dispatchers, finance.",
    stack={"PMS": "Guesty (assumed)", "Locks": "Vendor lock cloud + 24/7 dispatcher",
           "Tickets": "Breezeway-style ticketing", "Payments": "Operating account, finance controls",
           "Approvals": "Slack approvals by role", "Escalation": "PagerDuty-style on-call"},
    checkin_hour=15, checkout_hour=11,
    cancellation={"standard": [(14, 100), (7, 50), (0, 0)], "luxury": [(30, 100), (14, 50), (0, 0)]},
    nonrefundable_fee=75.0,
    refund_tiers=[(150, "AUTO", "", 0), (1000, "APPROVAL", "Shift lead (Slack)", 2),
                  (INF, "APPROVAL", "Finance - 2-person rule", 4)],
    daily_refund_cap=10000,
    exception_approver="Shift lead (Slack)", exception_level=2,
    verification="name+phone",
    max_code_resends=2, max_unlocks=1,
    remote_unlock="APPROVAL", unlock_approver="Ops dispatcher (24/7)", unlock_level=2,
    early_auto_hours=2, early_approver="Ops dispatcher (24/7)", early_level=2,
    workorder_tiers=[(250, "AUTO", "", 0), (1000, "APPROVAL", "Owner portal", 3),
                     (INF, "APPROVAL", "Finance - PO required", 4)],
    credit_tiers=[(50, "AUTO", "", 0), (INF, "APPROVAL", "Shift lead (Slack)", 2)],
    vendors={"plumbing": "Pool: PlumbPro", "hvac": "Pool: CoastHVAC", "electrical": "Pool: VoltCo",
             "appliance": "Pool: ApplianceDoc", "wifi": "Pool: NetFix", "general": "Pool: HandyCo",
             "cleaning": "Pool: SparkTurn", "pest": "Pool: BugOut"},
    on_call="On-call rotation",
    notes=["Cancellation policy differs by property tier (standard vs luxury)",
           "$75 non-refundable admin fee",
           "Refund approvals are tiered: auto <= $150, shift lead <= $1,000, finance above",
           "Name AND phone last-4 required to verify a guest",
           "Remote unlock needs the 24/7 dispatcher to approve",
           "Work orders auto up to $250 with pre-approved vendor pools"],
)

TENANTS = {PALM.id: PALM, SUMMIT.id: SUMMIT}
