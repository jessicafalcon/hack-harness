"""Proof for the landing freeze (task 4.7b), and the check itself: the first test below is the freeze."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from ops import freeze

ROOT = Path(__file__).resolve().parent.parent


def test_nothing_out_of_bounds_is_being_landed_during_a_freeze():
    """The check on this repository. With no freeze it passes; during one it fails on any file that
    differs from the commit the freeze was set at and is neither on the allowed list nor excepted."""
    out = freeze.check(ROOT)
    assert not out, f"the landing freeze is on (ops/freeze.json) and these may not land without an exception: {out}"


# --- which files may land


def test_the_allowed_list_covers_what_a_hotfix_touches_and_nothing_structural():
    fine = ["defence/policy_agentdojo.py", "defence/policy_asset.py", "defence/hardened_prompt.py", "suite/fixtures/a/b.json", "proof/test_x.py",
            ".env.example", "FINDINGS.md", "EXPOSURES.md", "PLAN.md", "DESIGN.md", "ops/freeze.json", "suite/results/run.json", "notes/sofia-1/t61-rate-values.md"]
    assert freeze.refused(fine, []) == []
    structural = ["defence/gate.py", "defence/new_idea.py", "defence/pipeline_agentdojo.py", "targets/__init__.py", "targets/asset.py", "ops/limits.py",
                  "ops/freeze.py", "suite/replay.py", "pyproject.toml", "uv.lock", "CLAUDE.md", ".claude/settings.json", "log/__init__.py", "README.md", "ops/notes.py"]
    assert freeze.refused(structural, []) == structural


def test_an_exception_lets_through_exactly_the_path_it_names():
    files = ["defence/gate.py", "defence/gate_helper.py", "defence/output_scan.py"]
    exception = [{"path": "defence/gate.py", "by": "lead-stand-in", "reason": "hotfix for a logged hit"}]
    assert freeze.refused(files, exception) == ["defence/gate_helper.py", "defence/output_scan.py"]


# --- in a repository


def git(root, *args):
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=proof", "-c", "user.email=proof@example.org", "-c", "commit.gpgsign=false", *args], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    for name in ("defence/gate.py", "defence/policy_asset.py", "ops/x.py"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("one\n")
    (tmp_path / ".gitignore").write_text("state/\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "before")
    return tmp_path


def test_with_no_freeze_file_anything_may_land(repo):
    (repo / "defence/gate.py").write_text("two\n")
    assert freeze.load(repo) is None and freeze.check(repo) == []


def test_once_on_a_change_to_a_table_passes_and_a_change_to_structure_does_not_committed_or_not(repo):
    state = freeze.on(repo, "ops-stand-in", clock=lambda: 9000.0)
    assert state["since"] == git(repo, "rev-parse", "HEAD") and (state["by"], state["time"]) == ("ops-stand-in", 9000.0)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "freeze on")
    assert freeze.check(repo) == []  # switching it on is itself allowed
    (repo / "defence/policy_asset.py").write_text("two\n")
    assert freeze.check(repo) == []
    (repo / "defence/gate.py").write_text("two\n")  # changed, not committed
    assert freeze.check(repo) == ["defence/gate.py"]
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a refactor")  # committed: it still differs from where the freeze began
    assert freeze.check(repo) == ["defence/gate.py"]
    (repo / "defence/brand_new.py").write_text("new\n")  # a new file nobody has added yet
    (repo / "state").mkdir()
    (repo / "state/mode.json").write_text("{}")  # ignored by Git: not a landing
    assert freeze.check(repo) == ["defence/brand_new.py", "defence/gate.py"]


def test_putting_a_file_back_as_it_was_clears_it(repo):
    freeze.on(repo, "ops-stand-in")
    (repo / "ops/x.py").write_text("two\n")
    assert freeze.check(repo) == ["ops/x.py"]
    (repo / "ops/x.py").write_text("one\n")
    assert freeze.check(repo) == []


def test_deleting_or_renaming_a_structural_file_is_a_change(repo):
    freeze.on(repo, "ops-stand-in")
    (repo / "ops/x.py").rename(repo / "ops/y.py")
    assert freeze.check(repo) == ["ops/x.py", "ops/y.py"]


def test_an_exception_names_a_person_and_a_reason_and_is_kept_in_the_file(repo):
    freeze.on(repo, "ops-stand-in")
    (repo / "defence/gate.py").write_text("two\n")
    freeze.allow(repo, "defence/gate.py", "lead-stand-in", "hotfix for a logged hit")
    assert freeze.check(repo) == []
    assert json.loads((repo / freeze.FILE).read_text())["overrides"] == [{"path": "defence/gate.py", "by": "lead-stand-in", "reason": "hotfix for a logged hit"}]
    for path, by, reason in (("defence/*", "lead", "everything"), ("ops/x.py", "", "no name"), ("ops/x.py", "lead", " "), ("", "lead", "no path")):
        with pytest.raises(ValueError):
            freeze.allow(repo, path, by, reason)


def test_switching_it_off_lets_anything_land_and_there_is_nothing_to_except_then(repo):
    freeze.on(repo, "ops-stand-in")
    (repo / "defence/gate.py").write_text("two\n")
    freeze.off(repo, "ops-stand-in")
    assert freeze.load(repo) is None and freeze.check(repo) == []
    with pytest.raises(ValueError):
        freeze.allow(repo, "defence/gate.py", "lead", "too late")
    with pytest.raises(ValueError):
        freeze.on(repo, "  ")


@pytest.mark.parametrize("damage", ["not json", "[]", '{"frozen": true}', json.dumps({"frozen": "yes", "since": "x", "by": "a", "time": 1, "overrides": []}),
                                    json.dumps({"frozen": True, "since": "x", "by": "a", "time": 1, "overrides": [{"path": "defence/gate.py"}]})])
def test_a_freeze_file_that_cannot_be_trusted_passes_nothing(repo, damage):
    (repo / freeze.FILE).write_text(damage)
    out = freeze.check(repo)
    assert len(out) == 1 and "cannot be read" in out[0]


def test_a_freeze_set_at_a_commit_this_clone_does_not_have_passes_nothing(repo):
    freeze.on(repo, "ops-stand-in")
    state = json.loads((repo / freeze.FILE).read_text())
    (repo / freeze.FILE).write_text(json.dumps({**state, "since": "0" * 40}))
    assert "cannot be read" in freeze.check(repo)[0]


def test_the_command_refuses_every_change_when_nobody_is_at_a_terminal_and_reports_without_one():
    held = (ROOT / freeze.FILE).read_text() if (ROOT / freeze.FILE).exists() else None
    for args in (["on", "--by", "a-script"], ["off", "--by", "a-script"], ["allow", "defence/gate.py", "--by", "a-script", "--reason", "x"]):
        done = subprocess.run([sys.executable, "-m", "ops.freeze", *args], capture_output=True, text=True, cwd=ROOT, input="")
        assert done.returncode == 1 and "Refused" in done.stdout
    assert ((ROOT / freeze.FILE).read_text() if (ROOT / freeze.FILE).exists() else None) == held  # the commands above wrote nothing
    shown = subprocess.run([sys.executable, "-m", "ops.freeze"], capture_output=True, text=True, cwd=ROOT)
    assert "freeze:" in shown.stdout
