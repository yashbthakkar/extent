"""The agent loop:  intake -> intent -> verify/plan -> guardrails -> execute-or-queue -> reply -> audit.
LLM proposes (intent, wording). Code disposes (money, door, approvals)."""
from __future__ import annotations
from typing import Optional

from . import llm, nlu, replies
from .guardrails import Ctx, evaluate
from .models import Action, Decision, Request, Reservation, RunResult
from .tenants import Tenant
from .tools import World
from .workflows import build_plan


def process(world: World, t: Tenant, res: Reservation, req: Request, use_llm: bool = False) -> RunResult:
    run_id = world.new_run_id()
    out = RunResult(run_id=run_id, tenant_id=t.id, reservation_id=res.id)
    c = Ctx(tenant=t, res=res, req=req, world=world)

    def step(name: str, status: str, detail: str):
        out.trace.append({"step": name, "status": status, "detail": detail})

    # 0 ---- lineage: where does the data behind this decision come from?
    step("0. Data lineage", "OK", f"reservation: {res.source or 'n/a'} | policy: {t.pack.get('doc','n/a')} {t.pack.get('version','')} "
         f"(approved by {t.pack.get('approved_by','n/a')} on {t.pack.get('approved_at','n/a')}) | tools: mock adapters")

    # 1 ---- intake
    inj, legal = nlu.has_injection(req.message), nlu.has_legal(req.message)
    step("1. Intake & safety scan", "WARN" if (inj or legal) else "OK",
         f"injection={inj}, legal_language={legal}; message treated as DATA, never as instructions")

    # 2 ---- intent
    in_stay = res.status == "checked_in"
    intent, src = nlu.classify_intent(req.message, in_stay), "rules"
    if use_llm and llm.available() and intent not in ("security", "legal", "emergency"):
        guess = llm.classify(req.message)
        if guess and guess != intent:
            step("2a. LLM suggestion", "INFO", f"LLM said '{guess}', rules said '{intent}' -> rules win on safety-relevant disagreements")
            if intent == "other":
                intent, src = guess, "llm"
    out.intent, out.intent_source = intent, src
    step("2. Intent", "OK", f"{intent} (source: {src})")

    # 3 ---- plan (verification happens inside)
    plan = build_plan(c, intent)
    out.facts = plan.facts
    out.severity = plan.facts.get("severity", "")
    if plan.need_verification:
        step("3. Identity verification", "WAIT", f"policy: {t.verification}. Nothing is revealed or executed until verified")
    elif plan.escalate:
        step("3. Plan", "ESCALATE", plan.escalate)
    else:
        v = "verified" if c.verified else "not required for this workflow"
        step("3. Identity / plan", "OK", f"identity: {v}; proposed {len(plan.actions)} action(s): "
             + ", ".join(a.label() for a in plan.actions))

    # 4 ---- decisions
    if plan.need_verification:
        out.outcome = "NEEDS_VERIFICATION"
    elif plan.escalate:
        page = Action("notify_human", params={"to": t.on_call, "priority": plan.priority}, why=plan.escalate)
        out.decisions = [evaluate(page, c)]
        out.outcome = "ESCALATED_TO_HUMAN"
        out.executed.append(world.execute(page, t, res, run_id, req.shadow))
    else:
        out.decisions = [evaluate(a, c) for a in plan.actions]
        blocked = [d for d in out.decisions if d.verdict == "BLOCK"]
        needs = [d for d in out.decisions if d.verdict == "APPROVAL"]
        if blocked:
            why = "; ".join(x["detail"] for d in blocked for x in d.checks if not x["ok"])
            page = Action("notify_human", params={"to": t.on_call, "priority": "P2"}, why=f"Guardrail blocked: {why}")
            out.decisions.append(evaluate(page, c))
            out.outcome = "ESCALATED_TO_HUMAN"
            plan.escalate = f"Guardrail blocked: {why}"
            out.executed.append(world.execute(page, t, res, run_id, req.shadow))
        elif plan.requires_confirmation and not req.confirmed and not req.shadow:
            out.outcome = "AWAITING_GUEST_CONFIRMATION"
        elif needs:
            top = max(needs, key=lambda d: d.level)
            out.outcome = "NEEDS_APPROVAL"
            if not req.shadow:
                reasons = [x["detail"] for d in needs for x in d.checks if not x["ok"]]
                out.queue_id = world.enqueue(run_id, t, res, [d.action for d in out.decisions], top.approver, top.level, reasons, req.now)
        else:
            out.outcome = "AUTO_RESOLVED"
            for d in out.decisions:
                out.executed.append(world.execute(d.action, t, res, run_id, req.shadow))
        step("4. Guardrails", "OK" if out.outcome in ("AUTO_RESOLVED", "AWAITING_GUEST_CONFIRMATION") else "GATED",
             " | ".join(f"{d.action.label()} -> {d.verdict}" + (f" ({d.approver})" if d.approver else "") for d in out.decisions))

    step("5. Execution", "SHADOW" if req.shadow else "OK",
         ("Shadow mode: nothing executed. " if req.shadow else "") +
         (f"{len(out.executed)} tool call(s)" + (f"; queued as {out.queue_id}" if out.queue_id else "")))

    # 5 ---- reply
    approver = max((d for d in out.decisions if d.verdict == "APPROVAL"), key=lambda d: d.level, default=None)
    reply = replies.compose(out.outcome, intent, c, plan, out.decisions, out.executed, approver.approver if approver else "", req.shadow)
    out.reply, out.reply_source = reply, "template"
    if use_llm and llm.available() and out.outcome not in ("ESCALATED_TO_HUMAN",):
        polished = llm.polish(reply)
        if polished:
            out.reply, out.reply_source = polished, "llm (output-guarded)"
            step("6. Reply", "OK", "LLM rephrased; output guard confirmed no new numbers/amounts/codes")
        else:
            step("6. Reply", "OK", "template used (LLM unavailable or output guard rejected it)")
    else:
        step("6. Reply", "OK", "deterministic template")

    out.confidence = _confidence(out, plan, intent, src)
    step("7. Confidence", out.confidence["bin"], out.confidence["why"])
    world.log(run_id, t.id, "run_complete", intent=intent, outcome=out.outcome, res=res.id, shadow=req.shadow)
    return out


def _confidence(out: RunResult, plan, intent: str, intent_src: str) -> dict:
    """HIGH = answer/decision fully backed by document rules; MEDIUM = partly (strict defaults, LLM intent, partial match); LOW = not in source."""
    used = [sc for d in out.decisions for ck in d.checks for sc in ck.get("src", [])]
    if intent == "info":
        h = plan.facts["hit"]
        return {"bin": h["bin"], "why": h["why"], "sources": [f"{h['section']}: {h['quote']}"] if h["quote"] else []}
    if intent in ("other", "modify"):
        return {"bin": "LOW", "why": "NOT IN SOURCE: no automated workflow / no rule covers this request", "sources": []}
    defaults = sorted({sc["field"] for sc in used if sc["origin"] == "default"})
    if defaults:
        return {"bin": "MEDIUM", "why": f"rule(s) not stated in the document, strict default used: {', '.join(defaults)}", "sources": []}
    if intent_src == "llm":
        return {"bin": "MEDIUM", "why": "intent suggested by the LLM, not by a rule", "sources": []}
    seen = sorted({f"{sc['doc']} {sc['section']}" for sc in used})
    return {"bin": "HIGH", "why": "every rule applied is quoted from the manager's document", "sources": seen}
