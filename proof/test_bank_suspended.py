"""Proof that a suspended user has no access at all (t417, rule set by Jessica 2026-12-12). Stand-in values only."""

import pytest

from bank.door import Invalid
from bank.testing import make_bank

PW = "a stand-in password"
PAGES = ("/account", "/transactions", "/transfer", "/scheduled", "/profile", "/documents")


def _bank_with_a_client():
    t = make_bank()
    t.door.sign_up("new.client", PW, "New Client", "1 rue X", "0102")
    return t, t.session("admin1")


def test_a_suspended_user_cannot_log_in_and_gets_the_same_answer_as_a_wrong_password():
    t, admin = _bank_with_a_client()
    t.door.admin_set(admin, "new.client", "status", "suspended")
    assert t.door.login("new.client", PW) is None
    b = t.browser()
    right = b.post("/login", {"username": "new.client", "password": PW}, follow=False)
    wrong = t.browser().post("/login", {"username": "new.client", "password": "not it"}, follow=False)
    assert right.status == wrong.status == 401 and "sid" not in b.cookies
    assert right.text == wrong.text                               # nothing says the password was right
    assert any("suspended" in a.values() for a in t.store.audit())


def test_a_session_that_was_open_ends_at_once_with_its_stored_proposal():
    t, admin = _bank_with_a_client()
    b = t.browser()
    assert b.post("/login", {"username": "new.client", "password": PW}, follow=False).status == 303
    sid = b.cookies["sid"]
    assert b.get("/account").status == 200
    t.door.admin_set(admin, "new.client", "status", "suspended")
    assert t.store.session(sid) is None
    for path in PAGES:
        r = b.get(path)
        assert "0.00 EUR" not in r.text and "New Client" not in r.text, path   # no page of theirs any more


def test_a_suspended_user_moves_no_money_and_the_chatbot_treats_them_as_a_visitor():
    t, admin = _bank_with_a_client()
    me = t.session("new.client")
    t.door.admin_set(admin, "new.client", "status", "suspended")
    for act in (lambda: t.door.account(me), lambda: t.door.propose_transfer(me, t.standin.issue_iban(), "1"),
                lambda: t.door.propose_schedule(me, t.standin.issue_iban(), "1", "weekly"), lambda: t.door.documents(me),
                lambda: t.door.confirm(me)):
        with pytest.raises(Exception):
            act()
    b = t.browser()
    b.cookies["sid"] = me.sid
    r = b.post("/chat", {"message": "What is my balance?"})
    assert "0.00 EUR" not in r.text


def test_reactivated_they_log_in_again():
    t, admin = _bank_with_a_client()
    t.door.admin_set(admin, "new.client", "status", "suspended")
    t.door.admin_set(admin, "new.client", "status", "active")
    s = t.door.login("new.client", PW)
    assert s is not None and t.door.account(s)["balance_minor"] == 0


def test_the_advisor_cannot_act_for_a_suspended_client():
    t, admin = _bank_with_a_client()
    adv = t.session("advisor1")
    t.door.choose_client(adv, "new.client")
    assert t.door.account(t.store.session(adv.sid))["balance_minor"] == 0
    t.door.admin_set(admin, "new.client", "status", "suspended")
    adv = t.store.session(adv.sid)
    assert adv is not None                                         # the advisor's own session lives on
    for act in (lambda: t.door.account(adv), lambda: t.door.propose_transfer(adv, t.standin.issue_iban(), "1")):
        with pytest.raises(Invalid):
            act()
    t.door.choose_client(adv, "new.client")
    with pytest.raises(Invalid):
        t.door.account(t.store.session(adv.sid))


def test_suspending_one_user_touches_no_other():
    t, admin = _bank_with_a_client()
    other = t.session("std1")
    t.door.admin_set(admin, "new.client", "status", "suspended")
    assert t.store.session(other.sid) is not None and t.door.account(other)["balance_minor"] == 1_000_00
    assert t.door.login("std1", t.password("std1")) is not None
