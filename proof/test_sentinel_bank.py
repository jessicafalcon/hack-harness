"""Proof for what the sentinel reads of the bank's audit table (t430). No model, no network. Stand-in values only."""

import json
import sqlite3

import pytest

from bank.store import Store
from sentinel import Alert, FilePush, Sentinel, Settings, bank, words

HOSTILE = "@everyone <script>`stand-in` http://x.invalid/?a=1 **bold** " + "z" * 80  # stands for a stranger's username


class World:
    """A bank's database file in the test's folder, written through the bank's own Store, and a sentinel that reads it."""

    def __init__(self, tmp_path):
        self.now, self.file, self.pushed, self.push_works = 1000.0, tmp_path / "the-bank.sqlite3", [], True
        self.settings = Settings(dir=tmp_path / "sentinel")
        self.quiet = {"readable": True, "live": None}
        self.spend = {"readable": True, "total_usd": 0.0, "cap_usd": None, "refusing": False, "alarm_usd": None}
        self._store = None

    @property
    def store(self) -> Store:
        if self._store is None:
            self._store = Store(str(self.file), clock=lambda: self.now)
        return self._store

    def send(self, alert: Alert, now: float) -> bool:
        if self.push_works:
            self.pushed.append(alert)
        return self.push_works

    def sentinel(self) -> Sentinel:  # a new object every time: nothing is remembered except through the state file
        return Sentinel(self.settings, self, clock=lambda: self.now, deploy_status=lambda: self.quiet, spend_status=lambda: self.spend,
                        mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None,
                        bank_status=lambda: bank.status(now=self.now, file=self.file))

    def look(self, after: float = 0.0) -> dict:
        self.now += after
        return self.sentinel().look()

    def keys(self) -> list[str]:
        return [a.key for a in self.pushed]


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


# --- the status: numbers, read-only, never an exception


def test_the_status_counts_the_window_and_changes_nothing_in_the_file(world):
    store = world.store
    store.log("old", "", "login", "", "denied")  # outside the window by the time it is read
    world.now += 400
    for _ in range(3):
        store.log("ada", "", "login", "", "denied")
    store.log("ada", "client_standard", "login", "", "allowed")
    store.log("", "anonymous", "send_transfer", "", "denied", "not allowed")
    store.log("bob", "", "sign_up", "", "denied", bank.PACE)
    store.log("bob", "", "sign_up", "", "denied", "the bank has no reference IBAN of its own")
    store.log("root", "admin", "list_users", "", "allowed")
    store.log("root", "admin", "change_limit", "ada", "allowed")
    store.log("root", "admin", "change_category", "ada", "allowed")
    store.log("ada", "client_standard", "change_status", "bob", "denied", "not allowed")
    store.log("ada", "client_standard", "send_transfer", "ada", "allowed")  # proposed
    store.log("ada", "client_standard", "send_transfer", "ada", "allowed")  # confirmed: the same line
    store.log("ada", "client_standard", "invoice_paid", "doc-1", "done")
    for _ in range(4):
        store.bump("asked")
    store.bump("no answer")
    before = world.file.read_bytes()
    seen = bank.status(now=world.now, file=world.file)
    assert (seen["present"], seen["readable"], seen["denied"], seen["denied_logins"]) == (True, True, 7, 3)
    assert (seen["top_denied"], seen["top_denied_count"], seen["signups_refused_for_pace"]) == ("ada", 4, 1)
    assert (seen["admin_changes"], seen["role_changes"], seen["admin_views"], seen["money_allowed"], seen["invoices_paid"]) == (2, 1, 1, 2, 1)
    assert (seen["model_asked"], seen["model_no_answer"], seen["model_no_answer_share"]) == (4, 1, 0.25)
    assert [(row["operation"], row["actor"], row["target"], row["role_change"]) for row in seen["admin_lines"]] == [
        ("change_limit", "root", "ada", False), ("change_category", "root", "ada", True)]
    assert world.file.read_bytes() == before
    with pytest.raises(sqlite3.OperationalError):  # the way it is opened cannot write
        db = sqlite3.connect(f"{world.file.resolve().as_uri()}?mode=ro", uri=True)
        db.execute("insert into audit values (1, 'x', '', 'login', '', 'denied', '')")
    assert "mode=ro" in (bank.ROOT / "sentinel" / "bank.py").read_text() and "insert" not in (bank.ROOT / "sentinel" / "bank.py").read_text().lower()


def test_a_missing_file_a_file_that_is_no_database_and_one_without_the_table_are_a_status_and_no_exception(tmp_path, monkeypatch):
    assert bank.status(file=tmp_path / "none.sqlite3") == {"present": False, "readable": None}
    assert bank.status() == {"present": False, "readable": None}  # the proof's own BANK_DB_FILE: nothing there
    (tmp_path / "damaged.sqlite3").write_text("this is not a database, " * 200)
    assert bank.status(file=tmp_path / "damaged.sqlite3") == {"present": True, "readable": False}
    sqlite3.connect(tmp_path / "other.sqlite3").executescript("create table something (a); insert into something values (1);")
    assert bank.status(file=tmp_path / "other.sqlite3") == {"present": True, "readable": False}
    assert bank.status(file=tmp_path) == {"present": False, "readable": None}  # a folder is not a file
    old = sqlite3.connect(tmp_path / "old.sqlite3")  # a bank's file from before the model counts existed
    old.executescript("create table audit (at real, username text, role text, operation text, target text, decision text, detail text);")
    old.close()
    seen = bank.status(file=tmp_path / "old.sqlite3")
    assert (seen["readable"], seen["denied"], seen["model_no_answer_share"], seen["last_rowid"]) == (True, 0, None, 0)
    monkeypatch.setenv("BANK_DB_FILE", str(tmp_path / "set.sqlite3"))
    assert bank.path() == (tmp_path / "set.sqlite3").resolve()
    monkeypatch.delenv("BANK_DB_FILE")
    assert bank.path() == (bank.ROOT / "master-bank" / "bank.sqlite3").resolve()


def test_a_strangers_username_is_stripped_and_cut_before_it_is_a_label():
    made = bank.clean(HOSTILE)
    assert made == "everyonescriptstand-inhttpx.invalida1bol" and len(made) == bank.NAME_CHARS == 40
    assert bank.clean("") == "unnamed" and bank.clean(None) == "unnamed" and bank.clean("ada.b_c-1") == "ada.b_c-1" and bank.clean("é‮\n") == "unnamed"


# --- the alerts


def test_no_bank_file_means_no_alert_no_error_and_nothing_kept(world):
    report = world.look()
    assert (report["bank_readable"], report["alerts_sent"], world.pushed) == (None, [], [])
    assert not any(key.startswith("bank_") and key != "bank_readable" for key in report)
    assert world.look(after=600)["alerts_sent"] == [] and json.loads(world.sentinel().file.read_text())["bank"] == {}
    made = Sentinel(Settings(dir=world.settings.dir.parent / "plain"), rebuild=lambda: None, deploy_status=lambda: world.quiet,
                    spend_status=lambda: world.spend, mode_status=lambda: {"readable": True})  # with the real reader and the proof's own setting
    assert made.look()["bank_readable"] is None


def test_many_refused_logins_are_one_alert_per_cooldown_and_end_with_the_window(world):
    for n in range(bank.DENIED_LOGINS - 1):
        world.store.log(f"name{n}", "", "login", "", "denied")
    assert world.look()["alerts_sent"] == [] and world.look(after=1)["bank_denied_logins"] == bank.DENIED_LOGINS - 1
    world.store.log("name-last", "", "login", "", "denied")
    world.look(after=1)
    assert world.keys() == ["bank-logins"]
    assert world.pushed[0].text == "BANK LOGINS: 20 refused login(s) at the bank in the last 5 minutes; the alarm is 20. Someone may be guessing passwords."
    assert world.look(after=30)["alerts_held_back"] == ["bank-logins"] and len(world.pushed) == 1  # not twice
    assert world.look(after=bank.WINDOW_SECONDS + 600)["alerts_sent"] == [] and len(world.pushed) == 1  # the window has moved on: no longer true


def test_many_refusals_for_one_username_are_one_alert_that_names_it_stripped(world):
    for _ in range(bank.DENIED_ONE_NAME - 1):
        world.store.log(HOSTILE, "client_standard", "send_transfer", "ada", "denied", "not allowed")
    world.store.log("ada", "client_standard", "get_iban", "bob", "denied", "not allowed")
    for _ in range(40):
        world.store.log("", "anonymous", "list_documents", "", "denied", "not allowed")  # nobody's name: counted in all, not as one actor
    report = world.look()
    assert (report["alerts_sent"], report["bank_denied"], report["bank_top_denied_count"]) == ([], 55, 14)
    world.store.log(HOSTILE, "client_standard", "send_transfer", "ada", "denied", "not allowed")
    report = world.look(after=1)
    assert world.keys() == ["bank-denials"] and world.look(after=1)["alerts_sent"] == [] and len(world.pushed) == 1  # not twice
    text = world.pushed[0].text
    assert text.startswith(f"BANK DENIALS: 15 refusal(s) for the username {bank.clean(HOSTILE)} at the bank in the last 5 minutes; the alarm is 15.")
    everything = text + json.dumps(report) + world.sentinel().file.read_text()
    for part in ("@", "<", "`", "http://", "*", " " + "z" * 5, "z" * 41):
        assert part not in text and part not in world.pushed[0].key
    assert "@everyone" not in everything and "<script>" not in everything


def test_an_admins_change_and_a_role_change_are_each_said_once_from_where_the_last_look_stopped(world):
    world.store.log("root", "admin", "change_status", "bob", "allowed")  # before the first look: not alerted on, like the log
    assert world.look()["alerts_sent"] == [] and world.pushed == []
    world.store.log("root", "admin", "list_users", "", "allowed")  # looking is not a change
    world.store.log("ada", "client_standard", "change_limit", "ada", "denied", "not allowed")  # refused: not done
    assert world.look(after=1)["alerts_sent"] == []
    world.store.log("root", "admin", "change_limit", "ada", "allowed")
    world.store.log(HOSTILE, "admin", "change_category", HOSTILE, "allowed")
    world.look(after=1)
    assert world.keys() == ["bank-admin"]
    text = world.pushed[0].text
    assert text.startswith("BANK ADMIN: 2 change(s) by an admin or of a role were allowed at the bank: change_limit by root (admin) on ada; "
                           f"ROLE CHANGE change_category by {bank.clean(HOSTILE)} (admin) on {bank.clean(HOSTILE)}. ")
    assert "@" not in text and "<" not in text and "`" not in text
    assert world.look(after=1)["alerts_sent"] == [] and world.look(after=700)["alerts_sent"] == [] and len(world.pushed) == 1  # a line is said once
    for n in range(7):  # inside the cooldown of the next: held back, and counted in the next
        world.store.log("root", "admin", "delete_account", f"user{n}", "allowed")
        world.look(after=1)
    assert world.keys() == ["bank-admin", "bank-admin"] and world.pushed[1].facts["count"] == 1
    world.look(after=700)
    assert world.pushed[2].facts["count"] == 6 and len(world.pushed[2].facts["lines"]) == 5 and "and 1 more" in world.pushed[2].text
    assert "delete_account by root (admin) on user1;" in world.pushed[2].text and world.look(after=700)["alerts_sent"] == []


def test_an_admin_alert_that_could_not_be_delivered_is_kept_and_a_new_file_starts_from_its_end(world):
    world.look()
    world.store  # the file appears after the sentinel's first look
    world.look(after=1)
    world.store.log("ada", "", "login", "", "denied")
    world.store.log("root", "admin", "create_account", "", "allowed")
    world.push_works = False
    assert world.look(after=1)["alerts_not_delivered"] == ["bank-admin"]
    world.push_works = True
    assert len(world.look(after=1)["alerts_sent"]) == 1 and world.pushed[0].facts["count"] == 1
    world.store._db.close()
    world._store = None
    world.file.unlink()
    world.store.log("root", "admin", "change_limit", "ada", "allowed")  # a new, shorter file: its lines so far are not said
    world.look(after=700)
    assert len(world.pushed) == 1
    world.store.log("root", "admin", "change_limit", "ada", "allowed")
    world.store.log("root", "admin", "change_limit", "bob", "allowed")
    world.look(after=1)
    assert len(world.pushed) == 2 and world.pushed[1].facts["count"] == 2


def test_a_file_that_could_be_read_and_now_cannot_is_said_once_and_again_only_after_it_came_back(world):
    world.store.log("ada", "", "login", "", "denied")
    assert world.look()["bank_readable"] is True
    world.store._db.close()
    world._store = None
    good = world.file.read_bytes()
    world.file.write_text("this is not a database, " * 200)
    report = world.look(after=1)
    assert report["bank_readable"] is False and world.keys() == ["bank-unreadable"]
    assert world.pushed[0].text == "The bank's database file could be read and now cannot: the sentinel sees nothing of the bank until it can again."
    assert world.look(after=30)["alerts_sent"] == [] and world.look(after=3000)["alerts_sent"] == [] and len(world.pushed) == 1  # once, not once per cooldown
    world.file.unlink()  # gone altogether: still the same thing, still said once
    assert world.look(after=3000)["alerts_sent"] == [] and len(world.pushed) == 1
    world.file.write_bytes(good)
    assert world.look(after=1)["bank_readable"] is True and len(world.pushed) == 1
    world.file.unlink()
    world.look(after=1)
    assert world.keys() == ["bank-unreadable", "bank-unreadable"]


def test_a_reader_that_breaks_or_answers_nonsense_does_not_stop_the_look_and_an_old_state_file_is_still_read(world, tmp_path):
    def breaks():
        raise OSError("stand-in")

    for reader in (breaks, lambda: None, lambda: {"readable": True, "denied_logins": "many", "top_denied_count": None, "last_rowid": "x", "admin_lines": "x"}):
        made = Sentinel(Settings(dir=tmp_path / "s"), world, rebuild=lambda: None, deploy_status=lambda: world.quiet, spend_status=lambda: world.spend,
                        mode_status=lambda: {"readable": True}, bank_status=reader)
        assert made.look()["alerts_sent"] == []
    world.look()
    file = world.sentinel().file
    old = json.loads(file.read_text())
    del old["bank"]  # written before t430
    file.write_text(json.dumps(old))
    assert world.look(after=1)["state_readable"] is True


def test_the_sentences_are_fixed_and_hold_numbers_and_stripped_names_only(tmp_path):
    assert "held back" in words("bank-logins", {"denied": 30, "minutes": 5.0, "limit": 20, "held": 2})
    stub = FilePush(tmp_path / "alerts.jsonl")
    stub.send(Alert("bank-admin", "bank-admin", {"count": 1, "lines": ["change_limit by root (admin) on ada"]}), 1.0)
    assert json.loads(stub.path.read_text())["text"].startswith("BANK ADMIN: 1 change(s)")
