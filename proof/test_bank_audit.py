"""Proof for the reader of the bank's log of who did what (bank/audit.py, t429). A SQLite file under tmp_path,
written by the bank's own Store with harmless stand-in lines; no bank, no model, no socket."""

import sqlite3

import pytest

from bank import audit
from bank.store import Store

NOW = 100_000.0
HOSTILE = "<script>alert(1)</script>" + "x" * 80  # a username a stranger could type: markup, and far too long


@pytest.fixture
def file(tmp_path):
    """A bank file with old lines (an hour ago) and fresh ones (a minute ago)."""
    path = tmp_path / "bank.sqlite3"
    clock = [NOW - 3600]
    store = Store(str(path), clock=lambda: clock[0])
    store.log("alice", "", "login", "", "denied")
    store.log("alice", "client_standard", "login", "", "allowed")
    store.log("alice", "client_standard", "send_transfer", "alice", "allowed", "acting on the caller's own account")
    store.log("alice", "client_standard", "send_transfer", "alice", "allowed", "acting on the caller's own account")
    store.log("alice", "client_standard", "invoice_paid", "doc-1", "done")
    store.log("root", "admin", "change_status", "bob", "allowed", "administration on any account")
    store.log("newcomer", "client_standard", "signed_up", "", "done")
    clock[0] = NOW - 60
    for _ in range(3):
        store.log("mallory", "", "login", "", "denied")
    store.log("mallory", "client_standard", "change_rights", "", "denied", "role may not invoke this operation")
    store.log("bob", "client_standard", "get_balance", "alice", "denied", "a client may act on their own account only")
    store.log("", "anonymous", "get_balance", "", "denied", "not available to a visitor who is not logged in")
    store.log("eve", "", "sign_up", "", "denied", "the pace of sign-ups")
    store.log("eve", "", "sign_up", "", "denied", "the bank has no reference IBAN of its own")
    store.log("zed", "client_standard", "signed_up", "", "done")
    return path


def test_counts_for_the_window_and_for_all_time(file):
    got = audit.read(file, minutes=15, now=NOW)
    assert got["readable"] and got["newest_age_seconds"] == 60
    recent, whole = got["recent"], got["all"]
    assert (recent["lines"], whole["lines"]) == (9, 16)
    assert (recent["denied"], whole["denied"]) == (8, 9)
    assert (recent["denied_logins"], whole["denied_logins"]) == (3, 4)
    assert whole["denied_login_names"] == [("mallory", 3), ("alice", 1)]
    assert whole["top_denied"][0] == ("mallory", "", 3)
    assert ("(visitor)", "anonymous", 1) in whole["top_denied"]
    assert (recent["signups_done"], whole["signups_done"]) == (1, 2)
    assert whole["signups_refused_pace"] == 1  # the refusal for another reason is not counted as the pace
    assert ("login", "denied", 4) in whole["by"] and ("get_balance", "denied", 2) in whole["by"]


def test_money_and_admin_lines_are_told_apart_from_the_rest(file):
    got = audit.read(file, minutes=15, now=NOW)
    assert got["all"]["money_allowed"] == {"send_transfer": 2} and got["recent"]["money_allowed"] == {}
    assert got["all"]["invoices_paid"] == 1
    assert got["all"]["admin_done"] == [("root", "change_status", "bob", 1)]
    assert got["recent"]["admin_done"] == []  # the client's denied change_rights is not an admin operation done


def test_the_window_is_the_minutes_asked_for(file):
    assert audit.read(file, minutes=120, now=NOW)["recent"]["lines"] == 16
    assert audit.read(file, minutes=0.5, now=NOW)["recent"]["lines"] == 0


def test_the_last_lines_and_the_last_denied_lines_come_oldest_first(file):
    got = audit.read(file, last=3, denied=2, now=NOW)
    assert [r["operation"] for r in got["last"]] == ["sign_up", "sign_up", "signed_up"]
    assert [r["detail"] for r in got["last_denied"]] == ["the pace of sign-ups", "the bank has no reference IBAN of its own"]
    assert set(got["last"][0]) == {"at", "username", "role", "operation", "target", "decision", "detail"}
    assert audit.read(file, now=NOW)["last"] == []


def test_a_missing_file_is_not_readable_and_is_not_created(tmp_path):
    path = tmp_path / "nothing.sqlite3"
    got = audit.read(path)
    assert got["readable"] is False and "no bank database" in got["why"]
    assert not path.exists()
    assert audit.text(got).startswith("Bank audit: not readable")


def test_a_file_that_is_not_a_bank_database_is_not_readable(tmp_path):
    junk = tmp_path / "junk.sqlite3"
    junk.write_text("this is not a database")
    assert audit.read(junk)["readable"] is False
    empty = tmp_path / "empty.sqlite3"
    sqlite3.connect(empty).close()
    empty.touch()
    assert audit.read(empty)["readable"] is False  # no audit table
    assert audit.read(tmp_path)["readable"] is False  # a folder


def test_the_default_file_is_the_one_the_setting_names(file, monkeypatch):
    monkeypatch.setenv("BANK_DB_FILE", str(file))
    assert audit.db_file() == file.resolve() and audit.read(now=NOW)["all"]["lines"] == 16


def test_reading_changes_nothing_and_the_readers_connection_cannot_write(file, monkeypatch):
    before = file.read_bytes()
    opened = []
    real = sqlite3.connect

    def connect(*args, **kwargs):
        opened.append((args, kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(audit.sqlite3, "connect", connect)
    audit.read(file, last=5, now=NOW)
    monkeypatch.undo()
    assert file.read_bytes() == before
    (args, kwargs), = opened
    assert args[0].endswith("?mode=ro") and kwargs.get("uri") is True
    con = real(*args, **kwargs)  # the very connection the reader makes
    try:
        with pytest.raises(sqlite3.OperationalError):
            con.execute("insert into audit values (0,'x','','x','','x','')")
        with pytest.raises(sqlite3.OperationalError):
            con.execute("delete from audit")
    finally:
        con.close()
    assert file.read_bytes() == before


def test_a_strangers_username_is_cut_and_control_characters_are_replaced(tmp_path):
    path = tmp_path / "bank.sqlite3"
    store = Store(str(path), clock=lambda: NOW)
    store.log(HOSTILE, "", "login", "", "denied")
    store.log("a\x1b[2Jb\nc", "", "login", "/" + "p" * 200, "denied", "d" * 200)
    got = audit.read(path, last=2, now=NOW)
    names = [u for u, _ in got["all"]["denied_login_names"]]
    assert HOSTILE[:40] in names and "a?[2Jb?c" in names
    assert all(len(v) <= (80 if k == "detail" else 40) for r in got["last"] for k, v in r.items())
    out = audit.text(got)
    assert "\x1b" not in out and "x" * 41 not in out and HOSTILE not in out


def test_the_command_prints_counts_and_lines_and_says_when_it_cannot_read(file, tmp_path, capsys):
    assert audit.main(["--db", str(file), "--minutes", "100000000", "--last", "2"]) == 0
    out = capsys.readouterr().out
    assert "All time: 16 lines, 9 denied" in out and "denied logins: 4" in out and "mallory 3" in out
    assert "sign-ups: 2 done, 1 refused for the pace" in out and "send_transfer 2" in out
    assert "root change_status on bob x1" in out and "Last 2 lines:" in out
    assert audit.main(["--db", str(tmp_path / "none.sqlite3")]) == 1
    assert "not readable" in capsys.readouterr().out


def test_every_detail_the_door_writes_is_a_sentence_of_the_code():
    """The reader shows `detail` because code writes it. Each `store.log(` call in the bank must give as its
    detail a string literal, nothing at all, the policy's reason, or the chat engine's `how` (which its callers
    give as a literal or as the name `how`, set from literals in `_decide`); any other call fails here."""
    import ast
    from pathlib import Path

    calls = 0
    for source in sorted(Path(audit.__file__).parent.rglob("*.py")):
        for node in ast.walk(ast.parse(source.read_text())):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "log" \
                    and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "store":
                calls += 1
                if len(node.args) < 6:
                    continue
                detail = ast.unparse(node.args[5])
                assert isinstance(node.args[5], ast.Constant) or (source.name, detail) in (
                    ("door.py", "detail or decision.reason"), ("engine.py", "how"),
                    ("door.py", "'safe mode: ' + level")), (source.name, detail)  # level: one of ops.mode.LEVELS (t431)
    assert calls >= 10
    engine = ast.parse((Path(audit.__file__).parent / "chat" / "engine.py").read_text())
    for node in ast.walk(engine):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_log":
            how = node.args[2]
            assert isinstance(how, ast.Constant) or (isinstance(how, ast.Name) and how.id == "how"), ast.unparse(node)
    # `detail or decision.reason` in door._may: the callers that give a detail give a literal
    door = ast.parse((Path(audit.__file__).parent / "door.py").read_text())
    for node in ast.walk(door):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "_may" and len(node.args) > 3:
            assert isinstance(node.args[3], ast.Constant), ast.unparse(node)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "_may":
            assert not node.keywords, ast.unparse(node)


# --- money moves confirmed and admin changes carried out (t445): the "done" lines of the door (t444) ----------

@pytest.fixture
def done_file(tmp_path):
    """A bank restarted with t444: a "done" line after each write the master bank accepted."""
    path = tmp_path / "done.sqlite3"
    clock = [NOW - 3600]
    store = Store(str(path), clock=lambda: clock[0])
    for _ in range(2):  # the policy's yes at the proposal and at the confirmation, then the one line that says done
        store.log("alice", "client_standard", "send_transfer", "alice", "allowed", "acting on the caller's own account")
    store.log("alice", "client_standard", "send_transfer", "alice", "done")
    store.log("carol", "advisor", "schedule_transfer", "alice", "done")
    store.log("root", "admin", "change_limit", "bob", "allowed", "administration on any account")
    store.log("root", "admin", "change_limit", "bob", "done")
    clock[0] = NOW - 60
    for _ in range(2):
        store.log("alice", "client_standard", "pay_invoice", "alice", "allowed", "acting on the caller's own account")
    store.log("alice", "client_standard", "pay_invoice", "alice", "done")  # an uploaded invoice paid: its money line
    store.log("alice", "client_standard", "invoice_paid", "doc-1", "done")  # and the line that was there before
    store.log("root", "admin", "change_limit", "bob", "done")
    store.log("root", "admin", "delete_account", HOSTILE, "done")
    store.log("mallory", "client_standard", "send_transfer", "bob", "denied", "a client may act on their own account only")
    store.log("mallory", "client_standard", "get_balance", "mallory", "done")  # not a money operation: never counted
    return path


def test_the_door_and_the_reader_agree_on_the_names_of_the_money_operations():
    from bank import door

    assert {"send_transfer", "pay_invoice", "schedule_transfer", "modify_scheduled_transfer"} <= set(audit.MONEY)
    assert set(audit.MONEY) - {"cancel_scheduled_transfer"} <= door.WRITES
    assert "invoice_paid" not in audit.MONEY and not set(audit.ADMIN_CHANGES) & set(audit.MONEY)


def test_a_done_money_line_is_counted_once_and_an_allowed_one_is_not(done_file):
    got = audit.read(done_file, minutes=15, now=NOW)
    recent, whole = got["recent"], got["all"]
    assert got["done_lines"] is True
    assert (recent["money_done"], whole["money_done"]) == (1, 3)
    assert whole["money_done_by"] == {"pay_invoice": 1, "schedule_transfer": 1, "send_transfer": 1}
    assert recent["money_done_by"] == {"pay_invoice": 1}
    assert whole["money_allowed"] == {"pay_invoice": 2, "send_transfer": 2}  # the policy's yes, as before
    assert whole["money_done_actors"] == [("alice", "client_standard", 2), ("carol", "advisor", 1)]


def test_an_uploaded_invoice_paid_is_not_counted_twice(done_file):
    whole = audit.read(done_file, now=NOW)["all"]
    assert whole["invoices_paid"] == 1 and whole["money_done"] == 3  # 3, not 4: invoice_paid is shown apart
    assert "invoice_paid" not in whole["money_done_by"]


def test_admin_changes_carried_out_are_the_done_lines_and_allowed_stays_apart(done_file):
    got = audit.read(done_file, minutes=15, now=NOW)
    assert got["all"]["admin_changes"] == [("root", "delete_account", HOSTILE[:40], 1), ("root", "change_limit", "bob", 2)]
    assert got["recent"]["admin_changes"] == [("root", "delete_account", HOSTILE[:40], 1), ("root", "change_limit", "bob", 1)]
    assert got["all"]["admin_done"] == [("root", "change_limit", "bob", 1)]  # "allowed": the policy's yes, unchanged
    out = audit.text(got)
    assert "money moves confirmed (the master bank accepted; one line each): 3  pay_invoice 1" in out
    assert "top actors by confirmed money moves: alice [client_standard] 2, carol [advisor] 1" in out
    assert "admin changes carried out: root delete_account on " in out and "root change_limit on bob x2" in out
    assert audit.NO_DONE not in out and HOSTILE not in out


def test_a_bank_that_writes_no_done_line_gets_the_sentence_and_not_a_zero(file):
    got = audit.read(file, minutes=15, now=NOW)  # the fixture of t429: only invoice_paid and signed_up are "done"
    assert got["done_lines"] is False and got["all"]["money_done"] == 0 and got["all"]["admin_changes"] == []
    out = audit.text(got)
    assert out.count("money moves confirmed (the master bank accepted; one line each): " + audit.NO_DONE) == 2
    assert out.count("admin changes carried out: " + audit.NO_DONE) == 2
    assert "one line each): 0" not in out
    assert "uploaded invoices paid (apart, not added to the money moves): 1" in out


def test_one_done_line_of_any_kind_ends_the_sentence_for_both(tmp_path):
    path = tmp_path / "one.sqlite3"
    Store(str(path), clock=lambda: NOW - 3600).log("root", "admin", "change_status", "bob", "done")
    got = audit.read(path, minutes=15, now=NOW)
    out = audit.text(got)
    assert got["done_lines"] is True and audit.NO_DONE not in out
    assert "one line each): 0" in out and "top actors by confirmed money moves: nobody" in out
