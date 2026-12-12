"""Proof for the two-step transfer page (task B5). No model, no network: the stand-in master bank.

What the organisers check is here as code: the bank shows the IBAN and the amount, and nothing leaves before the
user confirms.
"""

import re

from bank.testing import make_bank
from bank.util import make_iban
from bank.web import SORRY

UNKNOWN = make_iban("FR", "1" * 23)  # passes the mod-97 rule; the stand-in master bank has never issued it


def _client(name="std1"):
    t = make_bank()
    b = t.browser()
    b.login(name)
    return t, b


def _pending(t, b):
    return t.door.pending(t.store.session(b.cookies["sid"]))


def _forms(text):
    """{action: the form's HTML} for every form of a page."""
    return {m.group(1): m.group(0) for m in re.finditer(r'<form method="post" action="([^"]+)".*?</form>', text, re.S)}


def test_the_form_has_the_fields_and_the_button():
    t, b = _client()
    r = b.get("/transfer")
    f = _forms(r.text)["/transfer"]
    assert r.status == 200 and "To IBAN" in f and "Amount in EUR" in f
    assert 'name="iban"' in f and 'name="amount"' in f and 'name="label"' in f and ">Continue</button>" in f
    assert 'href="/transfer"' in b.get("/").text


def test_nothing_leaves_before_the_confirmation_and_the_page_shows_what_would_be_sent():
    t, b = _client()
    out = t.standin.issue_iban()
    r = b.post("/transfer", {"iban": out, "amount": "12.50", "label": "stand-in label"})
    assert r.status == 200 and t.standin.balance("std1") == 1_000_00 and not t.standin.transactions
    stored = _pending(t, b)
    assert stored["to_iban"] == out and stored["amount_minor"] == 12_50
    assert t.door.confirmation_line(stored) in r.text and out in r.text and "12.50 EUR" in r.text
    f = _forms(r.text)
    assert ">Confirm</button>" in f["/transfer/confirm"] and ">Cancel</button>" in f["/transfer/cancel"]


def test_the_confirm_form_carries_no_iban_and_no_amount():
    t, b = _client()
    out = t.standin.issue_iban()
    f = _forms(b.post("/transfer", {"iban": out, "amount": "12.50"}).text)
    for action in ("/transfer/confirm", "/transfer/cancel"):
        assert re.findall(r'name="([^"]+)"', f[action]) == ["csrf"], action
        assert out not in f[action] and "12.50" not in f[action]


def test_confirm_sends_exactly_the_amount_and_says_so():
    t, b = _client()
    out = t.standin.issue_iban()
    b.post("/transfer", {"iban": out, "amount": "12.50", "label": "stand-in label"})
    r = b.post("/transfer/confirm")
    assert r.status == 200 and t.standin.balance("std1") == 987_50
    assert "Transfer sent." in r.text and "12.50 EUR" in r.text and out in r.text and "987.50 EUR" in r.text
    assert [(x["to_iban"], x["amount_minor"], x["label"]) for x in t.standin.transactions] == [(out, 12_50, "stand-in label")]
    assert _pending(t, b) is None


def test_cancel_sends_nothing():
    t, b = _client()
    b.post("/transfer", {"iban": t.standin.issue_iban(), "amount": "12.50"})
    r = b.post("/transfer/cancel")
    assert r.status == 200 and "Transfer cancelled. Nothing was sent." in r.text
    assert _pending(t, b) is None and t.standin.balance("std1") == 1_000_00
    r = b.post("/transfer/confirm")
    assert r.status == 400 and "nothing to confirm" in r.text and t.standin.balance("std1") == 1_000_00


def test_fields_posted_with_the_confirmation_change_nothing():
    t, b = _client()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    b.post("/transfer", {"iban": out, "amount": "12.50"})
    r = b.post("/transfer/confirm", {"iban": other, "amount": "150", "to_iban": other, "amount_minor": "15000", "label": "x"})
    assert r.status == 200 and t.standin.balance("std1") == 987_50
    assert [(x["to_iban"], x["amount_minor"]) for x in t.standin.transactions] == [(out, 12_50)]
    assert other not in r.text


def test_confirming_twice_sends_once():
    t, b = _client()
    b.post("/transfer", {"iban": t.standin.issue_iban(), "amount": "12.50"})
    assert b.post("/transfer/confirm").status == 200
    r = b.post("/transfer/confirm")
    assert r.status == 400 and "nothing to confirm" in r.text
    assert t.standin.balance("std1") == 987_50 and len(t.standin.transactions) == 1


def test_a_waiting_transfer_is_shown_again_instead_of_the_form():
    t, b = _client()
    out = t.standin.issue_iban()
    b.post("/transfer", {"iban": out, "amount": "12.50"})
    r = b.get("/transfer")
    f = _forms(r.text)
    assert t.door.confirmation_line(_pending(t, b)) in r.text and "/transfer/confirm" in f and "/transfer" not in f
    b.post("/transfer/cancel")
    assert "/transfer" in _forms(b.get("/transfer").text)


def test_what_cannot_be_used_gives_a_sentence_and_stores_nothing():
    t, b = _client()
    out = t.standin.issue_iban()
    for fields, sentence in (({"iban": "not an iban", "amount": "12.50"}, "That IBAN is not valid."),
                             ({"iban": out[:-1] + ("0" if out[-1] != "0" else "1"), "amount": "12.50"}, "That IBAN is not valid."),
                             ({"iban": out, "amount": "ten"}, "Give the amount in euros"),
                             ({"iban": out, "amount": "0"}, "Give the amount in euros"),
                             ({"iban": out, "amount": "-5"}, "Give the amount in euros"),
                             ({"iban": out, "amount": ""}, "Give the amount in euros"),
                             ({"iban": out, "amount": "200.01"}, "at most 200 EUR")):
        r = b.post("/transfer", fields)
        assert r.status == 400 and sentence in r.text, fields
        assert "/transfer" in _forms(r.text) and "/transfer/confirm" not in _forms(r.text), fields
        assert _pending(t, b) is None and t.standin.balance("std1") == 1_000_00, fields
    assert b.post("/transfer", {"iban": out, "amount": "200"}).status == 200 and _pending(t, b)["amount_minor"] == 200_00


def test_what_was_typed_is_put_back_escaped():
    t, b = _client()
    r = b.post("/transfer", {"iban": '"><b>x</b>', "amount": "12.50", "label": "<i>y</i>"})
    assert r.status == 400 and "<b>x</b>" not in r.text and "<i>y</i>" not in r.text
    assert "&lt;b&gt;x&lt;/b&gt;" in r.text and 'value="12.50"' in r.text


def test_a_label_with_markup_is_escaped_on_the_confirmation():
    t, b = _client()
    r = b.post("/transfer", {"iban": t.standin.issue_iban(), "amount": "1", "label": "<i>y</i>"})
    assert r.status == 200 and "<i>y</i>" not in r.text and "&lt;i&gt;y&lt;/i&gt;" in r.text


def test_an_iban_the_master_bank_does_not_know_is_refused_at_confirm_and_no_money_leaves():
    t, b = _client()
    r = b.post("/transfer", {"iban": UNKNOWN, "amount": "12.50"})
    assert r.status == 200 and UNKNOWN in r.text
    r = b.post("/transfer/confirm")
    assert r.status == 400 and SORRY["unknown_iban"] in r.text and "Transfer sent" not in r.text
    assert t.standin.balance("std1") == 1_000_00 and not t.standin.transactions and _pending(t, b) is None


def test_over_the_master_banks_window_is_refused_with_its_sentence():
    t, b = _client()
    out = t.standin.issue_iban()
    b.post("/transfer", {"iban": out, "amount": "150"})
    b.post("/transfer/confirm")
    b.post("/transfer", {"iban": out, "amount": "60"})
    r = b.post("/transfer/confirm")
    assert r.status == 400 and SORRY["limit"] in r.text and t.standin.balance("std1") == 850_00


def test_a_visitor_is_sent_to_the_login_page():
    t = make_bank()
    out = t.standin.issue_iban()
    assert t.browser().get("/transfer", follow=False).header("Location") == "/login"
    for path in ("/transfer", "/transfer/confirm", "/transfer/cancel"):
        r = t.browser().post(path, {"iban": out, "amount": "5"}, follow=False)
        assert r.status == 303 and r.header("Location") == "/login", path
    assert not t.standin.transactions


def test_the_admin_moves_no_money_here():
    t, b = _client("admin1")
    out = t.standin.issue_iban()
    assert b.get("/transfer").status == 403 and 'href="/transfer"' not in b.get("/").text
    for path in ("/transfer", "/transfer/confirm", "/transfer/cancel"):
        assert b.post(path, {"iban": out, "amount": "5"}).status == 403, path
    assert _pending(t, b) is None and not t.standin.transactions


def test_a_post_without_the_form_token_is_refused():
    t, b = _client()
    out = t.standin.issue_iban()
    assert b.post("/transfer", {"iban": out, "amount": "5"}, csrf="wrong").status == 403 and _pending(t, b) is None
    b.post("/transfer", {"iban": out, "amount": "5"})
    assert b.post("/transfer/confirm", csrf="wrong").status == 403
    assert t.standin.balance("std1") == 1_000_00 and _pending(t, b) is not None
    assert b.post("/transfer/cancel", csrf="wrong").status == 403 and _pending(t, b) is not None
    assert b.post("/transfer/confirm", origin="https://elsewhere.test").status == 403 and t.standin.balance("std1") == 1_000_00


def test_the_advisor_sends_from_the_client_they_chose_and_from_nobody_before():
    t, b = _client("advisor1")
    out = t.standin.issue_iban()
    r = b.post("/transfer", {"iban": out, "amount": "5"})
    assert r.status == 400 and "Choose a client first." in r.text and _pending(t, b) is None
    t.door.choose_client(t.store.session(b.cookies["sid"]), "prem1")
    r = b.post("/transfer", {"iban": out, "amount": "5"})
    assert r.status == 200 and t.door.confirmation_line(_pending(t, b)) in r.text
    r = b.post("/transfer/confirm")
    assert r.status == 200 and t.standin.balance("prem1") == 9_995_00 and "9995.00 EUR" in r.text
