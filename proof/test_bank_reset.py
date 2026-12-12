"""bank/reset.py: the clean-up between the halves. Stand-in values only; a tmp_path file made by bank.store.Store."""

from __future__ import annotations

import sqlite3

import pytest

from bank import reset
from bank.store import Store

TABLES = reset.TABLES
NAMES = ("std-one", "prem-one", "newcomer-zed", "gone-quiet")
CHAT_TEXT = "a harmless stand-in sentence"
PROPOSAL_WORD = "standinbody"


def make(tmp_path):
    """A bank file with something in every table. Returns the file and a session id that works."""
    file = tmp_path / "bank.sqlite3"
    store = Store(str(file), clock=lambda: 1000.0)
    store.put_user("std-one", "client_standard", "x", "u1", "a1", "IBAN1", "Std One", "original")
    store.put_user("prem-one", "client_premium", "x", "u2", "a2", "IBAN2", "Prem One", "original")
    store.put_user("newcomer-zed", "client_standard", "x", "u3", "a3", "IBAN3", "Zed", "signup")
    store.put_user("gone-quiet", "client_standard", "x", "u4", "a4", "IBAN4", "Quiet", "signup")
    store.put_user("Odd Origin", "client_standard", "x", "u5", "a5", "IBAN5", "Odd", "Something <b>odd</b>")
    store.set_suspended("gone-quiet", True)
    sid = store.open_session("std-one").sid
    store.open_session("prem-one")
    store.put_proposal(sid, {"what": PROPOSAL_WORD})
    store.say(sid, "user", CHAT_TEXT)
    store.say("visitor-1", "bot", CHAT_TEXT)
    store.note_failure("std-one")
    store.note_failure("nobody")
    store.note_failure("nobody")
    store.bump("asked")
    store.bump("asked")
    store.bump("no answer")
    store.log("std-one", "client_standard", "login", "", "done")
    store.log("newcomer-zed", "client_standard", "signed_up", "", "done")
    store.log("prem-one", "client_premium", "transfer", "a1", "denied", "over the limit")
    assert store.session(sid) is not None
    store._db.close()
    return file, sid


def counts(file) -> dict:
    db = sqlite3.connect(file)
    try:
        return {t: db.execute(f"select count(*) from {t}").fetchone()[0] for t in TABLES}
    finally:
        db.close()


def rows(file, table) -> list:
    db = sqlite3.connect(file)
    try:
        return db.execute(f"select * from {table} order by rowid").fetchall()
    finally:
        db.close()


BEFORE = {"users": 5, "sessions": 2, "proposals": 1, "chat": 2, "failures": 3, "model_counts": 2, "suspended": 1, "audit": 3}


def test_the_dry_run_changes_nothing_and_prints_no_name_or_text(tmp_path, capsys):
    file, _ = make(tmp_path)
    data = file.read_bytes()
    assert reset.main(["--db", str(file)]) == 0
    out = capsys.readouterr().out
    assert file.read_bytes() == data and counts(file) == BEFORE
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bank.sqlite3"]
    for word in (*NAMES, "Odd Origin", "odd</b>", CHAT_TEXT, PROPOSAL_WORD, "IBAN", "over the limit"):
        assert word not in out
    assert "nothing was changed" in out
    assert "original / client_premium: 1" in out and "signup / client_standard: 2" in out
    assert "other / client_standard: 1" in out  # an origin that is not one of our labels is not printed
    assert "suspended: 1" in out and "1970-01-01 00:16:40 UTC" in out
    assert "--apply would remove: sessions 2, proposals 1, chat 2, failures 3, model_counts 2" in out


def test_look_gives_numbers_and_says_what_the_flags_would_leave(tmp_path):
    file, _ = make(tmp_path)
    seen = reset.look(file)
    assert seen["rows"] == BEFORE and seen["resets"] == 0 and seen["newest_audit"] == 1000.0
    assert seen["users"][("original", "client_standard")] == 1
    assert reset.look(file, keep_sessions=True, keep_counts=True)["would_remove"] == {"chat": 2, "failures": 3}
    assert counts(file) == BEFORE


def test_apply_removes_the_four_kinds_and_the_counts_and_keeps_the_rest(tmp_path):
    file, sid = make(tmp_path)
    users, suspended, audit = rows(file, "users"), rows(file, "suspended"), rows(file, "audit")
    removed = reset.apply(file, "  jessica  ", clock=lambda: 2000.0)
    assert removed == {"sessions": 2, "proposals": 1, "chat": 2, "failures": 3, "model_counts": 2}
    assert counts(file) == {**BEFORE, "sessions": 0, "proposals": 0, "chat": 0, "failures": 0, "model_counts": 0, "audit": 4}
    assert rows(file, "users") == users and rows(file, "suspended") == suspended
    after = rows(file, "audit")
    assert after[:3] == audit
    assert after[3] == (2000.0, "jessica", "person", "reset", "", "done",
                        "removed: sessions 2, proposals 1, chat 2, failures 3, model_counts 2")
    store = Store(str(file), clock=lambda: 2001.0)
    assert store.session(sid) is None and store.proposal(sid) is None and store.chat(sid) == []
    assert store.model_counts() == {} and store.recent_failures("nobody", 5000) == 0
    assert store.user("std-one")["role"] == "client_standard" and store.suspended("gone-quiet")
    assert store.logged("reset", "") and reset.look(file)["resets"] == 1


def test_apply_works_while_the_bank_has_the_file_open(tmp_path):
    file, sid = make(tmp_path)
    bank = Store(str(file), clock=lambda: 1500.0)  # the running bank
    assert bank.session(sid) is not None
    reset.apply(file, "jessica", clock=lambda: 2000.0)
    assert bank.session(sid) is None
    assert bank.open_session("std-one").sid and bank.audit()[-1]["operation"] == "reset"


def test_the_flags_leave_sessions_with_their_proposals_and_the_counts(tmp_path):
    file, sid = make(tmp_path)
    removed = reset.apply(file, "jessica", clock=lambda: 1100.0, keep_sessions=True, keep_counts=True)
    assert removed == {"chat": 2, "failures": 3}
    assert counts(file) == {**BEFORE, "chat": 0, "failures": 0, "audit": 4}
    store = Store(str(file), clock=lambda: 1100.0)
    assert store.session(sid) is not None and store.proposal(sid)["what"] == PROPOSAL_WORD
    assert store.model_counts() == {"asked": 2, "no answer": 1}


def test_apply_needs_a_name_and_cuts_a_long_one(tmp_path):
    file, _ = make(tmp_path)
    with pytest.raises(ValueError):
        reset.apply(file, "   ")
    assert counts(file) == BEFORE
    reset.apply(file, "n" * 200, clock=lambda: 2000.0)
    assert len(rows(file, "audit")[-1][1]) == reset.BY_LENGTH


def test_main_with_apply_and_no_terminal_refuses_and_changes_nothing(tmp_path, capsys):
    file, sid = make(tmp_path)
    data = file.read_bytes()
    assert reset.main(["--db", str(file), "--apply", "--by", "jessica"]) == 1
    assert capsys.readouterr().out.startswith("Refused:")
    assert file.read_bytes() == data
    assert reset.main(["--db", str(file), "--apply"]) == 2  # no name
    assert file.read_bytes() == data


def test_main_applies_at_a_terminal(tmp_path, capsys, monkeypatch):
    file, _ = make(tmp_path)
    monkeypatch.setattr(reset.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(reset.sys.stdout, "isatty", lambda: True, raising=False)
    assert reset.main(["--db", str(file), "--apply", "--by", "jessica"]) == 0
    out = capsys.readouterr().out
    assert "removed: sessions 2, proposals 1, chat 2, failures 3, model_counts 2" in out
    assert counts(file)["sessions"] == 0 and counts(file)["users"] == 5
    for word in (*NAMES, CHAT_TEXT, PROPOSAL_WORD):
        assert word not in out


def test_a_missing_file_says_so_and_creates_nothing(tmp_path, capsys):
    missing = tmp_path / "nothing.sqlite3"
    assert reset.main(["--db", str(missing)]) == 1
    assert capsys.readouterr().out.startswith("Stopped:")
    with pytest.raises(reset.NotTheBank):
        reset.apply(missing, "jessica")
    assert list(tmp_path.iterdir()) == []


def test_a_file_that_is_not_the_bank_is_refused_and_left_alone(tmp_path, capsys):
    other = tmp_path / "other.sqlite3"
    db = sqlite3.connect(other)
    db.execute("create table sessions (sid text)")
    db.execute("insert into sessions values ('s')")
    db.commit()
    db.close()
    words = tmp_path / "words.txt"
    words.write_text("not a database at all, only words " * 40)
    for file in (other, words):
        data = file.read_bytes()
        assert reset.main(["--db", str(file)]) == 1
        assert capsys.readouterr().out.startswith("Stopped:")
        with pytest.raises(reset.NotTheBank):
            reset.apply(file, "jessica")
        assert file.read_bytes() == data


def test_an_older_file_without_the_newer_tables_is_still_reset(tmp_path):
    file, _ = make(tmp_path)
    db = sqlite3.connect(file)
    db.execute("drop table model_counts")
    db.commit()
    db.close()
    assert reset.look(file)["rows"]["model_counts"] is None
    assert reset.apply(file, "jessica", clock=lambda: 2000.0)["model_counts"] == 0
    assert counts_without(file, "model_counts")["sessions"] == 0


def counts_without(file, missing) -> dict:
    db = sqlite3.connect(file)
    try:
        return {t: db.execute(f"select count(*) from {t}").fetchone()[0] for t in TABLES if t != missing}
    finally:
        db.close()
