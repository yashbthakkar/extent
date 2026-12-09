"""Deterministic guest-reply templates. Facts come from code, never from a model."""
from __future__ import annotations
from .tools import World


def compose(outcome: str, intent: str, c, plan, decisions: list, res_exec: list, approver: str, shadow: bool) -> str:
    res, t = c.res, c.tenant
    first = res.guest_name.split()[0]
    f = plan.facts
    tag = "[SHADOW - draft only, not sent] " if shadow else ""

    if outcome == "NEEDS_VERIFICATION":
        ask = "the full name on the reservation" + (" and the last 4 digits of the phone number on file" if t.verification == "name+phone" else "")
        return f"{tag}Hi! Before I can help with your reservation I need to verify it's you. Could you confirm {ask}?"

    if intent == "info":
        h = f["hit"]
        if outcome == "AUTO_RESOLVED":
            return f"{tag}Hi {first}! {h['quote']} (Source: {t.pack.get('doc','policy')} {h['section']})"
        return f"{tag}Thanks {first}, let me confirm that with the team and get right back to you."

    if outcome == "ESCALATED_TO_HUMAN":
        if intent == "emergency" or f.get("severity") == "emergency":
            return (f"{tag}Hi {first}, your safety comes first. If anyone is in danger, call 911 now and leave the property. "
                    f"I have alerted our on-call team and they will call you immediately.")
        if intent == "security" or intent == "legal":
            return f"{tag}Thanks for your message. I've passed this to a senior team member who will follow up with you personally."
        if plan.escalate.startswith("Identity mismatch"):
            return (f"{tag}For your security I can't act on this request from this conversation. "
                    f"A team member will contact the guest on the reservation directly.")
        return f"{tag}Thanks {first}, I've passed this to our team and they'll follow up shortly."

    if intent == "cancel":
        if plan.guidance_only:
            ch = f["ota"].capitalize()
            return (f"{tag}Hi {first}, your booking was made through {ch}, so cancellation and any refund are handled in the "
                    f"{ch} app under its own policy. Open the trip in {ch} and choose Cancel; I've noted your request on the reservation.")
        pol = f["pol"]
        if outcome == "AWAITING_GUEST_CONFIRMATION":
            return (f"{tag}Hi {first}, I can help. Under our policy, cancelling {pol['days_before']} days before check-in gives a "
                    f"{pol['pct']}% refund of the refundable amount: ${pol['net']:,.2f}"
                    + (f" (a ${pol['fee']:,.0f} non-refundable fee applies)" if pol["fee"] else "")
                    + ". Reply YES to confirm and I'll cancel the reservation.")
        if outcome == "NEEDS_APPROVAL":
            return (f"{tag}Hi {first}, I've received your cancellation request and sent it to our team for review. "
                    f"You'll hear back shortly - nothing has been charged or cancelled yet.")
        refund_txt = f" and ${pol['net']:,.2f} is being refunded to your original payment method (5-10 business days)" if pol["net"] > 0 else " (no refund applies at this notice period)"
        return f"{tag}Hi {first}, your reservation {res.id} is cancelled{refund_txt}."

    if intent == "lockout":
        if outcome == "NEEDS_APPROVAL":
            return f"{tag}Hi {first}, I'm sorry about the trouble. I've asked our dispatcher to help you right now - stay put and you'll hear from us in minutes."
        code = World.code_for(res)
        if f.get("kind") == "remote_unlock":
            return f"{tag}Hi {first}, I've unlocked the front door for you - it will relock in 30 seconds. Let me know if you're in."
        shown = "[code withheld in shadow mode]" if shadow else code
        return f"{tag}Hi {first}, here's your stay code: {shown}. It works until check-out on {res.check_out:%b %d}. Let me know if it still doesn't open."

    if intent == "early_checkin":
        h = f["hours"]
        if outcome == "NEEDS_APPROVAL":
            return f"{tag}Hi {first}, I've asked the team about arriving {h:g} hours early. I'll confirm as soon as it's approved - I can't promise it yet."
        return f"{tag}Hi {first}, good news - early access {h:g} hours before check-in is approved. Your code activates automatically at that time."

    if intent == "maintenance":
        if outcome == "NEEDS_APPROVAL":
            return f"{tag}Hi {first}, I'm sorry about that. I've logged the issue and our team is lining up a technician - we'll update you shortly."
        extra = " I've also added a small goodwill credit to your stay." if any(a.action.kind == "comp_credit" for a in decisions) else ""
        return f"{tag}Hi {first}, I'm sorry about that. I've dispatched {f['vendor']} for the {f['category']} issue.{extra} We'll update you as soon as they're on the way."
    return f"{tag}Thanks {first}, I've passed this to our team."
