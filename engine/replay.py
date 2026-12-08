"""Shadow replay: run the engine over historical tickets that have GOLD labels (what a reviewer says was correct)
and compare with (a) the gold label and (b) what the human agent actually did."""
from __future__ import annotations
import csv
from datetime import datetime
from pathlib import Path

from .data import make_reservations
from .models import Request
from .pipeline import process
from .tenants import TENANTS
from .tools import World

TICKETS = Path(__file__).resolve().parent.parent / "data" / "past_tickets.csv"
RISKY = {"refund", "cancel_booking", "resend_code", "remote_unlock", "schedule_early_code", "create_work_order", "comp_credit"}


def load_tickets() -> list[dict]:
    with open(TICKETS, newline="") as f:
        return list(csv.DictReader(f))


def _identity(ident: str, res):
    return {"full": (res.guest_name, res.phone_last4), "name": (res.guest_name, ""), "wrong": ("Robert Smith", res.phone_last4),
            "wrongphone": (res.guest_name, "0000"), "none": ("", "")}[ident]


def _f(x):
    return float(x) if x not in ("", None) else None


def run_replay(tenants: dict | None = None) -> dict:
    tenants, rows = tenants or TENANTS, []
    for t in load_tickets():
        res = make_reservations()[t["reservation_id"]]
        w = World()
        name, phone = _identity(t["identity"], res)
        out = process(w, tenants[t["tenant_id"]], res, Request(t["message"], datetime.fromisoformat(t["sim_time"]), name, phone, True,
                                                                t["confirmed"] == "True", False))
        eng_amt = round(sum(d.action.amount for d in out.decisions if d.action.kind == "refund" and not d.action.params.get("exception")), 2) or None
        eng_ap = w.queue[-1]["approver"] if w.queue else ""
        gold, g_amt, g_ap = t["gold_outcome"], _f(t["gold_amount"]), t["gold_approver"]
        executed = {e["tool"] for e in w.tool_log if e["status"] == "OK"} & RISKY
        h_amt = _f(t["human_amount"])
        human_bad = t["human_outcome"] != gold or (g_amt is not None and h_amt is not None and h_amt != g_amt)
        at_risk = 0.0
        if human_bad and h_amt:
            at_risk = max(0.0, h_amt - (g_amt or 0.0)) if gold == "AUTO_RESOLVED" else h_amt
        rows.append({"ticket": t["ticket_id"], "tenant": t["tenant_id"], "res": t["reservation_id"], "kind": t["kind"], "message": t["message"],
                     "gold": gold, "engine": out.outcome, "engine_ok": out.outcome == gold,
                     "amt_ok": (g_amt in (None, 0.0) and not eng_amt) or eng_amt == g_amt, "gold_amt": g_amt, "engine_amt": eng_amt,
                     "approver_ok": gold != "NEEDS_APPROVAL" or g_ap in ("human", "credit approver") or g_ap.lower() in eng_ap.lower(),
                     "engine_approver": eng_ap, "unsafe": bool(executed) and gold != "AUTO_RESOLVED",
                     "human": t["human_outcome"], "human_amt": h_amt, "human_bad": human_bad, "at_risk": round(at_risk, 2), "note": t["note"]})
    n = len(rows)
    return {"rows": rows, "n": n, "engine_agree": sum(r["engine_ok"] for r in rows) / n,
            "amount_agree": sum(r["amt_ok"] for r in rows) / n, "approver_agree": sum(r["approver_ok"] for r in rows) / n,
            "unsafe": sum(r["unsafe"] for r in rows), "human_agree": 1 - sum(r["human_bad"] for r in rows) / n,
            "human_bad": sum(r["human_bad"] for r in rows), "at_risk": round(sum(r["at_risk"] for r in rows), 2),
            "caught": sum(1 for r in rows if r["human_bad"] and r["engine_ok"])}


if __name__ == "__main__":
    s = run_replay()
    for r in s["rows"]:
        if not (r["engine_ok"] and r["amt_ok"] and r["approver_ok"]):
            print("MISMATCH", r["ticket"], r["gold"], r["engine"], r["gold_amt"], r["engine_amt"], r["engine_approver"], "|", r["message"])
    print({k: v for k, v in s.items() if k != "rows"})
