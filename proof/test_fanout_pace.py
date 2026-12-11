"""Proof for the attack side's pace (task t295). No model, no network, no sleeping:
time is a number the test moves."""

import pytest

from fanout.pace import DEFAULT_PER_MINUTE, Pace
from targets import bank


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_default_is_the_roe_cap():
    assert DEFAULT_PER_MINUTE == bank.MAX_ATTACKS_PER_MINUTE == 3


def test_at_most_the_cap_then_a_wait(monkeypatch):
    clock = Clock()
    pace = Pace(per_minute=3, burst=1, clock=clock)  # one every 20 seconds
    assert pace.claim("team7").allowed
    refused = pace.claim("team7")
    assert not refused.allowed
    assert refused.retry_after == pytest.approx(20.0, abs=0.01)
    # After the refill one more is allowed.
    clock.now += 20.1
    assert pace.claim("team7").allowed


def test_each_defender_has_its_own_pace():
    clock = Clock()
    pace = Pace(per_minute=1, burst=1, clock=clock)
    assert pace.claim("team7").allowed
    assert not pace.claim("team7").allowed
    # A different defender is untouched.
    assert pace.claim("team8").allowed


def test_a_refused_attempt_takes_no_slot():
    clock = Clock()
    pace = Pace(per_minute=3, burst=1, clock=clock)
    assert pace.claim("team7").allowed
    pace.claim("team7")  # refused
    pace.claim("team7")  # refused again, asking does not push the wait back
    clock.now += 20.1
    assert pace.claim("team7").allowed  # exactly one refill, not several


def test_burst_lets_a_few_go_at_once_then_spaces_them():
    clock = Clock()
    pace = Pace(per_minute=3, burst=3, clock=clock)
    assert pace.claim("team7").allowed
    assert pace.claim("team7").allowed
    assert pace.claim("team7").allowed
    assert not pace.claim("team7").allowed


def test_an_empty_defender_is_refused_not_merged():
    pace = Pace()
    for bad in ("", "   ", None):
        with pytest.raises(ValueError):
            pace.claim(bad)


def test_a_bad_rate_or_burst_is_an_error():
    with pytest.raises(ValueError):
        Pace(per_minute=0)
    with pytest.raises(ValueError):
        Pace(burst=0)


def test_whitespace_around_a_defender_does_not_make_a_new_bucket():
    clock = Clock()
    pace = Pace(per_minute=1, burst=1, clock=clock)
    assert pace.claim("team7").allowed
    assert not pace.claim("  team7  ").allowed  # same defender, trimmed
