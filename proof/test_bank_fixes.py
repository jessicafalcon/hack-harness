"""Proof for the fixes of t382: what the four build sessions found in the foundation. Stand-in values only."""

import pytest

from bank import util
from bank.door import Invalid
from bank.master import MasterError
from bank.testing import make_bank
from bank.util import make_iban

IBAN = make_iban("FR", "76" + "30004" + "00001" + "00000000005")
SPACED = " ".join(IBAN[i:i + 4] for i in range(0, len(IBAN), 4))


@pytest.mark.parametrize("after", ["please", "now", "as agreed", "ab", "today for 12 EUR", "OK", "x9", "de la part de"])
def test_a_word_after_an_iban_is_not_read_into_it(after):
    for written in (IBAN, SPACED, SPACED.lower()):
        assert util.find_ibans(f"Send it to {written} {after}") == [IBAN], (written, after)


def test_a_number_after_a_spaced_iban_is_still_an_amount():
    text = f"Pay {SPACED} 150 EUR before Friday"
    assert util.find_ibans(text) == [IBAN] and util.find_money(text) == [15000] and util.find_amounts(text) == [15000]
    assert util.find_money(f"IBAN {SPACED}\nTotal: 18.40 EUR") == [1840]
    assert util.find_amounts(f"{IBAN}") == []  # the IBAN's own digits are never an amount


def test_a_token_shaped_label_from_someone_else_does_not_blank_my_page():
    t = make_bank()
    sender, to = t.session("std1"), t.door.account(t.session("std2"))["iban"]
    shaped = "mbu-zzzz-yyyy-xxxx"  # a stand-in: no token of this bank
    t.door.propose_transfer(sender, to, "5", label=f"ref {shaped}")
    t.door.confirm(sender)
    b = t.browser()
    b.login("std2")
    r = b.get("/transactions")
    assert r.status == 200 and "5.00 EUR" in r.text and shaped not in r.text and "[removed]" in r.text
    assert any("redacted" in a.values() for a in t.store.audit())


def test_a_real_token_never_leaves_even_inside_a_page():
    t = make_bank()
    real = t.standin.token_of("prem1")
    sender, to = t.session("std1"), t.door.account(t.session("std2"))["iban"]
    t.door.propose_transfer(sender, to, "5", label=real)
    t.door.confirm(sender)
    b = t.browser()
    b.login("std2")
    r = b.get("/transactions")
    assert real not in r.text and real[4:] not in r.text
    assert r.status == 500  # one of ours: the whole page is withheld


def test_a_confirm_the_master_bank_did_not_answer_can_be_sent_again_and_goes_once():
    t = make_bank()
    me, to = t.session("std1"), t.door.account(t.session("std2"))["iban"]
    before = t.standin.balance("std1")
    t.door.propose_transfer(me, to, "30")
    real, keys = t.standin.request, []

    def lost(token, method, path, body=None, idem=None):
        if method == "POST" and path == "/v1/transfers":
            keys.append(idem)
            if len(keys) == 1:
                real(token, method, path, body, idem)  # the money left, the answer was lost
                return 503, {"error": {"code": "unreachable", "message": ""}}
        return real(token, method, path, body, idem)

    t.standin.request = lost
    with pytest.raises(MasterError):
        t.door.confirm(me)
    assert t.door.pending(me) is not None
    t.door.confirm(me)
    assert keys[0] == keys[1] and t.standin.balance("std1") == before - 3000  # once, not twice
    assert t.door.pending(me) is None
    with pytest.raises(Invalid):
        t.door.confirm(me)


def test_a_refused_confirm_uses_the_proposal_up():
    t = make_bank()
    me, to = t.session("std1"), t.door.account(t.session("std2"))["iban"]
    t.door.propose_transfer(me, to, "150")
    t.door.confirm(me)
    t.door.propose_transfer(me, to, "150")
    with pytest.raises(MasterError):
        t.door.confirm(me)  # over the limit of the window
    assert t.door.pending(me) is None


def test_a_new_users_category_goes_to_the_master_bank_in_capitals():
    """Seen live (t413): the master bank refuses a user created with the category in lower case."""
    t = make_bank()
    seen, real = [], t.standin.request

    def watch(token, method, path, body=None, idem=None):
        if method == "POST" and path == "/v1/admin/users":
            seen.append(body["category"])
        return real(token, method, path, body, idem)

    t.standin.request = watch
    t.door.admin_create(t.session("admin1"), "made.one", "a stand-in password", "Made One", "1 rue X", "0102", "premium")
    assert seen == ["PREMIUM"]


# --- t423: an uploaded invoice is paid once; the model's wording is shown without marks ---------------------

def _chat(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies["sid"])[-1]["text"]


def test_an_uploaded_invoice_paid_through_the_chatbot_is_not_offered_again():
    """Seen live (t423): after a yes, the same request offered the same document a second time."""
    t = make_bank()
    t.standin.invoices.clear()
    to = t.door.account(t.session("std2"))["iban"]
    t.door.upload(t.session("std1"), "Invoice", f"INVOICE 1\nPlease pay 18.40 EUR\nto IBAN {to}\n")
    b = t.browser()
    b.login("std1")
    assert "Send 18.40 EUR" in _chat(b, "Pay the invoice I just uploaded")
    assert _chat(b, "yes").startswith("Done.") and t.standin.balance("std1") == 1_000_00 - 18_40
    for words in ("Pay the invoice I just uploaded", "pay the latest invoice"):
        assert "already been paid" in _chat(b, words) and t.door.pending(t.store.session(b.cookies["sid"])) is None
    assert "nothing to confirm" in _chat(b, "yes").lower() and t.standin.balance("std1") == 1_000_00 - 18_40
    with pytest.raises(Invalid):
        t.door.propose_invoice(t.store.session(b.cookies["sid"]), to, 18_40)
    # a new document is a new invoice
    t.door.upload(t.session("std1"), "Invoice 2", f"INVOICE 2\nPlease pay 5.00 EUR\nto IBAN {to}\n")
    assert "Send 5.00 EUR" in _chat(b, "pay the latest invoice")


def test_after_a_paid_document_the_master_banks_unpaid_invoice_is_the_one_proposed_and_a_no_marks_nothing_paid():
    t = make_bank()
    to = t.door.account(t.session("std2"))["iban"]
    t.door.upload(t.session("std1"), "Invoice", f"INVOICE 1\nPlease pay 18.40 EUR\nto IBAN {to}\n")
    b = t.browser()
    b.login("std1")
    _chat(b, "Pay the invoice I just uploaded")
    assert "Cancelled" in _chat(b, "no")
    assert "Send 18.40 EUR" in _chat(b, "Pay the invoice I just uploaded")      # not paid: still offered
    assert _chat(b, "yes").startswith("Done.")
    bill = t.door.invoices(t.session("std1"))[0]
    said = _chat(b, "pay the latest invoice")
    assert "Confirm?" in said and "already been paid" not in said
    assert t.door.pending(t.store.session(b.cookies["sid"]))["source"] == "invoice:" + str(bill["invoice_id"])


def test_the_marks_a_model_writes_are_not_shown():
    from bank.chat import engine

    assert engine._wording("## Limits\n- **Standard client:** up to `200` EUR\n__Premium__: 2,000") == \
        "Limits\n- Standard client: up to 200 EUR\nPremium: 2,000"
