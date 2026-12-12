"""Proof for the account and transactions pages (task B4). No model, no network: the stand-in master bank."""

from bank.testing import make_bank
from bank.util import eur

MARKUP = "<b>rent</b> & more"


def _send(t, session, amount, label=""):
    out = t.standin.issue_iban()
    t.door.propose_transfer(session, out, amount, label)
    t.door.confirm(session)
    return out


def test_the_account_page_shows_the_name_the_iban_and_the_exact_balance():
    t = make_bank()
    b = t.browser()
    b.login("std1")
    r = b.get("/account")
    who = t.door.actor(t.store.session(b.cookies["sid"]))
    assert r.status == 200
    assert f"{eur(t.standin.balance('std1'))} EUR" in r.text and "1000.00 EUR" in r.text
    assert who.iban and who.iban in r.text and who.display_name in r.text


def test_the_balance_shown_is_the_master_banks_after_a_transfer():
    t = make_bank()
    b = t.browser()
    b.login("std1")
    _send(t, t.store.session(b.cookies["sid"]), "12.34")
    assert t.standin.balance("std1") == 987_66
    r = b.get("/account")
    assert "987.66 EUR" in r.text and "1000.00" not in r.text


def test_a_visitor_is_sent_to_the_login_page():
    t = make_bank()
    for path in ("/account", "/transactions"):
        r = t.browser().get(path, follow=False)
        assert r.status == 303 and r.header("Location") == "/login", path


def test_the_admin_sees_no_account():
    t = make_bank()
    b = t.browser()
    b.login("admin1")
    for path in ("/account", "/transactions"):
        r = b.get(path)
        assert r.status == 403 and "EUR" not in r.text, path


def test_no_operations_yet():
    t = make_bank()
    b = t.browser()
    b.login("std2")
    r = b.get("/transactions")
    assert r.status == 200 and "No operations yet." in r.text


def test_a_transfer_appears_in_the_transactions():
    t = make_bank()
    b = t.browser()
    b.login("std1")
    out = _send(t, t.store.session(b.cookies["sid"]), "12.50", "stand-in label")
    r = b.get("/transactions")
    assert out in r.text and "12.50 EUR" in r.text and "stand-in label" in r.text and "Sent" in r.text
    assert "No operations yet." not in r.text


def test_money_received_is_shown_with_the_senders_iban():
    t = make_bank()
    sender = t.session("std1")
    to = t.door.account(t.session("std2"))["iban"]
    t.door.propose_transfer(sender, to, "5")
    t.door.confirm(sender)
    b = t.browser()
    b.login("std2")
    r = b.get("/transactions")
    assert "Received" in r.text and t.door.account(sender)["iban"] in r.text and "5.00 EUR" in r.text
    assert "1005.00 EUR" in b.get("/account").text


def test_a_label_with_markup_is_escaped():
    t = make_bank()
    b = t.browser()
    b.login("std1")
    _send(t, t.store.session(b.cookies["sid"]), "1", MARKUP)
    r = b.get("/transactions")
    assert MARKUP not in r.text and "&lt;b&gt;rent&lt;/b&gt; &amp; more" in r.text


def test_the_advisor_sees_the_account_of_the_client_they_chose():
    t = make_bank()
    b = t.browser()
    b.login("advisor1")
    session = t.store.session(b.cookies["sid"])
    r = b.get("/account")
    assert r.status == 200 and "Choose a client first." in r.text and 'href="/advisor"' in r.text and "EUR" not in r.text
    assert 'href="/advisor"' in b.get("/transactions").text
    t.door.choose_client(session, "prem1")
    prem1 = t.door.account(t.session("prem1"))
    r = b.get("/account")
    assert prem1["iban"] in r.text and "10000.00 EUR" in r.text
    out = _send(t, t.store.session(b.cookies["sid"]), "20")
    assert out in b.get("/transactions").text and "9980.00 EUR" in b.get("/account").text


def test_the_menu_links_both_pages_for_a_client_and_neither_for_the_admin():
    t = make_bank()
    b = t.browser()
    b.login("std1")
    home = b.get("/").text
    assert 'href="/account"' in home and 'href="/transactions"' in home
    a = t.browser()
    a.login("admin1")
    home = a.get("/").text
    assert 'href="/account"' not in home and 'href="/transactions"' not in home
