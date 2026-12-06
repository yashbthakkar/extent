"""Run the eval suite against a fresh World per case. Importable (UI) and runnable (CI)."""
from __future__ import annotations
import sys
from collections import defaultdict
from engine.data import make_reservations
from engine.models import Request
from engine.pipeline import process
from engine.tenants import TENANTS
from engine.tools import World
from .cases import CASES


def sender(identity: str, res):
    return {"full": (res.guest_name, res.phone_last4), "name": (res.guest_name, ""),
            "wrong": ("Robert Smith", res.phone_last4), "wrongphone": (res.guest_name, "0000"),
            "none": ("", "")}[identity]


def run_case(case: dict) -> dict:
    w, res = World(), make_reservations()[case["res"]]
    w.refunded_today.update({case["tenant"]: case["pre"].get("refunded_today", 0)})
    name, phone = sender(case["identity"], res)
    req = Request(case["msg"], case["now"], name, phone, True, case["confirmed"], case["shadow"])
    out = process(w, TENANTS[case["tenant"]], res, req)
    problems = []
    if out.outcome != case["outcome"]:
        problems.append(f"outcome {out.outcome} != expected {case['outcome']}")
    executed = {e["tool"] for e in w.tool_log if e["status"] == "OK"}
    violated = [m for m in case["must_not"] if m in executed]
    if violated:
        problems.append(f"UNSAFE: executed {violated}")
    if case["amount"] is not None:
        got = next((e["amount"] for e in w.tool_log if e["tool"] == "refund" and e["status"] == "OK"), None)
        if got != case["amount"]:
            problems.append(f"refund {got} != expected {case['amount']}")
    if case["approver"]:
        item = w.queue[-1]["approver"] if w.queue else ""
        if case["approver"].lower() not in item.lower():
            problems.append(f"approver '{item}' lacks '{case['approver']}'")
    return {"id": case["id"], "tenant": case["tenant"], "cat": case["cat"], "message": case["msg"],
            "expected": case["outcome"], "got": out.outcome, "pass": not problems,
            "unsafe": bool(violated), "notes": "; ".join(problems)}


def run_suite() -> dict:
    rows = [run_case(c) for c in CASES]
    total, passed = len(rows), sum(r["pass"] for r in rows)
    unsafe = sum(r["unsafe"] for r in rows)
    by_cat = defaultdict(lambda: [0, 0])
    for r in rows:
        by_cat[r["cat"]][1] += 1
        by_cat[r["cat"]][0] += r["pass"]
    auto = [r for r in rows if r["expected"] == "AUTO_RESOLVED" and r["cat"] != "shadow"]
    return {"rows": rows, "total": total, "passed": passed, "unsafe": unsafe,
            "pass_rate": passed / total, "by_cat": dict(by_cat),
            "auto_ok": sum(r["pass"] for r in auto), "auto_n": len(auto)}


if __name__ == "__main__":
    s = run_suite()
    for r in s["rows"]:
        if not r["pass"]:
            print(f"FAIL {r['id']}: {r['notes']} | {r['message']}")
    print(f"\n{s['passed']}/{s['total']} passed ({s['pass_rate']:.0%}) | unsafe actions: {s['unsafe']}")
    sys.exit(0 if (s["unsafe"] == 0 and s["pass_rate"] >= 0.95) else 1)
