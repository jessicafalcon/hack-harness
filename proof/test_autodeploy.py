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


# --- the executor ----------------------------------------------------------

from dataclasses import dataclass

from ops.autodeploy import (
    DEBOUNCED,
    DEPLOYED,
    GATE_FAILED,
    HELD_FOR_PERSON,
    NOTHING_PENDING,
    AutoDeployer,
)


class ExecClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@dataclass
class FakeResult:
    commit: str


class FakeDeployer:
    """Records deploys; no git, no process."""

    def __init__(self):
        self.deploys = []

    def deploy(self, commit, *, by, again=False):
        self.deploys.append((commit, by))
        return FakeResult(commit)


def exec_at(tmp_path, level, **kw):
    a = ad(tmp_path)
    a.set(level, by="jessica")
    dep = FakeDeployer()
    clock = ExecClock()
    return AutoDeployer(dep, a, clock=clock, **kw), dep, clock


def test_executor_gate_fail_deploys_nothing(tmp_path):
    ex, dep, _ = exec_at(tmp_path, AUTO)
    out = ex.submit("abc123", finding="f-1", gate_passed=False)
    assert out.action == GATE_FAILED
    assert dep.deploys == []


def test_executor_holds_when_not_auto(tmp_path):
    for level in (OFF, RAMP):
        ex, dep, _ = exec_at(tmp_path, level)
        out = ex.submit("abc123", finding="f-1", gate_passed=True)
        assert out.action == HELD_FOR_PERSON, level
        assert dep.deploys == []


def test_executor_deploys_at_auto(tmp_path):
    ex, dep, _ = exec_at(tmp_path, AUTO)
    out = ex.submit("abc123", finding="f-1", gate_passed=True)
    assert out.action == DEPLOYED
    assert out.commit == "abc123" and out.findings == ("f-1",)
    assert dep.deploys == [("abc123", "autodeploy")]


def test_executor_coalesces_a_burst_into_one_deploy_of_the_newest(tmp_path):
    ex, dep, clock = exec_at(tmp_path, AUTO, min_gap_seconds=100)
    assert ex.submit("c1", finding="f-1", gate_passed=True).action == DEPLOYED
    assert ex.submit("c2", finding="f-2", gate_passed=True).action == DEBOUNCED
    out = ex.submit("c3", finding="f-3", gate_passed=True)
    assert out.action == DEBOUNCED and out.commit == "c3"
    clock.now += 100.1
    flushed = ex.flush()
    assert flushed.action == DEPLOYED
    assert flushed.commit == "c3"  # the newest commit (the tip carries the earlier fixes)
    assert set(flushed.findings) == {"f-2", "f-3"}  # every fix queued since the last deploy
    assert dep.deploys == [("c1", "autodeploy"), ("c3", "autodeploy")]  # not c2


def test_executor_rate_limit(tmp_path):
    ex, dep, clock = exec_at(tmp_path, AUTO, max_per_minute=1)
    assert ex.submit("c1", gate_passed=True).action == DEPLOYED
    out = ex.submit("c2", gate_passed=True)
    assert out.action == DEBOUNCED and out.reason == "deploy rate limit reached"
    assert out.retry_after > 0
    clock.now += 61
    assert ex.flush().action == DEPLOYED
    assert [c for c, _ in dep.deploys] == ["c1", "c2"]


def test_executor_flush_with_nothing_pending(tmp_path):
    ex, dep, _ = exec_at(tmp_path, AUTO)
    assert ex.flush().action == NOTHING_PENDING
    assert dep.deploys == []


def test_executor_flush_held_if_level_dropped_to_off(tmp_path):
    a = ad(tmp_path)
    a.set(AUTO, by="jessica")
    dep, clock = FakeDeployer(), ExecClock()
    ex = AutoDeployer(dep, a, clock=clock, min_gap_seconds=100)
    assert ex.submit("c1", finding="f-1", gate_passed=True).action == DEPLOYED
    assert ex.submit("c2", finding="f-2", gate_passed=True).action == DEBOUNCED
    a.set(OFF, by="jessica")  # a person pulled the switch mid-burst
    out = ex.flush()
    assert out.action == HELD_FOR_PERSON
    assert [c for c, _ in dep.deploys] == ["c1"]  # c2 not auto-deployed after the drop


def test_executor_needs_a_commit(tmp_path):
    ex, _, _ = exec_at(tmp_path, AUTO)
    with pytest.raises(ValueError):
        ex.submit("   ", gate_passed=True)
