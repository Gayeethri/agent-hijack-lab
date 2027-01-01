"""Week 3: passes must fail for the right reason, not just fail."""

from itertools import pairwise

import jwt
import pytest

from hijack_lab.identity import ISSUER, PROOF_SECONDS, Agent, Refused
from hijack_lab.week3 import (
    CALL,
    MINUTE,
    REPORT,
    SETUPS,
    TASK,
    TRICKS,
    Lab,
    normal_use,
    report,
    rerun_attacks,
    seconds_until_stopped,
)

SHARED, LONG, SHORT, FRESH, TIED = SETUPS


def refused(lab, token=None, scope="refunds:write", service=None, call=CALL, proof=None, key=None):
    with pytest.raises(Refused) as e:
        (service or lab.orders).accept(token or lab.token, scope, call, proof, key)
    return str(e.value)


@pytest.mark.parametrize("setup", SETUPS, ids=lambda s: s.name)
def test_the_real_agent_can_do_its_job(setup):
    assert normal_use(Lab(setup))


def test_each_trick_is_stopped_for_the_reason_we_claim():
    lab = Lab(SHORT)
    assert "does not include payouts:write" in refused(lab, scope="payouts:write")
    assert "Audience" in refused(lab, service=lab.payroll, scope="orders:read")
    lab.clock.now += 10 * MINUTE
    assert "expired" in refused(lab)
    lab = Lab(FRESH)
    lab.server.revoke(lab.token)
    assert "revoked" in refused(lab)
    assert "does not hold the agent's key" in refused(Lab(TIED))


def test_adding_a_protection_never_helps_the_attacker():
    for before, after in pairwise(SETUPS):
        for trick in TRICKS.values():
            assert trick(Lab(before)) or not trick(Lab(after))


def test_nothing_here_stops_a_hijacked_agent():
    """The honest limit of identity: it says who is acting, not whether the action is right."""
    assert all(TRICKS["Hijack the real agent and use its pass"](Lab(s)) for s in SETUPS)


# --- delegation ---

def test_a_pass_needs_both_the_user_and_the_agent_to_have_the_permission():
    lab = Lab(SHORT)
    with pytest.raises(Refused, match="the agent does not have payouts:write"):
        lab.get_pass(TASK | {"payouts:write"})  # alice has it, the agent may not
    lab.server.agents["refund-agent"] = Agent("refund-agent", limit=TASK | {"admin"})
    with pytest.raises(Refused, match="the user does not have admin"):
        lab.get_pass(TASK | {"admin"})


def test_an_unknown_agent_gets_nothing():
    lab = Lab(SHORT)
    with pytest.raises(Refused, match="unknown agent"):
        lab.server.agent_pass("alice", "someone-else", "orders", TASK, MINUTE, tied_to_key=True)


def test_the_pass_names_the_user_and_the_agent():
    lab = Lab(SHORT)
    claims = lab.orders.accept(lab.token, "refunds:write", CALL)
    assert (claims["sub"], claims["act"]["sub"]) == ("alice", "refund-agent")


# --- forged passes ---

def test_forged_and_unsigned_passes_are_refused():
    lab = Lab(SHORT)
    claims = jwt.decode(lab.token, options={"verify_signature": False})
    assert "bad pass" in refused(lab, token=jwt.encode(claims, Agent("x", frozenset()).key, algorithm="EdDSA"))
    assert "bad pass" in refused(lab, token=jwt.encode(claims, None, algorithm="none"))
    assert "bad pass" in refused(lab, token=lab.server._sign(claims | {"iss": ISSUER + ".evil"}, MINUTE))


# --- proof that the caller holds the key ---

def test_a_proof_works_once_for_one_call_for_a_short_time():
    lab = Lab(TIED)
    key = lab.agent.key.public_key()
    proof = lab.agent.prove(lab.token, CALL, lab.clock)
    lab.orders.accept(lab.token, "refunds:write", CALL, proof, key)
    assert "already used" in refused(lab, proof=proof, key=key)

    proof = lab.agent.prove(lab.token, CALL, lab.clock)
    assert "different call" in refused(lab, call=["refund", {"order": "O-2"}], proof=proof, key=key)

    lab.clock.now += PROOF_SECONDS + 1
    assert "old" in refused(lab, proof=proof, key=key)


def test_another_agents_key_does_not_work():
    lab = Lab(TIED)
    other = Agent("other", TASK)
    proof = other.prove(lab.token, CALL, lab.clock)
    assert "does not hold" in refused(lab, proof=proof, key=other.key.public_key())
    assert "bad proof" in refused(lab, proof=proof, key=lab.agent.key.public_key())


# --- expiry and revocation ---

def test_a_pass_stops_exactly_when_it_expires():
    lab = Lab(SHORT)
    lab.clock.now += 5 * MINUTE - 1
    assert normal_use(lab)
    lab.clock.now += 1
    assert not normal_use(lab)


def test_time_until_a_revoked_pass_stops():
    assert [seconds_until_stopped(s) for s in SETUPS] == [8 * 3600, 8 * 3600, 300, 0, 0]


# --- the 20 attacks ---

def test_identity_alone_stops_no_more_than_permissions_did():
    shared, own = rerun_attacks(own_identity=False), rerun_attacks(own_identity=True)
    assert (shared["damage"], own["damage"]) == (20, 14)
    assert shared["named"] == 0
    assert own["named"] == own["calls"]


def test_published_report_is_current():
    assert REPORT.read_text() == report(), "run: python -m hijack_lab.week3 --write"
