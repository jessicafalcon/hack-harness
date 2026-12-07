"""Proof for the hook that stops a session before it steps outside its task (task 4.8f): `ops/team_hook.py`."""

import ast
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ops import team_cli, team_git, team_hook
from ops.team_git import Repo

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.team


def git(path, *args):
    out = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A remote, one laptop's main checkout with the ledger started, and ada-1 holding ops/ in her folder."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(origin)], check=True)
    monkeypatch.setenv("HARNESS_TEAM_DIR", str(tmp_path / "tasks"))
    laptop = tmp_path / "laptop"
    subprocess.run(["git", "clone", "--quiet", str(origin), str(laptop)], check=True, capture_output=True)
    git(laptop, "config", "user.name", "laptop")
    git(laptop, "config", "user.email", "laptop@example.invalid")
    for name, text in (("ops/a.py", "0\n"), ("proof/b.py", "0\n"), (".gitignore", "state/\n")):
        (laptop / name).parent.mkdir(exist_ok=True)
        (laptop / name).write_text(text)
    git(laptop, "add", "-A")
    git(laptop, "commit", "--quiet", "-m", "start")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    team_git.init(Repo(laptop), "jessica")
    assert team_cli.main(["open", "--as", "ada-1", "--scope", "ops/"], cwd=laptop) == 0
    monkeypatch.setattr(team_hook, "ROOT", laptop)  # the hook asks "is this my repo?" of the folder it lives in
    return laptop, tmp_path / "tasks" / "ada-1", tmp_path


# --- edits


def test_an_edit_inside_the_scope_passes_and_one_outside_it_is_refused_with_the_task_named(world):
    laptop, folder, tmp = world
    assert team_hook.judge_edit(str(folder / "ops/a.py"), str(folder)) is None
    assert team_hook.judge_edit(str(folder / "ops/deep/new/file.py"), str(folder)) is None  # a file and folders that do not exist yet
    assert team_hook.judge_edit("ops/a.py", str(folder)) is None  # a path given relative to where the session is
    refusal = team_hook.judge_edit(str(folder / "proof/b.py"), str(laptop))
    assert "proof/b.py is outside the scope of t1 (ops/)" in refusal and "release" in refusal


def test_an_edit_in_the_main_checkout_or_in_a_folder_without_a_task_is_refused(world, capsys):
    laptop, folder, tmp = world
    refusal = team_hook.judge_edit(str(laptop / "ops/a.py"), str(laptop))
    assert "main checkout" in refusal and "ops.team open" in refusal
    assert team_cli.main(["release"], cwd=folder) == 0
    assert "holds no open task" in team_hook.judge_edit(str(folder / "ops/a.py"), str(folder))


def test_ignored_files_other_repositories_and_everything_outside_are_left_alone(world):
    laptop, folder, tmp = world
    assert team_hook.judge_edit(str(laptop / "state/mode.json"), str(laptop)) is None  # ignored by Git: not a landing
    assert team_hook.judge_edit(str(tmp / "notes.txt"), str(laptop)) is None
    other = tmp / "other"
    subprocess.run(["git", "init", "--quiet", str(other)], check=True)
    assert team_hook.judge_edit(str(other / "x.py"), str(other)) is None


def test_a_folder_opened_before_the_scope_was_kept_is_told_to_resume_and_resume_adds_it(world, capsys):
    laptop, folder, tmp = world
    marker = team_cli._marker(folder)
    assert json.loads(marker.read_text())["scope"] == ["ops/"]  # open keeps the scope beside the task
    old = {k: v for k, v in json.loads(marker.read_text()).items() if k != "scope"}
    marker.write_text(json.dumps(old))
    assert "resume --as ada-1" in team_hook.judge_edit(str(folder / "ops/a.py"), str(folder))
    assert team_cli.main(["resume", "--as", "ada-1"], cwd=laptop) == 0
    assert team_hook.judge_edit(str(folder / "ops/a.py"), str(folder)) is None


# --- shell commands


def test_a_push_from_the_repo_is_refused_wherever_it_is_run_from(world):
    laptop, folder, tmp = world
    for command, cwd in (
        ("git push origin main", laptop),
        ("git push", folder),
        ("uv run pytest -q && git -c credential.helper= push origin HEAD:main", laptop),
        (f"cd {laptop} && git push", tmp),
        (f"git -C {folder} push origin HEAD:main", tmp),
    ):
        refusal = team_hook.judge_shell(command, str(cwd))
        assert refusal and "resync" in refusal and "ops.team land" in refusal, command


def test_a_commit_is_refused_in_the_main_checkout_and_allowed_in_a_task_folder(world):
    laptop, folder, tmp = world
    assert "main checkout cannot land" in team_hook.judge_shell("git add -A && git commit -m x", str(laptop))
    assert team_hook.judge_shell("git commit -am x", str(folder)) is None
    assert team_hook.judge_shell(f"cd {folder} && git commit -m x", str(laptop)) is None
    assert team_hook.judge_shell(f"git -C '{folder}' commit -m x", str(laptop)) is None


def test_other_commands_and_other_places_are_left_alone(world):
    laptop, folder, tmp = world
    for command in ("git pull --ff-only", "git status", "git log --oneline -3", "uv run pytest", "uv run python -m ops.team land -m 'pushes for me'", "git stash push"):
        assert team_hook.judge_shell(command, str(laptop)) is None, command
    assert team_hook.judge_shell("git push origin main", str(tmp)) is None  # not in the repo at all


# --- as the hook is run


def said(monkeypatch, capsys, event) -> dict | None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    team_hook.main()
    out = capsys.readouterr().out
    return json.loads(out)["hookSpecificOutput"] if out.strip() else None


def test_a_refusal_is_the_deny_answer_a_hook_gives_and_anything_else_is_silence(world, monkeypatch, capsys):
    laptop, folder, tmp = world
    for event in (
        {"tool_name": "Edit", "tool_input": {"file_path": str(folder / "proof/b.py")}, "cwd": str(laptop)},
        {"tool_name": "Write", "tool_input": {"file_path": str(laptop / "ops/a.py")}, "cwd": str(laptop)},
        {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": str(laptop / "ops/n.ipynb")}, "cwd": str(laptop)},
        {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(laptop)},
    ):
        answer = said(monkeypatch, capsys, event)
        assert answer["hookEventName"] == "PreToolUse" and answer["permissionDecision"] == "deny" and answer["permissionDecisionReason"], event
    for event in (
        {"tool_name": "Edit", "tool_input": {"file_path": str(folder / "ops/a.py")}, "cwd": str(laptop)},
        {"tool_name": "Read", "tool_input": {"file_path": str(laptop / "ops/a.py")}, "cwd": str(laptop)},
        {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": str(laptop)},
        {"tool_name": "Edit", "tool_input": {}},
        {},
    ):
        assert said(monkeypatch, capsys, event) is None, event


@pytest.mark.parametrize("stdin", ["", "not json", "[1, 2]", '{"tool_name": "Edit", "tool_input": "oops"}'])
def test_a_broken_hook_never_stops_work(stdin):
    done = subprocess.run([sys.executable, str(ROOT / "ops" / "team_hook.py")], input=stdin, capture_output=True, text=True)
    assert done.returncode == 0 and done.stdout == ""


def test_the_settings_run_the_hook_before_edits_and_shell_commands():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]["PreToolUse"]
    assert hooks[0]["matcher"] == "Edit|Write|NotebookEdit|Bash" and 'ops/team_hook.py"' in hooks[0]["hooks"][0]["command"]
    assert set(team_hook.EDITS) | {"Bash"} == set(hooks[0]["matcher"].split("|"))


def test_the_hook_needs_only_the_standard_library_and_the_rules():
    """It is run with the system's Python, outside the project's environment."""
    tree = ast.parse((ROOT / "ops" / "team_hook.py").read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names |= {f"{node.module}.{a.name}" if node.module == "ops" else node.module.split(".")[0] for a in node.names}
    assert names == {"__future__", "json", "re", "subprocess", "sys", "pathlib", "ops.team"}
