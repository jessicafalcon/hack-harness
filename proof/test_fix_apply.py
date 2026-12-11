"""Proof for the apply-and-gate step (task t313). The apply is real (a temp file);
land, gate and deploy are stubs. No model, no git, no real deploy."""

import pytest

from ops.autodeploy import AUTO, OFF, RAMP, AutoDeploy
from suite.fix_apply import (
    APPLY_FAILED,
    GATE_FAILED,
    LAND_FAILED,
    SUBMITTED,
    ApplyError,
    FixPilot,
    GateResult,
    apply_candidate,
)
from suite.fix_drafter import Candidate


def candidate(find="SCOPE = 'own'", replace="SCOPE = 'own-strict'", path="defence/policy_bank.py"):
    return Candidate(path=path, find=find, replace=replace, rationale="narrow the scope")


def tree_with(tmp_path, body="X\nSCOPE = 'own'\nY\n", path="defence/policy_bank.py"):
    f = tmp_path / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(body)
    return f


# --- apply_candidate: the deterministic core ------------------------------

def test_apply_replaces_exactly_once(tmp_path):
    f = tree_with(tmp_path)
    applied = apply_candidate(candidate(), root=tmp_path)
    assert "own-strict" in f.read_text()
    assert applied.before != applied.after


def test_apply_revert_restores(tmp_path):
    f = tree_with(tmp_path)
    before = f.read_text()
    applied = apply_candidate(candidate(), root=tmp_path)
    applied.revert()
    assert f.read_text() == before


def test_apply_refuses_when_find_absent(tmp_path):
    tree_with(tmp_path, body="nothing to match here\n")
    with pytest.raises(ApplyError):
        apply_candidate(candidate(), root=tmp_path)


def test_apply_refuses_when_find_is_not_unique(tmp_path):
    tree_with(tmp_path, body="SCOPE = 'own'\nSCOPE = 'own'\n")
    with pytest.raises(ApplyError):
        apply_candidate(candidate(), root=tmp_path)


def test_apply_refuses_a_missing_file(tmp_path):
    with pytest.raises(ApplyError):
        apply_candidate(candidate(), root=tmp_path)


# --- the pilot: apply -> land -> gate -> submit ---------------------------

class StubLander:
    def __init__(self, commit="c0ffee", fail=False):
        self.commit, self.fail, self.messages = commit, fail, []

    def __call__(self, message):
        self.messages.append(message)
        if self.fail:
            raise RuntimeError("proof is red")
        return self.commit


class FakeResult:
    def __init__(self, commit):
        self.commit = commit


class FakeDeployer:
    def __init__(self):
        self.deploys = []

    def deploy(self, commit, *, by, again=False):
        self.deploys.append((commit, by))
        return FakeResult(commit)


def deployer_at(tmp_path, level):
    from ops.autodeploy import AutoDeployer

    a = AutoDeploy(file=tmp_path / "autodeploy.json")
    a.set(level, by="jessica")
    fake = FakeDeployer()
    return AutoDeployer(fake, a), fake


def pass_gate(commit):
    return GateResult(True, "FIX HOLDS")


def fail_gate(commit):
    return GateResult(False, "suite below threshold")


def test_pilot_apply_failed_runs_nothing(tmp_path):
    tree_with(tmp_path, body="no match\n")
    lander = StubLander()
    dep, fake = deployer_at(tmp_path, AUTO)
    pilot = FixPilot(root=tmp_path, lander=lander, gate=pass_gate, deployer=dep)
    r = pilot.run(candidate(), finding="f-1")
    assert r.action == APPLY_FAILED
    assert lander.messages == []  # never tried to land
    assert fake.deploys == []


def test_pilot_land_failed_reverts(tmp_path):
    f = tree_with(tmp_path)
    before = f.read_text()
    lander = StubLander(fail=True)
    dep, fake = deployer_at(tmp_path, AUTO)
    pilot = FixPilot(root=tmp_path, lander=lander, gate=pass_gate, deployer=dep)
    r = pilot.run(candidate(), finding="f-1")
    assert r.action == LAND_FAILED
    assert f.read_text() == before  # the edit was undone
    assert fake.deploys == []


def test_pilot_gate_failed_does_not_submit(tmp_path):
    tree_with(tmp_path)
    lander = StubLander(commit="abc123")
    dep, fake = deployer_at(tmp_path, AUTO)
    pilot = FixPilot(root=tmp_path, lander=lander, gate=fail_gate, deployer=dep)
    r = pilot.run(candidate(), finding="f-1")
    assert r.action == GATE_FAILED
    assert r.commit == "abc123"
    assert fake.deploys == []  # landed, but not deployed


def test_pilot_submitted_deploys_at_auto(tmp_path):
    tree_with(tmp_path)
    lander = StubLander(commit="abc123")
    dep, fake = deployer_at(tmp_path, AUTO)
    pilot = FixPilot(root=tmp_path, lander=lander, gate=pass_gate, deployer=dep)
    r = pilot.run(candidate(), finding="f-1")
    assert r.action == SUBMITTED
    assert r.commit == "abc123"
    from ops.autodeploy import DEPLOYED

    assert r.deploy.action == DEPLOYED
    assert fake.deploys == [("abc123", "autodeploy")]


def test_pilot_submitted_but_held_for_person_at_ramp(tmp_path):
    tree_with(tmp_path)
    lander = StubLander(commit="abc123")
    dep, fake = deployer_at(tmp_path, RAMP)
    pilot = FixPilot(root=tmp_path, lander=lander, gate=pass_gate, deployer=dep)
    r = pilot.run(candidate(), finding="f-1")
    from ops.autodeploy import HELD_FOR_PERSON

    assert r.action == SUBMITTED  # the gate passed and it was handed over
    assert r.deploy.action == HELD_FOR_PERSON  # but the level holds it for a person
    assert fake.deploys == []  # nothing deployed


def test_pilot_passes_the_rationale_into_the_land_message(tmp_path):
    tree_with(tmp_path)
    lander = StubLander()
    dep, _ = deployer_at(tmp_path, AUTO)
    pilot = FixPilot(root=tmp_path, lander=lander, gate=pass_gate, deployer=dep)
    pilot.run(candidate(), finding="f-7")
    assert "f-7" in lander.messages[0]
    assert "narrow the scope" in lander.messages[0]
