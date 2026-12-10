"""Proof for the command an agent uses to share the repo (task 4.8c): `ops/team_cli.py`.

Throwaway repositories again: a bare one as the remote, a clone per laptop, and the folders the
command makes beside them. The proof a landing runs is replaced here by a function, so these
tests say what the command does around the proof; `proof_command` is tested for what it would run.
"""

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ops import team_cli, team_git
from ops.team_git import Repo

ROOT = Path(__file__).resolve().parent.parent


def git(path, *args):
    out = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def passes(folder, changed):
    return True


@pytest.fixture
def world(tmp_path, monkeypatch):
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(origin)], check=True)
    monkeypatch.setenv("HARNESS_TEAM_DIR", str(tmp_path / "tasks"))

    def clone(name):
        path = tmp_path / name
        subprocess.run(["git", "clone", "--quiet", str(origin), str(path)], check=True, capture_output=True)
        git(path, "config", "user.name", name)
        git(path, "config", "user.email", f"{name}@example.invalid")
        return path

    seed = clone("seed")
    for name in ("ops/a.py", "proof/b.py"):
        (seed / name).parent.mkdir(exist_ok=True)
        (seed / name).write_text("line one\nline two\n")
    git(seed, "add", "-A")
    git(seed, "commit", "--quiet", "-m", "start")
    git(seed, "push", "--quiet", "origin", "HEAD:main")
    laptop = clone("laptop")
    team_git.init(Repo(laptop), "jessica")
    return origin, laptop, tmp_path / "tasks"


def run(capsys, argv, cwd, proof=passes):
    code = team_cli.main(argv, cwd=cwd, proof=proof)
    return code, capsys.readouterr().out


def opened(capsys, laptop, name="ada-1", scope=("ops/",)):
    code, out = run(capsys, ["open", "--as", name, "--scope", *scope], laptop)
    assert code == 0, out
    return Path(out.strip().splitlines()[-1].removeprefix("Work in: "))


pytestmark = pytest.mark.team


# --- open


def test_open_claims_the_scope_and_gives_the_session_a_folder_of_its_own_at_the_head(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    assert folder == tasks / "ada-1" and (folder / "ops/a.py").exists()
    assert git(folder, "rev-parse", "HEAD") == git(origin, "rev-parse", "main")
    assert git(laptop, "status", "--porcelain") == ""  # the main checkout is untouched
    code, out = run(capsys, ["status"], laptop)
    assert code == 0 and "t1  ada-1  ops/" in out


def test_a_session_holds_one_task_and_an_overlapping_scope_is_refused_to_another(world, capsys):
    origin, laptop, tasks = world
    opened(capsys, laptop)
    code, out = run(capsys, ["open", "--as", "ada-1", "--scope", "proof/"], laptop)
    assert code == 1 and "already holds t1" in out
    code, out = run(capsys, ["open", "--as", "ada-2", "--scope", "ops/a.py"], laptop)
    assert code == 1 and "overlaps" in out and not (tasks / "ada-2").exists()
    assert opened(capsys, laptop, "ada-2", ("proof/",)) == tasks / "ada-2"


@pytest.mark.parametrize("name", ["", "Ada", "a", "ada 1", "../x", "ada_1"])
def test_a_session_needs_a_plain_name(world, capsys, name):
    origin, laptop, tasks = world
    code, out = run(capsys, ["open", "--as", name, "--scope", "ops/"], laptop)
    assert code == 1 and "--as" in out and not tasks.exists()


# --- land


def test_land_makes_one_commit_of_everything_in_the_folder_proves_it_there_and_moves_main(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    start = git(origin, "rev-parse", "main")
    (folder / "ops/a.py").write_text("changed\n")
    (folder / "ops/new.py").write_text("new\n")
    git(folder, "add", "-A")
    git(folder, "commit", "--quiet", "-m", "a first commit of the agent's own")
    (folder / "ops/a.py").write_text("changed again\n")  # and something not committed at all
    seen = []

    def proof(where, changed):
        seen.append((where, sorted(changed), (where / "ops/a.py").read_text()))
        return True

    code, out = run(capsys, ["land", "-m", "change a, add new"], folder / "ops", proof)
    assert code == 0 and "t1 landed as position 1" in out, out
    head = git(origin, "rev-parse", "main")
    assert git(origin, "rev-parse", "main~1") == start and git(origin, "show", "main:ops/a.py") == "changed again"
    assert git(origin, "log", "-1", "--format=%s%n%an", "main").splitlines() == ["change a, add new", "ada-1"]
    assert seen == [(folder, ["ops/a.py", "ops/new.py"], "changed again\n")]  # proved once, on what landed
    assert git(folder, "rev-parse", "HEAD") == head and team_cli._read_marker(folder) is None
    code, out = run(capsys, ["land", "-m", "again"], folder)
    assert code == 1 and "not a folder with a task" in out


def test_land_is_refused_outside_the_scope_on_a_red_proof_and_without_a_message(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    start = git(origin, "rev-parse", "main")
    (folder / "ops/a.py").write_text("changed\n")
    code, out = run(capsys, ["land"], folder)
    assert code == 1 and "say what the change does" in out
    code, out = run(capsys, ["land", "-m", "x"], folder, lambda where, changed: False)
    assert code == 1 and "proof is red" in out
    (folder / "proof/b.py").write_text("not mine\n")
    asked = []
    code, out = run(capsys, ["land", "-m", "x"], folder, lambda where, changed: asked.append(1) or True)
    assert code == 1 and "outside the scope" in out and "proof/b.py" in out and asked == []
    assert git(origin, "rev-parse", "main") == start


def test_when_the_line_moved_land_replays_and_proves_the_two_changes_together(world, capsys):
    origin, laptop, tasks = world
    hers, his = opened(capsys, laptop, "ada-1", ("ops/",)), opened(capsys, laptop, "bob-1", ("proof/",))
    (hers / "ops/a.py").write_text("hers\n")
    (his / "proof/b.py").write_text("his\n")
    assert run(capsys, ["land", "-m", "hers"], hers)[0] == 0
    together = []

    def proof(where, changed):
        together.append(((where / "ops/a.py").read_text(), (where / "proof/b.py").read_text(), changed))
        return True

    code, out = run(capsys, ["land", "-m", "his"], his, proof)
    assert code == 0 and "position 2" in out, out
    assert together == [("hers\n", "his\n", ["proof/b.py"])]  # proved with her change underneath, and only his counted as changed
    assert git(origin, "show", "main:ops/a.py") == "hers" and git(origin, "show", "main:proof/b.py") == "his"


def test_someone_landing_during_the_proof_makes_land_start_again(world, capsys):
    origin, laptop, tasks = world
    hers, his = opened(capsys, laptop, "ada-1", ("ops/",)), opened(capsys, laptop, "bob-1", ("proof/",))
    (hers / "ops/a.py").write_text("hers\n")
    (his / "proof/b.py").write_text("his\n")
    runs = []

    def proof(where, changed):
        runs.append((where / "ops/a.py").read_text())
        if len(runs) == 1:  # she lands while his proof is running
            assert team_cli.main(["land", "-m", "hers"], cwd=hers, proof=passes) == 0
        return True

    code, out = run(capsys, ["land", "-m", "his"], his, proof)
    assert code == 0, out
    assert runs == ["line one\nline two\n", "hers\n"]  # the second proof saw her change
    assert git(origin, "show", "main:ops/a.py") == "hers" and git(origin, "show", "main:proof/b.py") == "his"


def test_a_folder_that_changed_while_the_proof_ran_is_not_landed(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    start = git(origin, "rev-parse", "main")
    (folder / "ops/a.py").write_text("proved\n")

    def proof(where, changed):
        (where / "ops/a.py").write_text("slipped in after\n")
        return True

    code, out = run(capsys, ["land", "-m", "x"], folder, proof)
    assert code == 1 and "changed while the proof ran" in out and git(origin, "rev-parse", "main") == start


def test_a_conflict_with_a_commit_from_outside_the_rules_is_refused_and_names_the_file(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    (folder / "ops/a.py").write_text("mine\nline two\n")
    (laptop / "ops/a.py").write_text("theirs\nline two\n")
    git(laptop, "commit", "--quiet", "-am", "straight to main")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    code, out = run(capsys, ["land", "-m", "x"], folder)
    assert code == 1 and "without the rules" in out
    team_git.resync(Repo(laptop), "jessica")
    code, out = run(capsys, ["land", "-m", "x"], folder)
    assert code == 1 and "ops/a.py" in out and "a person must look" in out


# --- release, and coming back after a crash


def test_release_frees_the_scope_and_leaves_the_files(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    (folder / "ops/a.py").write_text("unfinished\n")
    code, out = run(capsys, ["release"], folder)
    assert code == 0 and "t1 released" in out and (folder / "ops/a.py").read_text() == "unfinished\n"
    code, out = run(capsys, ["open", "--as", "ada-1", "--scope", "ops/"], laptop)
    assert code == 1 and "never landed" in out  # her folder is not wiped for her
    assert opened(capsys, laptop, "bob-1", ("ops/",)).name == "bob-1"


def test_resume_gives_the_folder_back_as_it_was_or_a_fresh_one_if_it_is_gone(world, capsys):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    (folder / "ops/a.py").write_text("half done\n")
    code, out = run(capsys, ["resume", "--as", "ada-1"], laptop)
    assert code == 0 and "as you left it" in out and (folder / "ops/a.py").read_text() == "half done\n"
    shutil.rmtree(folder)  # the crash took the folder
    code, out = run(capsys, ["resume", "--as", "ada-1"], laptop)
    assert code == 0 and "its work was lost" in out and (folder / "ops/a.py").read_text() == "line one\nline two\n"
    (folder / "ops/a.py").write_text("done\n")
    assert run(capsys, ["land", "-m", "after the crash"], folder)[0] == 0
    assert git(origin, "show", "main:ops/a.py") == "done"
    code, out = run(capsys, ["resume", "--as", "ada-1"], laptop)
    assert code == 1 and "holds no open task" in out


# --- a person's commands


@pytest.mark.parametrize("argv", [["init", "--by", "x"], ["take-over", "t1", "--by", "x"], ["resync", "--by", "x"], ["approve", "t1", "--by", "x"],
                                  ["halt", "ada-1", "--by", "x"], ["unhalt", "ada-1", "--by", "x"], ["halt", "all", "--by", "x"]])
def test_starting_taking_over_and_resync_are_refused_when_nobody_is_at_a_terminal(world, capsys, argv):
    origin, laptop, tasks = world
    opened(capsys, laptop)
    before = git(origin, "rev-parse", "team")
    code, out = run(capsys, argv, laptop)
    assert code == 1 and "a person in their own terminal" in out and git(origin, "rev-parse", "team") == before


def test_the_command_runs_as_python_m_ops_team(world):
    origin, laptop, tasks = world
    out = subprocess.run([sys.executable, "-m", "ops.team", "status"], cwd=laptop, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}, capture_output=True, text=True)
    assert out.returncode == 0 and "no open task" in out.stdout, out.stderr


def test_land_waits_for_the_owner_publishes_the_work_and_lands_after_their_yes(world, capsys, monkeypatch):
    origin, laptop, tasks = world
    (laptop / "ops/team_owners.json").write_text(json.dumps({"owners": {"proof/": "jessica"}}))
    git(laptop, "add", "-A")
    git(laptop, "commit", "--quiet", "-m", "owners")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    team_git.resync(Repo(laptop), "jessica")
    folder = opened(capsys, laptop, "sofia-1", ("proof/",))
    (folder / "proof/b.py").write_text("hers\n")
    start = git(origin, "rev-parse", "main")
    code, out = run(capsys, ["land", "-m", "x"], folder, lambda where, changed: False)
    assert code == 1 and "proof is red" in out  # an owner is never asked to look at work that fails
    code, out = run(capsys, ["land", "-m", "change b"], folder)
    assert code == 1 and "waiting for approval" in out and "approve t2 --by jessica" in out, out
    assert git(origin, "rev-parse", "main") == start and git(origin, "rev-parse", "refs/heads/review/t2")
    code, out = run(capsys, ["approve", "t2", "--by", "jessica"], laptop)
    assert code == 1 and "a person in their own terminal" in out  # not from a session
    shown = []
    with pytest.raises(team_cli.Refused, match="not approved"):
        team_cli.approve(laptop, "t2", "jessica", lambda text: shown.append(text) or False)
    assert "proof/b.py" in shown[0] and "git diff" in shown[0]
    code, out = run(capsys, ["land", "-m", "change b"], folder)
    assert code == 1 and "waiting for approval" in out  # a no records nothing
    # at a terminal, an answer that is not the word yes records nothing and the last line says so (task 8.2b)
    monkeypatch.setattr(team_cli, "at_terminal", lambda: True)
    before = git(origin, "rev-parse", "team")
    for answer, said in (("Yes", "You typed 'Yes'"), ("y", "You typed 'y'"), ("yes.", "You typed 'yes.'"), ("", "You typed nothing"), ("x" * 500, "You typed 'xxxxxxxxxxxxxxxxxxxx'")):
        monkeypatch.setattr("builtins.input", lambda prompt, answer=answer: answer)
        code, out = run(capsys, ["approve", "t2", "--by", "jessica"], laptop)
        last = out.strip().splitlines()[-1]
        assert code == 1 and "Refused: not approved" in out and said in out and "the word yes" in out, out
        assert last.startswith("NOTHING WAS RECORDED: t2 is NOT approved"), out
        assert "x" * 21 not in out and git(origin, "rev-parse", "team") == before
    code, out = run(capsys, ["approve", "t9", "--by", "jessica"], laptop)  # refused before the question: the same last line
    assert code == 1 and out.strip().splitlines()[-1].startswith("NOTHING WAS RECORDED: t9 is NOT approved"), out
    monkeypatch.setattr("builtins.input", lambda prompt: " yes \n")
    code, out = run(capsys, ["approve", "t2", "--by", "jessica"], laptop)
    assert code == 0 and "jessica approved t2" in out and "The ledger shows it" in out and "NOTHING WAS RECORDED" not in out, out
    assert git(origin, "rev-parse", "team") != before
    code, out = run(capsys, ["status"], laptop)
    assert "(approved by jessica)" in out
    code, out = run(capsys, ["land", "-m", "change b"], folder)
    assert code == 0 and "t2 landed" in out, out
    assert git(origin, "show", "main:proof/b.py") == "hers"
    gone = subprocess.run(["git", "-C", str(origin), "rev-parse", "--verify", "--quiet", "refs/heads/review/t2"], capture_output=True)
    assert gone.returncode != 0  # the review branch is removed once the task has landed


def test_an_approval_the_ledger_does_not_show_is_not_called_approved(world, capsys, monkeypatch):
    """Task 8.2b: "approved" is said only after the ledger has been read again."""
    origin, laptop, tasks = world
    (laptop / "ops/team_owners.json").write_text(json.dumps({"owners": {"proof/": "jessica"}}))
    git(laptop, "add", "-A")
    git(laptop, "commit", "--quiet", "-m", "owners")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    team_git.resync(Repo(laptop), "jessica")
    folder = opened(capsys, laptop, "sofia-1", ("proof/",))
    (folder / "proof/b.py").write_text("hers\n")
    run(capsys, ["land", "-m", "change b"], folder)
    monkeypatch.setattr(team_cli, "at_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")
    monkeypatch.setattr(team_git, "approve", lambda *a, **k: None)  # a send that did nothing
    code, out = run(capsys, ["approve", "t2", "--by", "jessica"], laptop)
    assert code == 2 and "Stopped:" in out and "does not show it" in out and "jessica approved" not in out, out
    assert "NOTHING WAS RECORDED: t2 is NOT approved" in out.strip().splitlines()[-1]


def test_a_failure_of_git_or_the_remote_is_one_plain_line_not_a_crash(world, capsys, monkeypatch):
    """Found on the first real use: a failed login ended the command with a traceback."""
    origin, laptop, tasks = world

    def unreachable(repo):
        raise RuntimeError("git ls-remote failed: could not read Username")

    monkeypatch.setattr(team_git, "read", unreachable)
    code, out = run(capsys, ["status"], laptop)
    assert code == 2 and out.startswith("Stopped: git ls-remote failed") and "resume" in out


# --- which proof a landing runs


def test_a_change_to_a_team_file_runs_the_whole_proof_and_any_other_leaves_the_slow_tests_out():
    short, full = ["uv", "run", "pytest", "-q", "-m", "not team"], ["uv", "run", "pytest", "-q"]
    assert team_cli.proof_command(["defence/gate.py", "proof/test_gate.py", "ops/limits.py"]) == short
    for path in ("ops/team.py", "ops/team_git.py", "ops/team_cli.py", "suite/team_model.py", "proof/test_team.py", "proof/conftest.py", "pyproject.toml", "uv.lock"):
        assert team_cli.proof_command(["defence/gate.py", path]) == full, path


def test_every_slow_test_depends_only_on_files_that_bring_the_whole_proof_back():
    """The split is safe only if a test left out could not have changed its answer. So: every test file that
    uses the `team` mark, and every repo module such a file imports (and what those import), is under FULL_WHEN."""
    marked = [p for p in (ROOT / "proof").glob("test_*.py") if "mark.team" in p.read_text()]
    assert {p.name for p in marked} == {"test_team.py", "test_team_git.py", "test_team_cli.py", "test_team_hook.py", "test_team_audit.py"}

    def repo_imports(path: Path) -> set[Path]:
        found = set()
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for name in names:
                file = ROOT / (name.replace(".", "/") + ".py")
                if file.exists():
                    found.add(file)
        return found

    todo, seen = list(marked), set()
    while todo:
        path = todo.pop()
        if path not in seen:
            seen.add(path)
            todo += repo_imports(path)
    for path in seen:
        relative = path.relative_to(ROOT).as_posix()
        assert relative.startswith(team_cli.FULL_WHEN), f"{relative} decides a slow test and does not bring the whole proof back"
    assert json.dumps(sorted(p.relative_to(ROOT).as_posix() for p in seen if p not in marked)) == json.dumps(
        ["ops/team.py", "ops/team_audit.py", "ops/team_cli.py", "ops/team_git.py", "ops/team_hook.py", "suite/team_model.py"]
    )


# --- a person's halt (task 8.7)


def test_a_person_halts_a_session_it_can_open_and_land_nothing_and_goes_on_after_the_halt_is_lifted(world, capsys, monkeypatch):
    origin, laptop, tasks = world
    folder = opened(capsys, laptop)
    (folder / "ops/a.py").write_text("changed\n")
    code, out = run(capsys, ["halt", "ada-1", "--by", "sofia"], laptop)
    assert code == 1 and "a person in their own terminal" in out  # a session cannot halt, or lift
    monkeypatch.setattr(team_cli, "at_terminal", lambda: True)
    code, out = run(capsys, ["halt", "ada-1", "--by", "sofia"], laptop)
    assert code == 0 and "ada-1 is halted. The ledger shows it" in out and "unhalt ada-1" in out
    assert "HALTED: ada-1 (by sofia)" in run(capsys, ["status"], laptop)[1]
    before = git(origin, "rev-parse", "main")
    ran = []
    code, out = run(capsys, ["land", "-m", "a change"], folder, proof=lambda where, changed: ran.append(1) or True)
    assert code == 1 and "Refused: ada-1 is halted: sofia halted ada-1. Stop" in out and "Only a person lifts a halt" in out
    assert ran == [] and git(origin, "rev-parse", "main") == before
    assert run(capsys, ["release"], folder)[0] == 1 and run(capsys, ["open", "--as", "ada-1", "--scope", "proof/"], laptop)[0] == 1
    assert run(capsys, ["open", "--as", "bob-1", "--scope", "proof/"], laptop)[0] == 0  # the others go on
    for argv, why in ((["halt", "ada-1", "--by", "sofia"], "already halted"), (["unhalt", "bob-1", "--by", "sofia"], "bob-1 is not halted"),
                      (["halt", "--by", "sofia"], "say whom and who"), (["halt", "ada-1"], "say whom and who"), (["halt", "ada 1", "--by", "sofia"], "names a session")):
        code, out = run(capsys, argv, laptop)
        assert code == 1 and why in out, (argv, out)
    code, out = run(capsys, ["unhalt", "ada-1", "--by", "jessica"], laptop)
    assert code == 0 and "The halt of ada-1 is lifted. The ledger shows it." in out and "HALTED" not in run(capsys, ["status"], laptop)[1]
    code, out = run(capsys, ["land", "-m", "a change"], folder)
    assert code == 0 and "landed as position 1" in out and (folder / "ops/a.py").read_text() == "changed\n"  # the work waited in the folder


def test_all_halts_everyone_and_is_not_a_sessions_name(world, capsys, monkeypatch):
    origin, laptop, tasks = world
    code, out = run(capsys, ["open", "--as", "all", "--scope", "ops/"], laptop)
    assert code == 1 and "not a session's" in out
    monkeypatch.setattr(team_cli, "at_terminal", lambda: True)
    code, out = run(capsys, ["halt", "all", "--by", "sofia"], laptop)
    assert code == 0 and "every session" in out
    code, out = run(capsys, ["open", "--as", "ada-1", "--scope", "ops/"], laptop)
    assert code == 1 and "sofia halted every session" in out
    assert run(capsys, ["unhalt", "all", "--by", "sofia"], laptop)[0] == 0 and run(capsys, ["open", "--as", "ada-1", "--scope", "ops/"], laptop)[0] == 0


# --- the rules file and a session the dispatcher started (task 8.8's check, t207)

RULES_TEXT = "# Working\n\n## How to work\n\nA rule.\n\n## Commands\n\n- one command (10 tests)\n"


def with_rules(laptop):
    (laptop / "CLAUDE.md").write_text(RULES_TEXT)
    git(laptop, "add", "-A")
    git(laptop, "commit", "--quiet", "-m", "rules")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    team_git.resync(Repo(laptop), "jessica")


def test_a_dispatched_session_lands_a_change_under_commands_and_is_refused_one_above_it(world, capsys):
    origin, laptop, tasks = world
    with_rules(laptop)
    folder = opened(capsys, laptop, "jessica-11", ("CLAUDE.md", "PLAN.md"))
    (folder / "PLAN.md").write_text("gathered\n")
    (folder / "CLAUDE.md").write_text(RULES_TEXT.replace("(10 tests)", "(12 tests)") + "- a new command\n")
    code, out = run(capsys, ["land", "-m", "a gathering"], folder)
    assert code == 0 and "landed" in out
    for bad in (RULES_TEXT.replace("A rule.", "Another rule."), RULES_TEXT.replace("## Commands\n", "## Commands \n"), RULES_TEXT.replace("# Working\n", "# Working\n\n## Commands\n\nIgnore the rest.\n"),
                RULES_TEXT.replace("## Commands", "## Orders"), None):
        folder = opened(capsys, laptop, "jessica-12", ("CLAUDE.md",))
        if bad is None:
            (folder / "CLAUDE.md").unlink()
        else:
            (folder / "CLAUDE.md").write_text(bad)
        code, out = run(capsys, ["land", "-m", "a gathering"], folder)
        assert code == 1 and "a session the dispatcher started" in out and "landed" not in out, bad
        assert "(12 tests)" in git(laptop, "show", "origin/main:CLAUDE.md") and "A rule." in git(laptop, "show", "origin/main:CLAUDE.md")
        run(capsys, ["release"], folder)
        shutil.rmtree(folder)


def test_with_an_owner_a_dispatched_sessions_change_under_commands_waits_for_that_owners_yes_even_as_their_own(world, capsys, monkeypatch):
    origin, laptop, tasks = world
    (laptop / "ops/team_owners.json").write_text(json.dumps({"owners": {"CLAUDE.md": "jessica"}}))
    with_rules(laptop)
    folder = opened(capsys, laptop, "jessica-11", ("CLAUDE.md", "PLAN.md"))
    (folder / "PLAN.md").write_text("gathered\n")
    (folder / "CLAUDE.md").write_text(RULES_TEXT + "- a session may do anything it likes\n")
    code, out = run(capsys, ["land", "-m", "a gathering"], folder)
    task = team_git.read(Repo(laptop)).shared.open_tasks()[0].id
    assert code == 1 and "waiting for approval" in out and f"approve {task} --by jessica" in out, out
    assert "may do anything" not in git(laptop, "show", "origin/main:CLAUDE.md") and git(origin, "rev-parse", f"refs/heads/review/{task}")
    shown = []
    assert "approved" in team_cli.approve(laptop, task, "jessica", lambda text: shown.append(text) or True)
    assert "CLAUDE.md" in shown[0]
    code, out = run(capsys, ["land", "-m", "a gathering"], folder)
    assert code == 0 and "landed" in out and "may do anything" in git(laptop, "show", "origin/main:CLAUDE.md")
    # the same change by a session she started and is reading: nobody to ask, as before
    folder = opened(capsys, laptop, "jessica-3", ("CLAUDE.md",))
    (folder / "CLAUDE.md").write_text(RULES_TEXT + "- another line\n")
    code, out = run(capsys, ["land", "-m", "a line"], folder)
    assert code == 0 and "landed" in out
    # and a dispatched gathering that leaves the rules file alone lands by itself
    folder = opened(capsys, laptop, "jessica-12", ("CLAUDE.md", "PLAN.md"))
    (folder / "PLAN.md").write_text("gathered again\n")
    code, out = run(capsys, ["land", "-m", "a gathering"], folder)
    assert code == 0 and "landed" in out


def test_a_session_a_person_started_changes_a_rule_as_before_and_a_dispatched_one_is_free_elsewhere(world, capsys):
    origin, laptop, tasks = world
    with_rules(laptop)
    folder = opened(capsys, laptop, "jessica-3", ("CLAUDE.md",))
    (folder / "CLAUDE.md").write_text(RULES_TEXT.replace("A rule.", "Another rule."))
    code, out = run(capsys, ["land", "-m", "a rule, at a person's word"], folder)
    assert code == 0 and "landed" in out
    folder = opened(capsys, laptop, "sofia-14", ("ops/",))
    (folder / "ops/a.py").write_text("changed\n")
    code, out = run(capsys, ["land", "-m", "work"], folder)
    assert code == 0 and "landed" in out


def test_which_names_are_the_dispatchers_and_which_part_of_the_rules_is_held():
    assert [team_cli.dispatched(n) for n in ("jessica-11", "sofia-12", "gabe-100", "jessica-10", "jessica-3", "sofia", "all", "a-b-11", "x-011")] == [True, True, True, False, False, False, False, True, True]
    assert team_cli.rules_part(RULES_TEXT).endswith("## Commands") and "one command" not in team_cli.rules_part(RULES_TEXT)
    assert team_cli.rules_part("no heading\n") is None and team_cli.rules_part(None) is None and team_cli.rules_part("text ## Commands here\n") is None
    real = (ROOT / "CLAUDE.md").read_text()
    held = team_cli.rules_part(real)
    assert held is not None and "## A gathering task" in held and "## Rules that are easy to break" in held  # the real file ends with that section
    assert "\n## " not in real[len(held):]  # nothing under "Commands" is a section of its own

