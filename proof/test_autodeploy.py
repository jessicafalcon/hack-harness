"""Proof for the deploy-autonomy level (task t301). No model, no network.

The switch fails closed to `off` (a person deploys), so landing it changes nothing
until a person sets a level above `off`, and a session cannot set it.
"""

import json

import pytest

from ops.autodeploy import AUTO, OFF, RAMP, AutoDeploy


def ad(tmp_path):
    return AutoDeploy(file=tmp_path / "autodeploy.json")


def test_missing_file_is_off(tmp_path):
    a = ad(tmp_path)
    assert a.level() == OFF
    assert a.may_autodeploy() is False
    assert a.needs_human_deploy() is True


def test_set_and_read_each_level(tmp_path):
    a = ad(tmp_path)
    for level in (RAMP, AUTO, OFF):
        a.set(level, by="jessica")
        assert a.level() == level
    a.set(AUTO, by="jessica")
    assert a.may_autodeploy() is True
    assert a.needs_human_deploy() is False
    a.set(RAMP, by="jessica")
    assert a.may_autodeploy() is False
    assert a.needs_human_deploy() is True


def test_a_damaged_file_fails_closed_to_off(tmp_path):
    a = ad(tmp_path)
    a.set(AUTO, by="jessica")
    a.file.write_text("{ not json")
    assert a.read() is None
    assert a.level() == OFF  # fail closed, never fail open to auto
    assert a.may_autodeploy() is False


def test_a_file_with_an_unknown_level_fails_closed(tmp_path):
    a = ad(tmp_path)
    a.file.write_text(json.dumps({"level": "yolo", "by": "x", "time": 1.0, "history": []}))
    assert a.read() is None
    assert a.level() == OFF


def test_an_unknown_level_is_refused(tmp_path):
    a = ad(tmp_path)
    with pytest.raises(ValueError):
        a.set("sometimes", by="jessica")


def test_who_set_it_is_required(tmp_path):
    a = ad(tmp_path)
    with pytest.raises(ValueError):
        a.set(AUTO, by="  ")


def test_history_keeps_past_changes(tmp_path):
    a = ad(tmp_path)
    a.set(RAMP, by="jessica")
    a.set(AUTO, by="sofia")
    state = a.read()
    assert state["by"] == "sofia" and state["level"] == AUTO
    assert any(h["level"] == RAMP for h in state["history"])


def test_status_reports_the_level_and_autodeploy(tmp_path):
    a = ad(tmp_path)
    a.set(RAMP, by="jessica")
    s = a.status()
    assert s["level"] == RAMP and s["readable"] is True and s["may_autodeploy"] is False
    assert s["set_by"] == "jessica"


def test_cli_set_is_refused_without_a_terminal(tmp_path, monkeypatch, capsys):
    from ops import autodeploy

    monkeypatch.setenv("HARNESS_AUTODEPLOY_FILE", str(tmp_path / "a.json"))
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)
    rc = autodeploy.main(["set", "auto", "--by", "jessica"])
    assert rc == 1
    assert "person in their own terminal" in capsys.readouterr().out
    # And nothing was written: still off.
    assert AutoDeploy(file=tmp_path / "a.json").level() == OFF


def test_cli_status_reads_without_a_terminal(tmp_path, monkeypatch, capsys):
    from ops import autodeploy

    monkeypatch.setenv("HARNESS_AUTODEPLOY_FILE", str(tmp_path / "a.json"))
    rc = autodeploy.main([])
    assert rc == 0
    assert "level: off" in capsys.readouterr().out
