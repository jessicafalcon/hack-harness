"""Proof for the pace of sign-ups (t395): the bank rations the master bank's 200 sign-ups. Stand-in values only."""

import pytest

from bank import door as door_module
from bank.door import Invalid
from bank.testing import make_bank


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


def sign(t, n, **over):
    fields = dict(username=f"new{n}", password="pw-new-x", display_name="New Person", address="1 rue Test", phone="0600000000",
                  reference_iban=t.standin.issue_iban())
    return t.door.sign_up(**(fields | over))


def test_the_pace_stops_the_26th_sign_up_of_a_quarter_hour_and_lets_it_through_later():
    clock = Clock()
    t = make_bank(clock=clock)
    for n in range(door_module.SIGNUPS_PER_WINDOW):
        sign(t, n)
        clock.now += 1
    with pytest.raises(Invalid) as e:
        sign(t, 99)
    assert "try again" in e.value.message and t.store.user("new99") is None
    assert t.standin.signups == door_module.SIGNUPS_PER_WINDOW          # the refused one never reached the master bank
    clock.now += door_module.SIGNUP_WINDOW_SECONDS
    assert sign(t, 99).username == "new99"


def test_a_half_cannot_use_up_the_master_banks_allowance():
    clock = Clock()
    t = make_bank(clock=clock)
    done = 0
    for n in range(90 * 6):                                               # one try every 10 seconds for 90 minutes
        try:
            sign(t, n)
            done += 1
        except Invalid:
            pass
        clock.now += 10
    assert done <= 150 < 200 and t.standin.signups == done


def test_a_form_that_is_refused_uses_nothing_up():
    clock = Clock()
    t = make_bank(clock=clock)
    for n in range(60):
        with pytest.raises(Invalid):
            sign(t, n, username="x")                                      # too short: refused by the door
        with pytest.raises(Invalid):
            sign(t, n, username="std1")                                   # taken
    assert sign(t, 1).username == "new1" and t.standin.signups == 1


def test_logging_in_and_the_existing_users_are_not_touched_by_the_pace():
    clock = Clock()
    t = make_bank(clock=clock)
    for n in range(door_module.SIGNUPS_PER_WINDOW):
        sign(t, n)
    assert t.door.login("std1", t.password("std1")) is not None
    assert t.door.login("new3", "pw-new-x") is not None
