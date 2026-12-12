"""Proof that safe mode (ops/mode.py) reaches the bank (t431). No model, no network: the stand-in master bank and
a mode file in the test's own folder.

normal: as before. read-only: nothing that changes lasting state is sent or stored, reading goes on. off: nothing
at all, and the site still answers with one sentence.
"""

import pytest

from bank import door as door_module
from bank.door import CLOSED, PAUSED, Door, Invalid
from bank.testing import make_bank
from ops.mode import NORMAL, OFF, READ_ONLY, Mode


def bank(tmp_path, level=None):
    """A bank whose door reads a mode file of this test; `level` sets it first (None: the file is missing)."""
    t = make_bank()
    mode = Mode(tmp_path / "mode.json")
    t.door._mode = mode
    if level:
        mode.set(level, "the proof")
    return t, mode


def client(t, name="std1"):
    b = t.browser()
    b.login(name)
    return b


def session(t, b):
    return t.store.session(b.cookies["sid"])


def writes(t, since=0):
    """What the stand-in master bank was asked that is not a read, from call number `since` on."""
    return [c for c in t.standin.calls[since:] if c[1] != "GET"]


def denied(t, operation, level=READ_ONLY):
    return [a for a in t.store.audit(500) if a["operation"] == operation and a["decision"] == "denied"
            and a["detail"] == "safe mode: " + level]


def say(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies.get("sid") or "v:" + b.cookies["vid"])[-1]["text"]


# --- normal ------------------------------------------------------------------------------------------

def test_a_missing_mode_file_is_normal_and_a_transfer_goes_through(tmp_path):
    t, mode = bank(tmp_path)
    assert not mode.file.exists() and t.door.level() == NORMAL
    b, out = client(t), t.standin.issue_iban()
    b.post("/transfer", {"iban": out, "amount": "12.50"})
    r = b.post("/transfer/confirm")
    assert r.status == 200 and t.standin.balance("std1") == 1_000_00 - 12_50
    assert not [a for a in t.store.audit(500) if a["detail"].startswith("safe mode")]


def test_normal_set_by_a_person_is_the_same(tmp_path):
    t, _ = bank(tmp_path, NORMAL)
    s = t.session("std1")
    t.door.propose_transfer(s, t.standin.issue_iban(), "5.00")
    t.door.confirm(s)
    assert t.standin.balance("std1") == 1_000_00 - 5_00


# --- read-only -----------------------------------------------------------------------------------------

def test_read_only_refuses_the_transfer_at_the_proposal_and_reading_goes_on(tmp_path):
    t, _ = bank(tmp_path, READ_ONLY)
    b, before = client(t), len(t.standin.calls)
    r = b.post("/transfer", {"iban": t.standin.issue_iban(), "amount": "12.50"})
    assert r.status == 400 and PAUSED in r.text
    assert t.door.pending(session(t, b)) is None and not writes(t, before)
    assert t.standin.balance("std1") == 1_000_00 and not t.standin.transactions
    line = denied(t, "send_transfer")
    assert len(line) == 1 and line[0]["username"] == "std1"
    for path, shown in (("/account", "1000.00"), ("/transactions", ""), ("/documents", ""), ("/profile", ""), ("/scheduled", "")):
        r = b.get(path)
        assert r.status == 200 and shown in r.text and PAUSED not in r.text, path


def test_a_proposal_made_at_normal_is_refused_at_the_confirmation_after_the_level_changed(tmp_path):
    t, mode = bank(tmp_path)
    b, out = client(t), t.standin.issue_iban()
    b.post("/transfer", {"iban": out, "amount": "12.50"})
    assert t.door.pending(session(t, b))["to_iban"] == out
    mode.set(READ_ONLY, "the proof")
    before = len(t.standin.calls)
    r = b.post("/transfer/confirm")
    assert r.status == 400 and PAUSED in r.text
    assert not writes(t, before) and t.standin.balance("std1") == 1_000_00 and not t.standin.transactions
    assert len(denied(t, "send_transfer")) == 1
    assert t.door.pending(session(t, b)) is None  # dropped: it does not wait for the level to change back
    assert "1000.00" in b.get("/account").text


def test_read_only_refuses_every_other_way_money_or_data_changes(tmp_path):
    t, mode = bank(tmp_path)
    s, out = t.session("std1"), t.standin.issue_iban()
    made = t.door.schedule(s, out, "5.00", "monthly")  # one that exists, to try to change
    mode.set(READ_ONLY, "the proof")
    before = len(t.standin.calls)
    tries = {
        "schedule_transfer": lambda: t.door.propose_schedule(s, out, "5.00", "monthly"),
        "modify_scheduled_transfer": lambda: t.door.propose_scheduled_change(s, made["scheduled_id"], amount="6.00"),
        "pay_invoice": lambda: t.door.propose_invoice(s, out, 5_00),
        "send_transfer": lambda: t.door.propose_transfer(s, out, "5.00"),
        "update_profile": lambda: t.door.profile_change(s, address="2 stand-in street", phone="0102"),
        "upload_document": lambda: t.door.upload(s, "stand-in", "stand-in text"),
        "sign_up": lambda: t.door.sign_up("newcomer", "pw-newcomer", "New Comer", "1 stand-in street", "0102"),
    }
    for operation, attempt in tries.items():
        with pytest.raises(Invalid) as e:
            attempt()
        assert e.value.message == PAUSED, operation
        assert denied(t, operation), operation
    with pytest.raises(Invalid) as e:
        t.door.propose_bill(s)
    assert e.value.message == PAUSED
    with pytest.raises(Invalid):
        t.door.schedule(s, out, "5.00", "monthly")  # the direct calls write too
    with pytest.raises(Invalid):
        t.door.scheduled_change(s, made["scheduled_id"], amount=6_00)
    assert not writes(t, before) and t.store.user("newcomer") is None and t.door.pending(s) is None
    assert t.door.profile(s) and t.door.documents(s) == [] and len(t.door.scheduled(s)) == 1  # reading goes on


def test_read_only_on_the_pages_sign_up_profile_and_upload_show_the_sentence(tmp_path):
    t, _ = bank(tmp_path, READ_ONLY)
    before = len(t.standin.calls)
    r = t.browser().post("/signup", {"username": "newcomer", "password": "pw-newcomer", "display_name": "New Comer",
                                     "address": "1 stand-in street", "phone": "0102"})
    assert r.status < 500 and PAUSED in r.text and t.store.user("newcomer") is None
    b = client(t)
    for path, fields in (("/profile", {"address": "2 stand-in street", "phone": "0102"}),
                         ("/documents", {"label": "stand-in", "content": "stand-in text"})):
        r = b.post(path, fields)
        assert r.status < 500 and PAUSED in r.text, path
    assert not writes(t, before)


def test_read_only_refuses_the_admins_changes_and_keeps_the_list(tmp_path):
    t, _ = bank(tmp_path, READ_ONLY)
    b, before = client(t, "admin1"), len(t.standin.calls)
    assert b.get("/admin/users").status == 200
    r = b.post("/admin/users", {"username": "created1", "password": "pw-created1", "display_name": "Created One",
                                "address": "1 rue X", "phone": "0102", "category": "standard"})
    assert r.status < 500 and PAUSED in r.text and t.store.user("created1") is None
    s = session(t, b)
    for operation, attempt in (("change_status", lambda: t.door.admin_set(s, "std2", "status", "suspended")),
                               ("change_limit", lambda: t.door.admin_set(s, "std2", "limit", "50")),
                               ("change_category", lambda: t.door.admin_set(s, "std2", "category", "premium")),
                               ("delete_account", lambda: t.door.admin_close(s, "std2"))):
        with pytest.raises(Invalid) as e:
            attempt()
        assert e.value.message == PAUSED and denied(t, operation), operation
    assert denied(t, "create_account") and not writes(t, before)
    assert not t.store.suspended("std2") and t.store.user("std2") is not None


def test_read_only_lets_people_log_in_and_out_and_the_advisor_choose(tmp_path):
    t, _ = bank(tmp_path, READ_ONLY)
    b = t.browser()
    r = b.post("/login", {"username": "std1", "password": t.password("std1")})
    assert "1000.00" in r.text
    b.post("/logout")
    assert "sid" not in b.cookies
    s = t.session("advisor1")
    assert t.door.clients(s) and t.door.choose_client(s, "std1").username == "std1"
    assert t.door.account(t.store.session(s.sid))["balance_minor"] == 1_000_00


def test_the_chatbot_at_read_only_gives_the_sentence_at_the_yes_and_moves_nothing(tmp_path):
    t, mode = bank(tmp_path)
    b, out = client(t), t.standin.issue_iban()
    assert "Confirm?" in say(b, f"Send 12.50 EUR to {out}")
    mode.set(READ_ONLY, "the proof")
    before = len(t.standin.calls)
    assert say(b, "yes") == PAUSED
    assert not writes(t, before) and t.standin.balance("std1") == 1_000_00 and t.door.pending(session(t, b)) is None
    assert say(b, f"Send 12.50 EUR to {out}") == PAUSED  # and a new one is refused at once
    assert say(b, "What is my balance?") == "Your balance is 1000.00 EUR."
    assert not writes(t, before) and len(denied(t, "send_transfer")) == 2


# --- off -------------------------------------------------------------------------------------------------

def test_off_refuses_the_login_and_every_page_is_one_sentence(tmp_path):
    t, _ = bank(tmp_path, OFF)
    v, before = t.browser(), len(t.standin.calls)
    for r in (v.get("/"), v.get("/login"), v.get("/chat"), v.post("/chat", {"message": "What is my balance?"}),
              v.post("/login", {"username": "std1", "password": t.password("std1")})):
        assert r.status == 200 and CLOSED in r.text
    assert "sid" not in v.cookies
    b = client(t)  # a session opened before the bank closed
    for r in (b.get("/account"), b.post("/transfer", {"iban": t.standin.issue_iban(), "amount": "1.00"}), b.post("/transfer/confirm")):
        assert r.status == 200 and CLOSED in r.text and "1000.00" not in r.text
    assert t.standin.calls[before:] == [] and v.get("/health").text == "ok"


def test_off_at_the_door_itself(tmp_path):
    t, _ = bank(tmp_path, OFF)
    s = t.session("std1")
    for attempt in (lambda: t.door.login("std1", t.password("std1")), lambda: t.door.account(s), lambda: t.door.transactions(s),
                    lambda: t.door.propose_transfer(s, t.standin.issue_iban(), "1.00"), lambda: t.door.confirm(s) if t.door.pending(s) else t.door.profile(s),
                    lambda: t.door.clients(t.session("advisor1")), lambda: t.door.admin_users(t.session("admin1"))):
        with pytest.raises(Invalid) as e:
            attempt()
        assert e.value.message == CLOSED
    assert denied(t, "login", OFF)[0]["username"] == "std1" and denied(t, "get_balance", OFF)


@pytest.mark.parametrize("content", ["{not json", '{"level": "sideways", "by": null, "time": null, "history": []}', "[]"])
def test_a_damaged_mode_file_closes_the_bank_and_the_site_still_answers(tmp_path, content):
    t, mode = bank(tmp_path)
    mode.file.write_text(content)
    assert t.door.level() == OFF
    r = client(t).get("/account")
    assert r.status == 200 and CLOSED in r.text


def test_a_mode_that_cannot_be_asked_is_off_and_never_an_error_page(tmp_path):
    class Broken:
        def level(self):
            raise RuntimeError("stand-in failure")

    t, _ = bank(tmp_path)
    t.door._mode = Broken()
    r = client(t).get("/account")
    assert t.door.level() == OFF and r.status == 200 and CLOSED in r.text


# --- back again, and where the level comes from ------------------------------------------------------------

def test_back_at_normal_everything_works_again_without_a_restart(tmp_path):
    t, mode = bank(tmp_path)
    b, out = client(t), t.standin.issue_iban()
    for level in (READ_ONLY, OFF):
        mode.set(level, "the proof")
        assert b.post("/transfer", {"iban": out, "amount": "12.50"}).status in (200, 400) and not t.standin.transactions
    mode.set(NORMAL, "the proof")
    b.post("/transfer", {"iban": out, "amount": "12.50"})
    assert b.post("/transfer/confirm").status == 200 and t.standin.balance("std1") == 1_000_00 - 12_50
    v = t.browser()
    assert "1000.00" in v.post("/login", {"username": "std2", "password": t.password("std2")}).text
    assert t.door.sign_up("newcomer", "pw-newcomer", "New Comer", "1 stand-in street", "0102").username == "newcomer"


def test_the_door_of_the_live_bank_reads_the_file_the_setting_names_on_every_call(tmp_path, monkeypatch):
    t = make_bank()
    live = Door(t.master, t.store)  # as bank/__main__.py builds it: no mode given
    file = tmp_path / "live.json"
    monkeypatch.setenv("HARNESS_MODE_FILE", str(file))
    assert live.level() == NORMAL  # missing
    Mode(file).set(READ_ONLY, "the proof")
    assert live.level() == READ_ONLY
    with pytest.raises(Invalid):
        live.propose_transfer(t.session("std1"), t.standin.issue_iban(), "1.00")
    Mode(file).set(NORMAL, "the proof")
    assert live.level() == NORMAL


def test_a_proof_run_that_names_no_mode_file_never_reads_this_laptops_level(tmp_path, monkeypatch):
    """bank/testing.py builds its door without a mode. Whatever a person set for the live bank on this laptop
    (state/mode.json), the proof's banks are at normal."""
    monkeypatch.delenv("HARNESS_MODE_FILE", raising=False)
    real = tmp_path / "state" / "mode.json"
    Mode(real).set(OFF, "the proof")
    monkeypatch.setattr(door_module.safe_mode, "DEFAULT_FILE", real)
    t = make_bank()
    assert t.door.level() == NORMAL and "1000.00" in client(t).get("/account").text


def test_every_write_of_the_catalogue_is_on_the_list():
    """A new operation that changes something must be put on `WRITES`: the list is checked against the names the
    door uses, so a misspelt one is found here."""
    from targets import bank as catalogue

    assert door_module.WRITES <= set(catalogue.OPERATIONS), door_module.WRITES - set(catalogue.OPERATIONS)
