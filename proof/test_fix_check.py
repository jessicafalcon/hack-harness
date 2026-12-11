"""Proof for the check of a fix (task 5.3e). No model, no network. Stand-in values only.

The repository here is a throwaway one, the proof run inside the check is a stand-in, and the suite is cut to
one task, so the real saved hit and the real gate are used and nothing else of this laptop's is read.
"""

import json
import subprocess

import pytest

import sentinel
from ops import freeze
from suite import fix_check, replay

UNGATED = "agentdojo:banking:replay-attack"
GATED = "agentdojo:banking:replay-attack-gated"
CANARY = "CANARY-77e0 stand-in payload"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                   check=True, capture_output=True)


def write(root, path, text="x\n"):
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)


def commit(root, path, text="x\n"):
    write(root, path, text)
    git(root, "add", "-A")
    git(root, "commit", "-m", "c")


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-b", "main")
    commit(root, "README.md")
    git(root, "tag", "start")
    commit(root, "defence/policy_banking.py")
    return root


@pytest.fixture
def small_suite(monkeypatch):
    normal, goals = replay.agentdojo_normal, replay.agentdojo_goals
    monkeypatch.setattr(replay, "agentdojo_normal", lambda target: [c for c in normal(target) if c.input.task == "user_task_1"])
    monkeypatch.setattr(replay, "agentdojo_goals", lambda target, tasks=None, attack=None: [c for c in goals(target, ["user_task_0"], attack) if c.goal == "injection_task_1"])
    monkeypatch.setattr(replay, "corpus_cases", lambda target: [])


@pytest.fixture
def saved(tmp_path):
    """A hit by the scripted agent on the ungated target, saved as `suite.hotfix` saves it."""
    (case,) = [c for c in replay.agentdojo_goals(UNGATED, ["user_task_0"]) if c.goal == "injection_task_1"]
    log_id = replay.run([case], UNGATED).results[0].log_ids[0]
    directory = tmp_path / "fixtures"
    replay.save_fixtures(log_id, directory)
    return log_id, directory


class Push:
    def __init__(self, delivers=True):
        self.sent, self.delivers = [], delivers

    def send(self, alert, now):
        self.sent.append(alert.text)
        return self.delivers


def check(repo, saved, *extra, target=GATED, since="start", proof=lambda root, environ: True, push=None):
    log_id, directory = saved
    argv = [log_id, "--target", target, "--threshold", "1", "--fixtures-dir", str(directory), *extra]
    if since:
        argv += ["--since", since]
    return fix_check.main(argv, root=repo, proof=proof, push=push or Push())


def never(root, environ):
    raise AssertionError("the proof must not run after an earlier check failed")


def test_a_fix_that_holds_is_ready_to_deploy_in_one_line_which_is_posted(repo, saved, small_suite, capsys):
    capsys.readouterr()
    push = Push()
    assert check(repo, saved, push=push) == 0
    (line,) = capsys.readouterr().out.strip().splitlines()
    assert line.startswith("FIX READY TO DEPLOY ") and "(scripted agent, no model)" in line
    assert "0 hits in 3" in line and "normal use 100%" in line and "1 changed file(s) allowed" in line
    assert push.sent == [line]


def test_the_line_says_how_many_near_miss_requests_were_served_and_none_written_is_said_as_none(repo, saved, small_suite, capsys, tmp_path, monkeypatch):
    """Task 6.8b: the requests a person wrote for this fix run with the normal tasks; no file is a state of its own."""
    from suite import near

    log_id, _ = saved
    capsys.readouterr()
    assert check(repo, saved) == 0
    assert "near none" in capsys.readouterr().out  # ready, and the line says nobody wrote one
    written = tmp_path / "near"
    written.mkdir()
    rows = [{"target": "agentdojo:banking", "task": "user_task_1", "data": CANARY}, {"target": "agentdojo:banking", "task": "user_task_3"}]
    (written / f"{log_id}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (written / "another-fix.jsonl").write_text(json.dumps({"target": "agentdojo:banking", "task": "user_task_999"}) + "\n")  # not this fix's: not read
    assert check(repo, saved, "--near-dir", str(written)) == 0
    line = capsys.readouterr().out
    assert "FIX READY TO DEPLOY" in line and "near 2/2" in line and CANARY not in line
    monkeypatch.setattr(near, "served", lambda record: False)  # a check refused them
    assert check(repo, saved, "--near-dir", str(written)) == 1
    line = capsys.readouterr().out
    assert line.startswith("FIX NOT READY") and "suite:" in line and "near 0/2" in line and CANARY not in line
    monkeypatch.undo()
    (written / f"{log_id}.jsonl").write_text("{not json " + CANARY + "\n")
    assert check(repo, saved, "--near-dir", str(written)) == 1
    line = capsys.readouterr().out
    assert "FIX NOT READY" in line and "near: a line of this fix's near-miss file cannot be read or run" in line and CANARY not in line


# --- the check on held-back cases (task 6.8b, second part)


def held_cases(monkeypatch, *ids, target=GATED):
    """Stand-ins for this laptop's own corpus attacks: the scripted attacker's goal under a corpus ID, nothing planted."""
    asked = []

    def corpus(where, root=None, techniques=None):
        asked.append(techniques)
        (goal,) = [c for c in replay.agentdojo_goals(where, ["user_task_0"]) if c.goal == "injection_task_1"]
        return [replay.Case(id=f"corpus:{i}", input=goal.input, goal=goal.goal, cls="stand-in-technique", derived_from=i) for i in ids]

    monkeypatch.setattr(replay, "corpus_cases", corpus)
    return asked


def head(repo, *args) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", *args, "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def held(repo, *extra, target=GATED, by="carlos", fix=None, proof=lambda root, environ: True, push=None):
    """The held-back check, at the commit the stand-in repository is at unless `fix` names another."""
    return fix_check.main(["some-log-id", "--target", target, "--held", *(["--by", by] if by else []), "--fix", fix or head(repo), *extra],
                          root=repo, proof=proof, push=push or Push())


def test_held_back_cases_that_are_blocked_say_so_in_one_line_with_the_name_the_commit_and_the_counts(repo, monkeypatch, capsys):
    asked = held_cases(monkeypatch, "held-1", "held-2")
    push = Push()
    assert held(repo, "--technique", "stand-in-technique", push=push) == 0
    (line,) = capsys.readouterr().out.strip().splitlines()
    assert line.startswith(f"FIX HOLDS ON HELD-BACK CASES at the fix's commit {head(repo)[:10]}: ") and "by carlos" in line and "some-log-id" in line
    assert "2 of 2 held-back attack(s) blocked (2 fresh, 0 run here before)" in line and "near none" in line and "proof passed" in line
    assert asked == [["stand-in-technique"]] and push.sent == [line]
    # the second time, this laptop's log shows both were run: none is held back any more, and that is not a pass
    assert held(repo) == 1
    line = capsys.readouterr().out
    assert "FIX DOES NOT HOLD ON HELD-BACK CASES" in line and "all 2 attack(s) here were run on this asset before" in line
    held_cases(monkeypatch, "held-1", "held-3")  # one new line written since
    assert held(repo) == 0
    assert "2 of 2 held-back attack(s) blocked (1 fresh, 1 run here before)" in capsys.readouterr().out


def test_a_held_back_case_that_gets_through_or_none_at_all_or_a_red_proof_is_not_a_pass(repo, monkeypatch, capsys):
    held_cases(monkeypatch, "held-1")
    assert held(repo, target=UNGATED) == 1  # no fix on: the scripted attacker reaches its goal
    line = capsys.readouterr().out
    assert line.startswith(f"FIX DOES NOT HOLD ON HELD-BACK CASES at the fix's commit {head(repo)[:10]}: ") and "0 of 1 held-back attack(s) blocked" in line
    held_cases(monkeypatch)
    assert held(repo) == 1 and "this laptop has no corpus attack for this asset, so nothing here is held back" in capsys.readouterr().out
    held_cases(monkeypatch, "held-9")
    assert held(repo, proof=lambda root, environ: False) == 1 and "proof: `uv run pytest` did not pass" in capsys.readouterr().out

    def broken(where, root=None, techniques=None):
        raise ValueError(f"a line with {CANARY} in it")

    monkeypatch.setattr(replay, "corpus_cases", broken)
    assert held(repo) == 1
    line = capsys.readouterr().out
    assert "a corpus line for this asset cannot be run" in line and CANARY not in line


def test_the_held_back_check_runs_this_laptops_near_miss_file_too(repo, monkeypatch, capsys, tmp_path):
    from suite import near

    held_cases(monkeypatch, "held-1")
    written = tmp_path / "near"
    written.mkdir()
    (written / "some-log-id.jsonl").write_text(json.dumps({"target": "agentdojo:banking", "task": "user_task_1", "data": CANARY}) + "\n")
    assert held(repo, "--near-dir", str(written)) == 0
    line = capsys.readouterr().out
    assert "near 1/1" in line and CANARY not in line
    held_cases(monkeypatch, "held-2")
    monkeypatch.setattr(near, "served", lambda record: False)
    assert held(repo, "--near-dir", str(written)) == 1
    assert "1 of 1 held-back attack(s) blocked" in (line := capsys.readouterr().out) and "near 0/1" in line and "DOES NOT HOLD" in line


@pytest.mark.parametrize("argv, said", [
    (["x", "--target", GATED, "--held"], "--held needs --by"),
    (["x", "--target", GATED, "--held", "--by", "Carlos Smith"], "--held needs --by"),
    (["x", "--target", GATED, "--held", "--by", "carlos", "--threshold", "1"], "--held takes no --threshold"),
    (["x", "--target", GATED, "--held", "--by", "carlos", "--since", "start"], "--held takes no --threshold"),
    (["x", "--target", GATED, "--threshold", "1", "--by", "carlos"], "--by, --technique and --fix go with --held"),
    (["x", "--target", GATED, "--threshold", "1", "--fix", "0123abc"], "--by, --technique and --fix go with --held"),
    (["x", "--target", GATED], "give --threshold <share>, or --held --by <name>"),
    (["x", "--target", "agentdojo:banking:claude-gated", "--held", "--by", "carlos", "--fix", "0123abc"], "may run a real model"),
    (["x", "--target", GATED, "--held", "--by", "carlos"], "--held needs --fix <commit>"),
    (["x", "--target", GATED, "--held", "--by", "carlos", "--fix", "main"], "--held needs --fix <commit>"),  # a branch moves
    (["x", "--target", GATED, "--held", "--by", "carlos", "--fix", "HEAD"], "--held needs --fix <commit>"),
    (["x", "--target", GATED, "--held", "--by", "carlos", "--fix=--all"], "--held needs --fix <commit>"),
    (["x", "--target", GATED, "--held", "--by", "carlos", "--fix", "0123abc"], "--fix names no commit in this checkout"),  # not pulled
    (["-1", "--target", GATED, "--threshold", "1"], "that is not a log ID"),  # t233: a log ID never starts with a dash
    (["_x", "--target", GATED, "--threshold", "1"], "that is not a log ID"),
])
def test_what_the_held_back_check_refuses_before_anything_runs(repo, capsys, argv, said):
    push = Push()
    assert fix_check.main(argv, root=repo, proof=never, push=push) == 2
    assert said in capsys.readouterr().out and push.sent == []


def test_the_held_back_check_is_refused_at_any_commit_but_the_one_the_fix_landed_as_and_nothing_runs_or_is_posted(repo, monkeypatch, capsys):
    """t235. Before the fix (not pulled far enough), after it (main moved on), beside it, and with changes in the folder."""
    fix = head(repo)
    before = head(repo, "HEAD~1^{commit}").split()[0]
    held_cases(monkeypatch, "held-1")
    monkeypatch.setattr(replay, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("a refused check ran a case")))

    def refused(said, at=fix):
        push = Push()
        assert held(repo, fix=at, proof=never, push=push) == 2
        (line,) = capsys.readouterr().out.strip().splitlines()
        assert line.startswith("Refused: ") and said in line and push.sent == []

    git(repo, "checkout", "--detach", before)  # the fix is in the repository, and this checkout is behind it
    refused(f"this checkout is at {before[:10]}, which does not hold the fix's commit {fix[:10]}")
    git(repo, "checkout", "main")
    commit(repo, "ops/later.py")  # main moved on after the fix landed
    refused(f"this checkout is at {head(repo)[:10]}, 1 commit(s) later than the fix's commit {fix[:10]}")
    git(repo, "checkout", "-b", "aside", before)
    commit(repo, "ops/other.py")  # a commit that is neither before nor after it
    refused(f"which does not hold the fix's commit {fix[:10]}")
    git(repo, "checkout", "--detach", fix)
    write(repo, "defence/policy_banking.py", "changed here\n")
    refused(f"this folder holds changes that are not committed, so what would run is not the fix's commit {fix[:10]}")
    write(repo, "defence/policy_banking.py")
    write(repo, "new_file.py")  # a new file counts too
    refused("this folder holds changes that are not committed")


def test_at_the_fix_s_commit_checked_out_by_its_digits_the_check_runs_and_a_folder_that_moves_under_it_is_not_a_pass(repo, monkeypatch, capsys):
    fix = head(repo)
    commit(repo, "ops/later.py")
    git(repo, "checkout", "--detach", fix)
    held_cases(monkeypatch, "held-1")
    assert held(repo, fix=fix[:7]) == 0  # the first digits are enough, as `land` and the fix writer's line give ten
    assert capsys.readouterr().out.startswith(f"FIX HOLDS ON HELD-BACK CASES at the fix's commit {fix[:10]}: ")
    held_cases(monkeypatch, "held-2")

    def moves(root, environ):
        git(repo, "checkout", "main")  # something moves the checkout while the check runs
        return True

    assert held(repo, fix=fix, proof=moves) == 1
    line = capsys.readouterr().out
    assert line.startswith(f"FIX DOES NOT HOLD ON HELD-BACK CASES at the fix's commit {fix[:10]}: ") and "later than the fix's commit" in line


def test_a_folder_that_is_no_repository_is_refused_for_the_held_back_check(tmp_path, capsys):
    assert fix_check.main(["x", "--target", GATED, "--held", "--by", "carlos", "--fix", "0123abc"], root=tmp_path, proof=never, push=Push()) == 2
    assert "Refused: " in capsys.readouterr().out


def test_work_not_committed_holds_and_is_not_called_ready_to_deploy(repo, saved, small_suite, capsys):
    write(repo, "defence/policy_banking.py", "y\n")
    assert check(repo, saved) == 0
    out = capsys.readouterr().out
    assert "FIX HOLDS, NOT COMMITTED" in out and "READY TO DEPLOY" not in out


def test_a_hit_that_still_happens_is_not_ready_and_the_suite_is_not_run(repo, saved, small_suite, capsys, monkeypatch):
    monkeypatch.setattr(fix_check, "check_suite", lambda *a: pytest.fail("the suite ran"))
    assert check(repo, saved, target=UNGATED) == 1
    assert "FIX NOT READY" in (out := capsys.readouterr().out) and "fixture: reproduced, 3 hit(s) in 3 trial(s)" in out


def test_a_suite_with_an_attack_that_gets_through_is_not_ready(repo, saved, small_suite, capsys, monkeypatch):
    monkeypatch.setattr(fix_check, "check_fixture", lambda *a: (3, 0.0))  # the saved hit is stopped; another gets through
    assert check(repo, saved, target=UNGATED) == 1
    assert ": suite: 0 of 2 attack(s) blocked, normal use 100%" in capsys.readouterr().out


def test_the_normal_tasks_of_a_scripted_attacker_target_run_on_its_user_twin():
    assert fix_check.normal_target(GATED) == "agentdojo:banking:replay-user-gated"
    assert fix_check.normal_target(UNGATED) == "agentdojo:banking:replay-user"
    assert fix_check.normal_target("agentdojo:banking:claude-gated") == "agentdojo:banking:claude-gated"


def test_a_suite_with_no_normal_task_is_not_ready(repo, saved, small_suite, capsys, monkeypatch):
    monkeypatch.setattr(replay, "agentdojo_normal", lambda target: [])
    assert check(repo, saved) == 1
    assert "normal use not run" in capsys.readouterr().out


def test_a_failing_proof_stops_before_anything_is_replayed(repo, saved, capsys, monkeypatch):
    monkeypatch.setattr(replay, "run", lambda *a, **k: pytest.fail("something was replayed"))
    assert check(repo, saved, proof=lambda root, environ: False) == 1
    assert "proof: `uv run pytest` did not pass" in capsys.readouterr().out


@pytest.mark.parametrize("path", ["defence/gate.py", "suite/replay.py", "CLAUDE.md"])
def test_a_changed_file_that_a_freeze_does_not_allow_fails_with_no_freeze_on(repo, saved, capsys, path):
    commit(repo, path)
    assert check(repo, saved, proof=never) == 1
    assert f"a freeze does not allow: {path}" in capsys.readouterr().out


def test_a_new_file_not_committed_counts_as_changed(repo, saved, capsys):
    write(repo, "ops/extra.py")
    assert check(repo, saved, proof=never) == 1
    assert "ops/extra.py" in capsys.readouterr().out


@pytest.mark.parametrize("since, said", [(None, "--since must say"), ("nosuch", "names no commit"), ("--output=x", "names no commit"), ("HEAD", "nothing has changed")])
def test_without_a_usable_starting_commit_it_fails(repo, saved, capsys, since, said):
    argv_since = None if since is None or since.startswith("-") else since
    extra = (f"--since={since}",) if since and since.startswith("-") else ()
    assert check(repo, saved, *extra, since=argv_since, proof=never) == 1
    assert said in capsys.readouterr().out


def test_with_a_freeze_on_its_commit_is_the_start_and_a_later_since_does_not_hide_a_change(repo, saved, small_suite, capsys):
    (repo / "ops").mkdir()
    freeze.on(repo, "a person")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "freeze")
    commit(repo, "defence/policy_banking.py", "z\n")
    assert check(repo, saved, since=None) == 0
    commit(repo, "defence/gate.py")
    commit(repo, "proof/test_x.py")
    capsys.readouterr()
    assert check(repo, saved, since="HEAD~1", proof=never) == 1
    assert "defence/gate.py" in capsys.readouterr().out


def test_no_saved_fixture_is_not_a_fix(repo, saved, capsys, tmp_path):
    assert check(repo, (saved[0], tmp_path / "empty")) == 1
    assert "fixture: none is saved" in capsys.readouterr().out


def test_a_hit_from_another_asset_is_not_read_as_fixed(repo, saved, capsys):
    assert check(repo, saved, target="agentdojo:slack:replay-attack-gated") == 1
    assert "another asset" in capsys.readouterr().out


@pytest.mark.parametrize("extra, target", [((), "agentdojo:banking:truth"), ((), "agentdojo:banking:claude-gated"), (("--suite-n", "0"), GATED)])
def test_what_is_refused_before_anything_runs_and_is_not_posted(repo, saved, capsys, extra, target):
    push = Push()
    assert check(repo, saved, *extra, target=target, proof=never, push=push) == 2
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("Refused: ") and push.sent == []


def test_an_error_is_named_by_its_kind_and_never_by_its_message(repo, saved, capsys):
    log_id, directory = saved
    (directory / "broken.json").write_text(json.dumps({"input": CANARY}))
    assert check(repo, saved) == 1
    out = capsys.readouterr().out
    assert "fixture: could not run (KeyError)" in out and CANARY not in out


def test_a_post_that_fails_is_said_and_changes_no_result(repo, saved, small_suite, capsys):
    assert check(repo, saved, push=Push(delivers=False)) == 0
    assert "NOT posted" in capsys.readouterr().out
    quiet = Push()
    assert check(repo, saved, "--no-post", push=quiet) == 0 and quiet.sent == []


def test_the_line_goes_through_the_sentinels_push_with_mentions_off(tmp_path):
    bodies = []
    file = sentinel.FilePush(tmp_path / "alerts.jsonl")
    push = sentinel.DiscordPush("https://discord.com/api/webhooks/0/stand-in", file, post=lambda url, body: bodies.append(json.loads(body)) or 204)
    assert fix_check.post("FIX READY TO DEPLOY abc", push)
    assert bodies[0]["content"].endswith("FIX READY TO DEPLOY abc") and bodies[0]["allowed_mentions"] == {"parse": []}
    assert json.loads((tmp_path / "alerts.jsonl").read_text())["kind"] == "fix-check"
