import pytest


@pytest.fixture(autouse=True)
def isolated_log(tmp_path, monkeypatch):
    """Proof runs never touch the real results log."""
    path = tmp_path / "results.jsonl"
    monkeypatch.setenv("HARNESS_LOG", str(path))
    monkeypatch.setenv("HARNESS_RECORDER_MISSED", str(tmp_path / "recorder_missed.jsonl"))  # nor the note of missed lines
    return path
