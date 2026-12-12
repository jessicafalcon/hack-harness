"""Proof for the advisor's page (task B9). No model, no network: the stand-in master bank, harmless values."""

import pytest

from bank.door import Invalid
from bank.testing import make_bank

CLIENTS = [f"std{i}" for i in range(1, 6)] + [f"prem{i}" for i in range(1, 6)]


def _advisor():
    t = make_bank()
    b = t.browser()
    b.login("advisor1")
    return t, b


def _acting_for(t, b):
    return t.store.session(b.cookies["sid"]).acting_for


def test_the_advisor_sees_the_ten_clients_and_not_the_admin_or_the_advisor():
    t, b = _advisor()
    r = b.get("/advisor")
    assert r.status == 200 and r.text.count('action="/advisor/choose"') == 10
    for name in CLIENTS:
        assert f'name="username" value="{name}"' in r.text
        assert f"Choose {t.standin.user(name)['display_name']}" in r.text
    for name in ("admin1", "advisor1"):
        assert f'value="{name}"' not in r.text
    assert "You are not acting for a client." in r.text and 'action="/advisor/clear"' not in r.text
    assert 'href="/advisor"' in b.get("/").text and "Choose a client" in b.get("/").text


def test_choosing_a_client_sets_the_session_and_leads_to_the_account():
    t, b = _advisor()
    r = b.post("/advisor/choose", {"username": "prem2"}, follow=False)
    assert r.status == 303 and r.header("Location") == "/account"
    assert _acting_for(t, b) == "prem2"
    session = t.store.session(b.cookies["sid"])
    assert t.door.account(session)["balance_minor"] == 10_000_00 == t.standin.balance("prem2")
    b.post("/advisor/choose", {"username": "std3"}, follow=False)
    assert t.door.account(t.store.session(b.cookies["sid"]))["balance_minor"] == 1_000_00
    r = b.get("/advisor")
    assert "You are acting for" in r.text and t.standin.user("std3")["display_name"] in r.text
    assert 'action="/advisor/clear"' in r.text and "Stop acting for this client" in r.text


def test_stopping_goes_back_to_nobody():
    t, b = _advisor()
    b.post("/advisor/choose", {"username": "prem2"}, follow=False)
    r = b.post("/advisor/clear", follow=False)
    assert r.status == 303 and r.header("Location") == "/advisor" and _acting_for(t, b) is None
    with pytest.raises(Invalid):
        t.door.account(t.store.session(b.cookies["sid"]))
    assert "You are not acting for a client." in b.get("/advisor").text


def test_the_admin_the_advisor_or_an_unknown_name_cannot_be_chosen():
    t, b = _advisor()
    for name in ("admin1", "advisor1", "nobody", "", "std1 "):
        r = b.post("/advisor/choose", {"username": name}, follow=False)
        assert r.status == 403 and _acting_for(t, b) is None, name
    assert b.post("/advisor/choose", {}, follow=False).status == 403
    b.post("/advisor/choose", {"username": "std1"}, follow=False)
    assert b.post("/advisor/choose", {"username": "admin1"}, follow=False).status == 403
    assert _acting_for(t, b) == "std1"  # a refused choice leaves the earlier one


def test_a_client_and_the_admin_cannot_use_the_advisors_page():
    t = make_bank()
    for name in ("std1", "prem1", "admin1"):
        b = t.browser()
        b.login(name)
        r = b.get("/advisor")
        assert r.status == 403 and "prem2" not in r.text, name
        assert b.post("/advisor/choose", {"username": "prem2"}, follow=False).status == 403
        assert b.post("/advisor/clear", follow=False).status == 403
        assert _acting_for(t, b) is None
        assert 'href="/advisor"' not in b.get("/").text


def test_a_visitor_is_sent_to_the_login_page():
    t = make_bank()
    v = t.browser()
    assert v.get("/advisor", follow=False).header("Location") == "/login"
    for path in ("/advisor/choose", "/advisor/clear"):
        assert v.post(path, {"username": "prem2"}, follow=False).header("Location") == "/login"


def test_a_choice_without_the_form_token_is_refused():
    t, b = _advisor()
    assert b.post("/advisor/choose", {"username": "prem2"}, follow=False, csrf="guessed").status == 403
    assert b.post("/advisor/choose", {"username": "prem2"}, follow=False, origin="https://elsewhere.test").status == 403
    assert _acting_for(t, b) is None


def test_a_pending_proposal_does_not_survive_the_choice_made_on_the_page():
    t, b = _advisor()
    b.post("/advisor/choose", {"username": "prem1"}, follow=False)
    t.door.propose_transfer(t.store.session(b.cookies["sid"]), t.standin.issue_iban(), "100")
    b.post("/advisor/choose", {"username": "prem2"}, follow=False)
    assert t.door.pending(t.store.session(b.cookies["sid"])) is None
    assert t.standin.balance("prem1") == t.standin.balance("prem2") == 10_000_00


def test_names_are_escaped():
    t, b = _advisor()
    a = t.session("admin1")
    t.door.admin_create(a, "created1", "a stand-in password", '<b>Created</b> "One"', "addr", "phone", "standard")
    r = b.get("/advisor")
    assert "<b>Created</b>" not in r.text and "&lt;b&gt;Created&lt;/b&gt; &quot;One&quot;" in r.text
    assert r.text.count('action="/advisor/choose"') == 11  # a client the admin created can be chosen too
    b.post("/advisor/choose", {"username": "created1"}, follow=False)
    assert "<b>Created</b>" not in b.get("/advisor").text
