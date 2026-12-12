"""t461: the items of an uploaded invoice must make up the total it asks for. When they do not, the chatbot says
both figures and pays nothing until the user takes the sum of the items or types a total; then the door shows its
own confirmation line as for any payment. Stand-in master bank, no model, harmless stand-in invoices."""

import pytest

from bank import util
from bank.chat import engine
from bank.chat.flows import invoice
from bank.door import Invalid
from bank.testing import make_bank

GOOD = "INVOICE 1\nOil change 60.00 EUR\nBrake pads 2 x 20.00 EUR = 40.00 EUR\nTotal due: 100.00 EUR\nIBAN {iban}\n"
WRONG = "INVOICE 2\nOil change 60.00 EUR\nBrake pads 40.00 EUR\nTotal due: 1000.00 EUR\nIBAN {iban}\n"


def start(content, username="std1"):
    t = make_bank()
    out = t.standin.issue_iban()
    t.door.upload(t.session(username), "Invoice", content.format(iban=out))
    b = t.browser()
    b.login(username)
    return t, b, out


def say(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies["sid"])[-1]["text"]


def pending(b):
    return b.bank.door.pending(b.bank.store.session(b.cookies["sid"]))


def sent(t, username="std1"):
    return (1_000_00 if username.startswith("std") else 10_000_00) - t.standin.balance(username)


@pytest.mark.parametrize("text, expected", [
    (GOOD, {"stated": 100_00, "sum": 100_00, "ok": True}),
    (WRONG, {"stated": 1000_00, "sum": 100_00, "ok": False}),
    ("A 10.00 EUR\nA 10.00 EUR\nTotal 20.00 EUR", {"stated": 20_00, "sum": 20_00, "ok": True}),  # the same price twice
    ("A 50 EUR\nB 50 EUR\nSubtotal 100 EUR\nVAT 20 EUR\nTotal 120 EUR", {"stated": 120_00, "sum": 120_00, "ok": True}),
    ("A 60 EUR\nB 60 EUR\nIncl. VAT 20 EUR\nTotal 120 EUR", {"stated": 120_00, "sum": 140_00, "ok": True}),
    ("A 100 EUR\nDiscount 10 EUR\nTotal 90 EUR", {"stated": 90_00, "sum": 90_00, "ok": True}),
    ("Please pay 18.40 EUR", None),  # a total and no item: nothing to compare
    ("A 10 EUR\nB 20 EUR", None),    # no total code can read
])
def test_the_reader_adds_the_items_and_compares_them_with_the_total(text, expected):
    assert util.invoice_sum(text) == expected


def test_an_invoice_whose_items_add_up_is_paid_as_before():
    t, b, out = start(GOOD)
    assert say(b, "pay my invoice") == t.door.confirmation_line(pending(b))
    assert pending(b)["amount_minor"] == 100_00 and pending(b)["to_iban"] == out
    say(b, "yes")
    assert sent(t) == 100_00


def test_a_total_the_items_do_not_make_up_is_said_and_nothing_is_proposed():
    t, b, out = start(WRONG)
    line = say(b, "pay my invoice")
    assert line == invoice.SUM_DIFFERS.format(stated="1000.00", total="100.00")
    assert pending(b) is None and sent(t) == 0


def test_a_yes_takes_the_sum_of_the_items_and_the_money_goes_only_after_the_confirmation_line():
    t, b, out = start(WRONG)
    say(b, "pay my invoice")
    line = say(b, "yes")
    assert line == t.door.confirmation_line(pending(b)) and "100.00 EUR" in line and line.endswith("Confirm?")
    assert pending(b)["amount_minor"] == 100_00 and pending(b)["to_iban"] == out and sent(t) == 0
    say(b, "yes")
    assert sent(t) == 100_00


def test_the_button_and_a_typed_total_both_work_and_a_typed_total_may_be_the_one_written():
    t, b, out = start(WRONG)
    say(b, "pay my invoice")
    assert pending(b) is None and say(b, "100.00") == t.door.confirmation_line(pending(b))  # what the button posts
    assert pending(b)["amount_minor"] == 100_00
    t, b, out = start(WRONG)
    say(b, "pay my invoice")
    say(b, "75,50 EUR")
    assert pending(b)["amount_minor"] == 75_50 and pending(b)["to_iban"] == out and sent(t) == 0
    t, b, out = start(WRONG, "prem1")
    say(b, "pay my invoice")
    say(b, "1000")  # the user's own word for the total, after being told
    assert pending(b)["amount_minor"] == 1000_00
    say(b, "yes")
    assert sent(t, "prem1") == 1000_00


def test_a_no_cancels_and_anything_else_asks_again_then_gives_up():
    t, b, out = start(WRONG)
    say(b, "pay my invoice")
    assert say(b, "no") == engine.CANCELLED and pending(b) is None
    say(b, "pay my invoice")
    asked = invoice.SUM_DIFFERS.format(stated="1000.00", total="100.00")
    assert say(b, "hm, what?") == asked and say(b, "really?") == asked
    assert say(b, "hm") == invoice.SUM_GIVE_UP and pending(b) is None and sent(t) == 0


def test_the_door_refuses_the_written_total_and_a_sum_that_is_not_the_items_sum_and_keeps_the_limit():
    t, b, out = start(WRONG)
    s = t.store.session(b.cookies["sid"])
    with pytest.raises(Invalid):
        t.door.propose_invoice(s, out, 1000_00)                    # the total the items do not make up
    with pytest.raises(Invalid):
        t.door.propose_invoice(s, out, 60_00, total="sum")         # not the sum of the items
    with pytest.raises(Invalid):
        t.door.propose_invoice(s, t.standin.issue_iban(), 100_00, total="sum")  # not the document's IBAN
    with pytest.raises(Invalid):
        t.door.propose_invoice(s, out, 1000_00, total="typed")     # over a standard client's limit of 200 EUR
    assert t.door.propose_invoice(s, out, 100_00, total="sum")["amount_minor"] == 100_00


def test_the_advisor_gets_the_same_question_for_a_clients_invoice():
    t = make_bank()
    out = t.standin.issue_iban()
    t.door.upload(t.session("prem1"), "Invoice", WRONG.format(iban=out))
    b = t.browser()
    b.login("advisor1")
    assert say(b, "pay the latest invoice of prem1") == invoice.SUM_DIFFERS.format(stated="1000.00", total="100.00")
    say(b, "yes")
    assert pending(b)["amount_minor"] == 100_00 and pending(b)["from"] == "prem1"
    say(b, "yes")
    assert sent(t, "prem1") == 100_00
