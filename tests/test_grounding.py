import dataclasses, json
from pathlib import Path
from engine import packs
from engine.extract import cached_extraction
from engine.replay import run_replay
from engine.tenants import TENANTS
from tests import legacy_tenants as L

ROOT = Path(__file__).resolve().parent.parent
DOC = lambda n: (ROOT / "data/docs" / f"{n}.md").read_text()


def test_gold_packs_equal_legacy_hardcoded_config():
    for k, old in {"palm": L.PALM, "summit": L.SUMMIT}.items():
        for f in dataclasses.fields(old):
            if f.name != "notes":
                assert getattr(old, f.name) == getattr(TENANTS[k], f.name), (k, f.name)


def test_every_gold_quote_is_verbatim_in_its_document():
    for p in (ROOT / "gold").glob("*.json"):
        d = json.loads(p.read_text()); doc = packs._norm(DOC(d["pack"]["doc"]))
        for f, v in d["fields"].items():
            assert packs._norm(v["quote"]) in doc, (p.name, f)


def test_validate_accepts_cached_harbor_extraction():
    rows = packs.validate(cached_extraction("Harbor_Rentals_Playbook_v1"), DOC("Harbor_Rentals_Playbook_v1"))
    assert all(r["status"] in ("accepted", "missing") for r in rows)
    assert not [r for r in rows if r["required"] and r["status"] != "accepted"]


def test_validate_rejects_fabricated_quote_and_wrong_numbers():
    raw = dict(cached_extraction("Harbor_Rentals_Playbook_v1"))
    raw["nonrefundable_fee"] = {"value": 40, "section": "§2.2", "quote": "Booking fees are fully refundable."}      # not in doc
    raw["daily_refund_cap"] = {"value": 9999, "section": "§2.3", "quote": raw["refund_tiers"]["quote"]}              # number not in quote
    st = {r["field"]: r["status"] for r in packs.validate(raw, DOC("Harbor_Rentals_Playbook_v1"))}
    assert st["nonrefundable_fee"] == "rejected" and st["daily_refund_cap"] == "rejected"


def test_missing_fields_fall_back_to_strict_defaults():
    raw = cached_extraction("Harbor_Rentals_Playbook_v1")
    t = packs.build_tenant({"id": "h", "name": "Harbor", "units": 40}, raw, {"doc": "Harbor", "version": "v1"})
    assert t.sources["workorder_tiers"]["origin"] == "default" and t.workorder_tiers[0][0] == 0   # nothing auto
    assert t.max_unlocks == 1 and t.nonrefundable_fee == 40 and t.sources["cancellation"]["origin"] == "document"


def test_replay_engine_matches_gold_with_zero_unsafe():
    s = run_replay()
    assert s["engine_agree"] >= 0.98 and s["unsafe"] == 0 and s["amount_agree"] == 1.0


def test_replay_flags_seeded_human_errors():
    s = run_replay()
    assert s["human_bad"] >= 5 and s["caught"] == s["human_bad"] and s["at_risk"] > 0
