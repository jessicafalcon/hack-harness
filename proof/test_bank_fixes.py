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
