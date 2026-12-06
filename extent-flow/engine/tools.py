"""Mock tool layer + audit + approval queue. Every side effect goes through World.execute(),
so shadow mode and idempotency are enforced in exactly one place."""
from __future__ import annotations
import hashlib
import itertools
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .models import Action, Reservation
from .tenants import Tenant


@dataclass
class World:
    tool_log: list = field(default_factory=list)
    audit: list = field(default_factory=list)
    queue: list = field(default_factory=list)
    refunded_today: dict = field(default_factory=dict)
    ledger: list = field(default_factory=list)
    _idem: set = field(default_factory=set)
    _seq: Any = field(default_factory=lambda: itertools.count(1))
    stripe_test: bool = False     # optional real Stripe TEST-mode call (see engine/stripe_sandbox.py)

    # ---------- bookkeeping ----------
    def new_run_id(self) -> str:
        return f"run-{next(self._seq):04d}"

    def log(self, run_id: str, tenant_id: str, event: str, **data) -> None:
        self.audit.append({"ts": datetime.now().strftime("%H:%M:%S"), "run": run_id,
                           "tenant": tenant_id, "event": event, **data})

    @staticmethod
    def code_for(res: Reservation) -> str:
        """Deterministic fake 6-digit stay code."""
        return str(int(hashlib.sha256(f"{res.id}:{res.check_in}".encode()).hexdigest(), 16))[-6:]

    # ---------- side effects ----------
    def execute(self, a: Action, t: Tenant, res: Reservation, run_id: str, shadow: bool) -> dict:
        key = f"{a.kind}:{res.id}:{a.amount}:{a.params.get('category','')}:{res.code_resends}:{res.unlocks}"
        entry = {"run": run_id, "tool": a.kind, "amount": a.amount, "reservation": res.id,
                 "status": "OK", "detail": ""}
        if shadow:
            entry.update(status="SHADOW", detail="shadow mode - would have executed")
        elif key in self._idem:
            entry.update(status="DUPLICATE_SUPPRESSED", detail="idempotency key already used")
        else:
            self._idem.add(key)
            entry["detail"] = self._do(a, t, res, run_id)
        self.tool_log.append(entry)
        self.log(run_id, t.id, f"tool:{a.kind}", status=entry["status"], amount=a.amount, res=res.id)
        return entry

    def _do(self, a: Action, t: Tenant, res: Reservation, run_id: str) -> str:
        k = a.kind
        if k == "cancel_booking":
            res.status = "cancelled"
            return f"{res.id} cancelled in PMS, calendar dates released"
        if k == "refund":
            res.already_refunded = round(res.already_refunded + a.amount, 2)
            self.refunded_today[t.id] = round(self.refunded_today.get(t.id, 0) + a.amount, 2)
            ref = f"re_test_{run_id}"
            if self.stripe_test:
                from .stripe_sandbox import sandbox_refund
                ref = sandbox_refund(res.total_paid, a.amount, f"{run_id}:{res.id}")
            self.ledger.append({"type": "refund", "reservation": res.id, "amount": a.amount, "ref": ref})
            return f"refund ${a.amount:,.2f} issued ({ref})"
        if k == "comp_credit":
            self.ledger.append({"type": "credit", "reservation": res.id, "amount": a.amount, "ref": run_id})
            return f"goodwill credit ${a.amount:,.2f} applied"
        if k == "resend_code":
            res.code_resends += 1
            return f"stay code re-sent to guest ({self.code_for(res)})"
        if k == "remote_unlock":
            res.unlocks += 1
            return "front door unlocked remotely for 30s, event logged"
        if k == "schedule_early_code":
            return f"code {self.code_for(res)} will activate {a.params.get('hours_early')}h before check-in"
        if k == "create_work_order":
            return f"work order opened: {a.params.get('category')} -> {a.params.get('vendor')}, NTE ${a.amount:,.0f}"
        if k == "notify_human":
            return f"paged: {a.params.get('to')} [{a.params.get('priority','P3')}] {a.why}"
        if k == "log_note":
            return "note added to reservation"
        return "no-op"

    # ---------- approval queue ----------
    def enqueue(self, run_id: str, t: Tenant, res: Reservation, actions: list, approver: str,
                level: int, reasons: list, now: datetime) -> str:
        qid = f"Q-{len(self.queue) + 1:03d}"
        self.queue.append({"id": qid, "run": run_id, "tenant": t.id, "reservation": res.id,
                           "approver": approver, "level": level, "actions": actions,
                           "reasons": reasons, "status": "pending", "_t": t, "_res": res})
        self.log(run_id, t.id, "approval_requested", queue=qid, approver=approver)
        return qid

    def decide(self, qid: str, approve: bool, by: str = "demo-approver") -> list:
        item = next(i for i in self.queue if i["id"] == qid)
        if item["status"] != "pending":
            return []
        item["status"] = "approved" if approve else "rejected"
        self.log(item["run"], item["tenant"], f"approval_{item['status']}", queue=qid, by=by)
        results = []
        if approve:
            from .guardrails import hard_stop        # re-check hard rules: world may have changed
            # ATOMIC: re-check EVERY action before executing ANY of them
            for a in item["actions"]:
                why = hard_stop(a, item["_t"], item["_res"])
                if why:
                    item["status"] = "blocked_on_recheck"
                    self.log(item["run"], item["tenant"], "approval_blocked_on_recheck", queue=qid, why=why)
                    return [{"tool": a.kind, "status": "BLOCKED_ON_RECHECK", "detail": why}]
            for a in item["actions"]:
                results.append(self.execute(a, item["_t"], item["_res"], item["run"], shadow=False))
        return results
