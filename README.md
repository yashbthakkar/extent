# Policy-gated workflow agent (Extenteam FDE exercise)

One engine, two property managers (16 units vs 500 units), three workflows:
1. **Cancellations & refunds** (money)  2. **Door access** (codes, unlocks, early check-in)  3. **Maintenance dispatch** (spend & approvals)

**Principle: the LLM proposes, code disposes.** Refund math, door rules, approval tiers and caps are deterministic code.
An LLM (optional) may only suggest an intent and rephrase a reply; an output guard rejects any new number, amount or code.

## Data layers (new)
**Bronze** `data/docs/*.pdf|md` synthetic policy docs with section tags (§2.3) -> **Silver** LLM-extracted fields, each with a verbatim quote
(`engine/extract.py`; `engine/packs.py::validate` rejects any quote not in the document or numbers not in the quote) -> **Gold** `gold/*.json`
human-approved, versioned policy packs. The engine reads ONLY gold; every guardrail check shows the document + section it came from.
Reservations come from `data/reservations.csv` (mock PMS export, row-level lineage). `data/past_tickets.csv` holds 50 tickets with gold labels for shadow replay.
Regenerate everything: `python scripts/make_data.py`.

## Live LLM (optional)
Add `GEMINI_API_KEY` in Streamlit Cloud > Settings > Secrets. The app asks the API which models your key can use (model names change), so nothing is hardcoded.
Without a key everything works; only extraction from *new* documents needs it (samples have a cached extraction).

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
python -m pytest -q          # 16 tests (safety, grounding, replay)
python -m evals.runner       # 48-case suite; exits non-zero on any unsafe action
```
## Run on GitHub (no install)
Code -> Codespaces -> Create codespace on main. It installs, runs tests + evals, then opens the UI on port 8501.
CI (Actions tab) runs the safety gate on every push.

## Deploy free
share.streamlit.io -> New app -> pick this repo -> main file `app.py`. (Optional keys go in Settings > Secrets.)

## Layout
`engine/` tenants (policy config) · nlu (rules) · workflows (planners) · guardrails · tools (mock side effects, idempotency, approval queue) · pipeline · llm (optional)
`evals/` cases + runner · `tests/` unit tests · `.github/workflows/ci.yml` safety gate

## Honest limits
Synthetic data and mock tools. Intent uses rules (LLM optional) - production would use a tuned model + replay of real tickets in shadow mode.
Tool/vendor names per manager are illustrative assumptions. Stripe test-mode path is implemented but only runs with your own sk_test key.
