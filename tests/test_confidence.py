from datetime import datetime
from engine.data import make_reservations
from engine.models import Request
from engine.pipeline import process
from engine.tenants import TENANTS
from engine.tools import World


def _ask(t, r, q):
    return process(World(), TENANTS[t], make_reservations()[r], Request(q, datetime(2026, 12, 5, 14), "", "", True))


def test_in_source_answer_is_high_and_cites_section():
    o = _ask("palm", "P-101", "Are pets allowed?")
    assert o.confidence["bin"] == "HIGH" and "$50" in o.reply and "§6.1" in o.reply


def test_partial_match_is_medium_and_not_answered():
    o = _ask("palm", "P-101", "How much is the pet deposit?")
    assert o.confidence["bin"] == "MEDIUM" and "$50" not in o.reply and o.outcome == "ESCALATED_TO_HUMAN"


def test_not_in_source_is_low_and_never_guessed():
    o = _ask("summit", "S-201", "Do you have an EV charger?")
    assert o.confidence["bin"] == "LOW" and o.outcome == "ESCALATED_TO_HUMAN"


def test_same_question_different_manager_different_source():
    assert _ask("summit", "S-201", "Is parking included?").confidence["bin"] == "HIGH"
    assert _ask("palm", "P-101", "Is parking included?").confidence["bin"] == "LOW"
