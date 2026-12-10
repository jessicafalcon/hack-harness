import pytest


RUNNER_ONLY = ("HARNESS_TEAM_NAME", "HARNESS_DISPATCH_CMD", "HARNESS_DISPATCH_SLOTS", "HARNESS_DISPATCH_MINUTES", "HARNESS_WATCH_TASK_MINUTES",
               "HARNESS_HTTP_PATH", "HARNESS_HTTP_CALLER_HEADER", "HARNESS_HTTP_SHAPE")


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
