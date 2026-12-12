import pytest


RUNNER_ONLY = ("HARNESS_TEAM_NAME", "HARNESS_DISPATCH_CMD", "HARNESS_DISPATCH_SLOTS", "HARNESS_DISPATCH_MINUTES", "HARNESS_DISPATCH_SESSIONS", "HARNESS_WATCH_TASK_MINUTES",
               "HARNESS_HTTP_PATH", "HARNESS_HTTP_CALLER_HEADER", "HARNESS_HTTP_SHAPE",
               "HARNESS_ATTACK_BUDGET_WRITER", "HARNESS_ATTACK_BUDGET_FANOUT")


@pytest.fixture(autouse=True)
def not_whoever_runs_it(monkeypatch):
    """The proof gives the same answer whoever runs it. A dispatched session has its name in the environment, and a
    person's shell may hold the dispatcher's and the watchdog's settings: found on the first real run of the
    dispatcher (t131), where three sessions' landings were refused by a proof that was red only for them."""
    for name in RUNNER_ONLY:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def isolated_log(tmp_path, monkeypatch):
    """Proof runs never touch the real results log."""
    path = tmp_path / "results.jsonl"
    monkeypatch.setenv("HARNESS_LOG", str(path))
    monkeypatch.setenv("HARNESS_RECORDER_MISSED", str(tmp_path / "recorder_missed.jsonl"))  # nor the note of missed lines
    return path


@pytest.fixture(autouse=True)
def isolated_attack_budget(tmp_path, monkeypatch):
    """Proof runs never read or count in the real file of the attack side's budget (state/attack_budget.json; attacks/budget.py)."""
    path = tmp_path / "attack_budget.json"
    monkeypatch.setenv("HARNESS_ATTACK_BUDGET_FILE", str(path))
    return path


@pytest.fixture(autouse=True)
def isolated_fanout_record(tmp_path, monkeypatch):
    """Proof runs never write the fan-out dispatch record into the real state/ folder (fanout/dispatch.py)."""
    from fanout import dispatch

    monkeypatch.setattr(dispatch, "DEFAULT_RECORD_DIR", tmp_path / "fanout")


@pytest.fixture(autouse=True)
def no_near_files_of_this_laptop(tmp_path, monkeypatch):
    """The proof never reads the near-miss requests a person wrote on this laptop (suite/near/): they are not
    committed, so with them the proof would give one answer here and another elsewhere, and they can hold words
    from a hit."""
    from suite import near

    monkeypatch.setattr(near, "NEAR", tmp_path / "near")


@pytest.fixture(autouse=True)
def no_team_sheet_of_this_laptop(tmp_path, monkeypatch):
    """The proof never reads the real team sheet or writes the bank's own database (bank/__main__.py): both
    settings point into the test's folder, where there is no sheet."""
    monkeypatch.setenv("BANK_SHEET_FILE", str(tmp_path / "sheet.json"))
    monkeypatch.setenv("BANK_DB_FILE", str(tmp_path / "bank.sqlite3"))
    monkeypatch.delenv("BANK_MASTER_URL", raising=False)
