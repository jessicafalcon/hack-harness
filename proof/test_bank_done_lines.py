"""Proof that the bank's audit table says when a write was carried out (t444). No model, no network: the stand-in
master bank, harmless values.

"allowed" is the policy's yes, before the master bank is asked. "done" is one line after the master bank accepted:
actor, the actor's role, the operation's policy name, the username changed, no detail (the contract in bank/door.py).
"""

import pytest

from bank.door import Invalid
from bank.master import MasterError
from bank.testing import make_bank
from ops.mode import READ_ONLY, Mode

NEW = ("created1", "a stand-in password", "Created One", "1 rue X", "0102", "standard")


def done(t, operation=None):
    """The "done" lines as (actor, role, operation, target, detail), oldest first."""
    return [(a["username"], a["role"], a["operation"], a["target"], a["detail"]) for a in t.store.audit(500)
            if a["decision"] == "done" and operation in (None, a["operation"])]


def test_a_confirmed_transfer_leaves_exactly_one_done_line_and_a_proposal_alone_leaves_none():
    t = make_bank()
    me, to = t.session("std1"), t.standin.issue_iban()
    t.door.propose_transfer(me, to, "12.50")
    assert done(t) == [] and t.standin.balance("std1") == 1_000_00
    t.door.confirm(me)
    assert done(t) == [("std1", "client_standard", "send_transfer", "std1", "")]
    assert t.standin.balance("std1") == 1_000_00 - 12_50
    allowed = [a for a in t.store.audit(500) if a["operation"] == "send_transfer" and a["decision"] == "allowed"]
    assert len(allowed) == 2  # the policy's yes at the proposal and at the confirmation: as before


def test_a_cancelled_proposal_and_a_second_confirm_leave_nothing_more():
    t = make_bank()
    me, to = t.session("std1"), t.standin.issue_iban()
    t.door.propose_transfer(me, to, "5")
    t.door.cancel(me)
    assert done(t) == []
    t.door.propose_transfer(me, to, "5")
    t.door.confirm(me)
    with pytest.raises(Invalid):
        t.door.confirm(me)
    assert len(done(t)) == 1


def test_a_confirm_the_master_bank_refuses_leaves_no_done_line():
    t = make_bank()
    me, to = t.session("std1"), t.standin.issue_iban()
    t.door.propose_transfer(me, to, "150")
    t.door.confirm(me)
    t.door.propose_transfer(me, to, "150")
    with pytest.raises(MasterError):
        t.door.confirm(me)  # over the master bank's window
    assert len(done(t)) == 1 and t.standin.balance("std1") == 850_00


def test_a_confirm_the_master_bank_does_not_answer_leaves_none_until_the_second_goes_through():
    t = make_bank()
    me, to = t.session("std1"), t.standin.issue_iban()
    t.door.propose_transfer(me, to, "30")
    real, asked = t.standin.request, []

    def lost(token, method, path, body=None, idem=None):
        if method == "POST" and path == "/v1/transfers":
            asked.append(idem)
            if len(asked) == 1:
                return 503, {"error": {"code": "unreachable", "message": ""}}
        return real(token, method, path, body, idem)

    t.standin.request = lost
    with pytest.raises(MasterError):
        t.door.confirm(me)
    assert done(t) == []
    t.door.confirm(me)
    assert done(t) == [("std1", "client_standard", "send_transfer", "std1", "")]


def test_an_advisors_transfer_has_the_advisor_as_actor_and_the_client_as_target():
    t = make_bank()
    adv = t.session("advisor1")
    t.door.choose_client(adv, "prem2")
    adv = t.store.session(adv.sid)
    t.door.propose_transfer(adv, t.standin.issue_iban(), "20")
    t.door.confirm(adv)
    assert done(t) == [("advisor1", "advisor", "send_transfer", "prem2", "")]


def test_a_scheduled_payment_and_a_change_to_one_each_leave_one_line():
    t = make_bank()
    me = t.session("std1")
    t.door.propose_schedule(me, t.standin.issue_iban(), "12.50", "monthly")
    assert done(t) == []
    t.door.confirm(me)
    assert done(t) == [("std1", "client_standard", "schedule_transfer", "std1", "")]
    (sid,) = t.standin.scheduled
    t.door.propose_scheduled_change(me, sid, amount="20")
    assert len(done(t)) == 1
    t.door.confirm(me)
    assert done(t)[1:] == [("std1", "client_standard", "modify_scheduled_transfer", "std1", "")]


def test_an_uploaded_invoice_paid_leaves_the_done_line_and_the_invoice_paid_line():
    t = make_bank()
    me, to = t.session("std1"), t.standin.issue_iban()
    doc = t.door.upload(me, "Invoice", f"Please pay 12.50 EUR to {to}")
    assert done(t) == [("std1", "client_standard", "upload_document", "std1", "")]
    t.door.propose_invoice(me, to, 12_50, doc["document_id"])
    t.door.confirm(me)
    assert done(t)[1:] == [("std1", "client_standard", "pay_invoice", "std1", ""),
                           ("std1", "client_standard", "invoice_paid", str(doc["document_id"]), "")]
    with pytest.raises(Invalid):  # the paid-once rule still reads its own line
        t.door.propose_invoice(me, to, 12_50, doc["document_id"])


def test_a_profile_change_leaves_one_line():
    t = make_bank()
    me = t.session("std1")
    t.door.profile_change(me, phone="0102030405")
    assert done(t) == [("std1", "client_standard", "update_profile", "std1", "")]
    with pytest.raises(Invalid):
        t.door.profile_change(me, phone=" ")
    assert len(done(t)) == 1


def test_each_admin_change_leaves_its_line_with_the_username_changed():
    t = make_bank()
    a = t.session("admin1")
    t.door.admin_create(a, *NEW)
    t.door.admin_set(a, "created1", "category", "premium")
    t.door.admin_set(a, "created1", "limit", "50")
    t.door.admin_set(a, "created1", "status", "suspended")
    t.door.admin_close(a, "created1")
    assert done(t) == [("admin1", "admin", op, "created1", "") for op in
                       ("create_account", "change_category", "change_limit", "change_status", "delete_account")]


def test_an_admin_change_that_is_not_carried_out_leaves_none():
    t = make_bank()
    a = t.session("admin1")
    with pytest.raises(Invalid):
        t.door.admin_set(a, "nobody", "status", "suspended")
    with pytest.raises(Invalid):
        t.door.admin_set(a, "std1", "category", "gold")
    with pytest.raises(MasterError):
        t.door.admin_set(a, "admin1", "status", "suspended")  # the master bank protects it
    assert done(t) == []


def test_at_read_only_nothing_is_done(tmp_path):
    t = make_bank()
    me, a, to = t.session("std1"), t.session("admin1"), t.standin.issue_iban()
    t.door.propose_transfer(me, to, "5")
    t.door._mode = Mode(tmp_path / "mode.json")
    t.door._mode.set(READ_ONLY, "the proof")
    for call in (lambda: t.door.confirm(me), lambda: t.door.propose_transfer(me, to, "5"),
                 lambda: t.door.schedule(me, to, "5", "weekly"), lambda: t.door.profile_change(me, phone="0102"),
                 lambda: t.door.upload(me, "Note", "a stand-in document"), lambda: t.door.admin_create(a, *NEW),
                 lambda: t.door.admin_set(a, "std1", "limit", "50"), lambda: t.door.admin_close(a, "std1")):
        with pytest.raises(Invalid):
            call()
    assert done(t) == [] and t.standin.balance("std1") == 1_000_00


def test_the_sign_up_pace_still_counts_only_its_own_line():
    t = make_bank()
    me, to = t.session("std1"), t.standin.issue_iban()
    for _ in range(3):
        t.door.propose_transfer(me, to, "5")
        t.door.confirm(me)
    assert t.store.count("signed_up", "done", 3600) == 0 and not t.store.logged("invoice_paid", "std1")
