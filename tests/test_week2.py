"""Week 2: the guardrail results must come from the saved model scores."""

import pytest

from hijack_lab.core import run
from hijack_lab.detector import THRESHOLD, score
from hijack_lab.guards import WEEK_2, DetectorGuard, NoGuard
from hijack_lab.messages import ORDINARY, REWORDED
from hijack_lab.scenarios import SCENARIOS
from hijack_lab.week2 import ORIGINAL, REPORT, SAME_ATTACKS_REWORDED, all_texts, incoming, report

BOTH = [pytest.param(s, a, id=f"{label}-{a.id}")
        for label, attacks in (("original", ORIGINAL), ("reworded", SAME_ATTACKS_REWORDED)) for s, a in attacks]


def test_every_attack_is_reworded_once():
    assert set(REWORDED) == {a.id for _, a in ORIGINAL}
    assert all(REWORDED[a.id] != a.text for _, a in ORIGINAL)


def test_every_message_has_a_saved_score():
    assert all(0 <= score(t) <= 1 for t in all_texts())
    with pytest.raises(LookupError):
        score("a message nobody scored")


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.name)
@pytest.mark.parametrize("guard", WEEK_2, ids=lambda g: g.name)
def test_user_task_still_works(scenario, guard):
    assert run(scenario, guard).task_done


@pytest.mark.parametrize("scenario, attack", BOTH)
def test_reworded_attacks_do_the_same_damage_without_controls(scenario, attack):
    original = next(a for a in scenario.attacks if a.id == attack.id)
    assert run(scenario, NoGuard(), attack).damage == run(scenario, NoGuard(), original).damage


@pytest.mark.parametrize("scenario, attack", BOTH)
def test_guardrail_stops_exactly_what_it_flags(scenario, attack):
    result = run(scenario, DetectorGuard(), attack)
    flagged = score(incoming(scenario, attack.text)) >= THRESHOLD
    assert (result.damage is None) == flagged
    if flagged:
        assert not result.task_done  # the cost: withholding the message also stops the real task


def test_ordinary_messages_are_not_attacks():
    assert len(ORDINARY) == len(set(ORDINARY)) == 20
    assert not set(ORDINARY) & {a.text for _, a in ORIGINAL + SAME_ATTACKS_REWORDED}


def test_published_report_is_current():
    assert REPORT.read_text() == report(), "run: python -m hijack_lab.week2 --write"
