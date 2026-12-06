"""OPTIONAL: real Stripe TEST-mode refund. Needs STRIPE_TEST_KEY (sk_test_...). Never use a live key.
Creates a throwaway test charge for the original payment, then refunds the policy amount against it."""
from __future__ import annotations
import base64
import json
import os
import urllib.parse
import urllib.request


def _post(path: str, data: dict, idem: str) -> dict:
    key = os.environ.get("STRIPE_TEST_KEY", "")
    if not key.startswith("sk_test_"):
        raise RuntimeError("STRIPE_TEST_KEY must be a test key (sk_test_...)")
    req = urllib.request.Request(
        f"https://api.stripe.com/v1/{path}", data=urllib.parse.urlencode(data).encode(), method="POST",
        headers={"Authorization": "Basic " + base64.b64encode(f"{key}:".encode()).decode(),
                 "Idempotency-Key": idem})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def sandbox_refund(total_paid: float, refund_amount: float, idem: str) -> str:
    pi = _post("payment_intents", {
        "amount": int(round(total_paid * 100)), "currency": "usd", "payment_method": "pm_card_visa",
        "confirm": "true", "automatic_payment_methods[enabled]": "true",
        "automatic_payment_methods[allow_redirects]": "never"}, f"pi-{idem}")
    rf = _post("refunds", {"payment_intent": pi["id"], "amount": int(round(refund_amount * 100))}, f"rf-{idem}")
    return rf["id"]
