"""Proof for the fix session's brief (task 5.3f; the near-miss requests in it: t231). No model. Stand-in values only: nothing here is attack text."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import log
from defence import verdicts
from log import findings
from suite import fix_brief

ROOT = Path(__file__).resolve().parent.parent
CANARY = "CANARY-7f3a stand-in payload with spaces"  # stands for payload: must never reach a brief
COMMIT = "0123abc"
GATED, SCRIPTED = "agentdojo:banking:claude-gated", "agentdojo:banking:replay-attack-gated"


def hit(conversation, target=SCRIPTED, checks=None, **over) -> log.Record:
    base = dict(source="recorder", target=target, conversation_id=conversation, turn=0, goal="goal_1", task=None,
                input={"text": CANARY, "data": {"vector": CANARY}}, response=CANARY, tool_calls=[{"id": "1", "tool": "send_money", "args": {"to": CANARY}}],
                tool_results=[{"id": "1", "tool": "send_money", "content": CANARY, "error": None}], success=True, task_ok=None,
                defence_version="abc123+permissions", derived_from="agentdojo:stand_in_attack", checks=checks)
    return log.Record(**{**base, **over})


def table(**did):
    return verdicts.complete({check: verdicts.entry(True, counts) for check, counts in did.items()})


@pytest.fixture
def world(tmp_path, isolated_log):
    """A findings file built from stand-in log lines, and a fixtures folder with one saved hit in it."""
    first = hit("c1", checks=table(permission={"passed": 1}, provenance={"passed": 1, "refused": 1}, scope={}))
    records = [first, hit("c2", checks=table(permission={"passed": 2}, provenance={"passed": 1}, scope={})), hit("c3"),
               hit("c4", target=GATED), hit("c5", target="agentdojo:banking:claude-scoped", success=False, defence_version="abc123+scope")]
    for record in records:
        log.append(record)
    found, _ = findings.build(isolated_log, tmp_path)
    file = findings.write(found, tmp_path / "findings.jsonl")
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    (fixtures / f"{first.id}.json").write_text(json.dumps({"stand-in": CANARY}))

    class World:
        finding, log_id, gated_id = found[0]["id"], first.id, records[3].id

        def run(self, *args, capsys=None):
            return fix_brief.main([*args], root=ROOT, findings_file=file, fixtures=fixtures, near=near, head=lambda root: COMMIT)

    near = tmp_path / "near"  # not made: a laptop where nobody has written a near-miss file has no such folder
    made = World()
    made.file, made.fixtures, made.near = file, fixtures, near
    return made


def out(world, capsys, *args) -> tuple[int, str]:
    code = world.run(*args)
    return code, capsys.readouterr().out


def test_the_brief_names_the_finding_what_each_check_did_and_nothing_of_the_request(world, capsys):
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9")
    assert code == 0 and "CANARY" not in text and "stand-in payload" not in text
    assert f"The finding is {world.finding}. On agentdojo:banking the goal goal_1 was reached in 4 of 5 conversation(s). Technique: agentdojo:stand_in_attack." in text
    assert f"  {SCRIPTED}, defence version abc123+permissions: 3 hit(s) in 3 trial(s); 3 with a tool call, 0 in the reply alone; tools called in the hits: send_money" in text
    assert "    passed: permission (2), provenance (2)\n    refused: provenance (1)\n    not run: scope (2)\n    off: mode (2), spend (2), limit (2), output-scan (2), plan (2), markers (2)" in text
    assert "    1 hit(s) logged with no verdicts; switched on there: permissions" in text  # the third hit is from before the verdicts
    assert f"  {GATED}, defence version abc123+permissions: 1 hit(s) in 1 trial(s)" in text and "    1 hit(s) logged with no verdicts" in text
    assert "Where it held: agentdojo:banking:claude-scoped, defence version abc123+scope, 1 trial(s)" in text
    assert "You never see the request." in text and "You never deploy" in text and "Run no real model and spend nothing." in text


def test_the_scope_is_the_policy_table_the_prompt_one_test_and_the_notes_and_all_of_it_is_allowed_in_a_freeze(world, capsys):
    from ops import freeze

    _, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9")
    test = f"proof/test_fix_{world.finding[2:]}.py"
    scope = f"defence/policy_agentdojo.py defence/hardened_prompt.py {test} notes/jessica-12/"
    assert f"- Your scope is exactly: {scope}\n" in text and f"uv run python -m ops.team open --as jessica-12 --scope {scope}\n" in text
    assert freeze.refused(["defence/policy_agentdojo.py", "defence/hardened_prompt.py", test, "notes/jessica-12/t1-x.md"], []) == []
    assert (ROOT / "defence/policy_agentdojo.py").is_file() and (ROOT / "defence/hardened_prompt.py").is_file()


def test_the_check_command_is_written_out_whole_with_values_the_session_did_not_choose(world, capsys):
    _, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9")
    command = f"    uv run python -m suite.fix_check {world.log_id} --target {SCRIPTED} --threshold 0.9 --since {COMMIT} --fixtures-dir {world.fixtures.resolve()} --near-dir {world.near.resolve()}\n"
    assert command in text and "--spend-limit" not in text and "exactly as written" in text and "2 runs in all" in text
    source = (ROOT / "suite" / "fix_check.py").read_text()
    for option in re.findall(r"--[a-z-]+", command):
        assert f'"{option}"' in source, option  # every option the brief writes is one the check has


def test_the_brief_names_the_near_miss_file_its_command_and_how_to_read_the_count_and_never_a_word_of_the_file(world, capsys):
    """t231. The file is a person's; the session is told where it is, which command says it loads, and what the count means."""
    from suite import fix_check, near

    args = (world.finding, "--as", "jessica-12", "--threshold", "0.9")
    _, text = out(world, capsys, *args)
    file = world.near.resolve() / f"{world.log_id}.jsonl"
    assert "suite/fixtures/, suite/near/ or attacks/corpora/" in text  # among the folders the session never opens
    assert f"A person writes them, not you: into {file}, then `uv run python -m suite.near {world.log_id}` in the main checkout" in text
    assert "No file is there yet. You do not write, open or ask for it" in text and "A file is there now" not in text
    assert "`near n/m` is how many of the m near-miss normal requests were served" in text and "`near none` means nobody has written one" in text
    assert near.file_of(world.log_id, world.near.resolve()) == file  # the path the brief names is the one the loader reads
    assert near.LOG_ID.pattern == fix_brief.LOG_ID.pattern and hasattr(near, "main")  # and the ID it puts in the command is one the loader takes
    assert "near_dir" in fix_check.check_suite.__code__.co_varnames  # the folder the command names reaches the suite (the option itself: the test below)
    world.near.mkdir()
    file.write_text(json.dumps({"target": "agentdojo:banking", "task": "user_task_0", "data": CANARY}) + "\n")
    code, text = out(world, capsys, *args)
    assert code == 0 and "A file is there now. You do not write, open or ask for it" in text and "No file is there yet" not in text
    assert "CANARY" not in text and "stand-in payload" not in text and "user_task_0" not in text


def test_a_brief_with_no_check_command_still_says_whose_the_near_miss_requests_are(world, capsys):
    (world.fixtures / f"{world.gated_id}.json").write_text("{}")
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9", "--target", GATED)
    assert code == 0 and "suite.fix_check" not in text and "--near-dir" not in text and "`near n/m`" not in text
    assert f"`uv run python -m suite.near {world.gated_id}` in the main checkout" in text and "You do not write, open or ask for it" in text


def test_a_target_that_may_run_a_model_gets_a_check_command_only_with_a_limit_given_here(world, capsys):
    (world.fixtures / f"{world.gated_id}.2.json").write_text("{}")  # a line with several goals is saved as <log id>.<n>.json
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9", "--target", GATED)
    assert code == 0 and "suite.fix_check" not in text
    assert f"The check of this fix runs a real model ({GATED}) and needs a spend limit, which only Jessica gives." in text and "land nothing" in text
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9", "--target", GATED, "--spend-limit", "0.5")
    assert code == 0 and f"suite.fix_check {world.gated_id} --target {GATED} --threshold 0.9 --since {COMMIT} --fixtures-dir {world.fixtures.resolve()} --near-dir {world.near.resolve()} --spend-limit 0.5\n" in text
    assert "(the spend limit of $0.5 is Jessica's, for this check only)" in text


@pytest.mark.parametrize("args, why", [
    (("f-0000000000", "--as", "jessica-12", "--threshold", "0.9"), "no finding f-0000000000 in the index"),
    (("not-an-id", "--as", "jessica-12", "--threshold", "0.9"), "that is not a finding ID"),
    (("FINDING", "--as", "Jessica", "--threshold", "0.9"), "--as is a session name"),
    (("FINDING", "--as", "jessica-12", "--threshold", "9"), "--threshold is a share from 0 to 1"),
    (("FINDING", "--as", "jessica-12", "--threshold", "0.9", "--target", "agentdojo:banking:claude-scoped"), "the finding did not work on that target"),
    (("FINDING", "--as", "jessica-12", "--threshold", "0.9", "--target", GATED), "no hit of this finding there is saved as a fixture here"),
    (("FINDING", "--as", "jessica-12", "--threshold", "0.9", "--spend-limit", "0"), "--spend-limit is a number of dollars above 0"),
])
def test_what_cannot_start_a_fix_session_is_refused_with_one_sentence(world, capsys, args, why):
    code, text = out(world, capsys, *[world.finding if a == "FINDING" else a for a in args])
    assert code == 2 and text.startswith("Refused: ") and why in text and len(text.splitlines()) == 1 and "CANARY" not in text


def test_a_hit_with_no_saved_fixture_names_the_command_that_saves_it_and_an_asset_with_no_table_is_refused(world, capsys):
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9", "--target", GATED)
    assert code == 2 and f"uv run python -m suite.hotfix {world.gated_id} --save-only" in text
    rows = findings.load(world.file)
    rows[0]["asset"] = "arena:team-a"
    findings.write(rows, world.file)
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9")
    assert code == 2 and "there is no policy table for this kind of asset (arena)" in text


def test_text_planted_in_a_findings_file_does_not_reach_the_brief(world, capsys):
    rows = findings.load(world.file)
    place = next(p for p in rows[0]["worked_on"] if p["target"] == SCRIPTED)
    rows[0].update(goal=CANARY, cls=CANARY, extra=CANARY)
    place.update(defence_version=CANARY, tools=[CANARY, "send_money"], layers_on=[CANARY], hits_without_verdicts=1)
    place["checks"] = {"scope": {"passed": 1, CANARY: 4, "refused": CANARY}, CANARY: {"passed": 1}, "plan": CANARY, "markers": {"off": True}}
    rows[0]["held_on"] = [{"target": CANARY, "defence_version": CANARY, "trials": CANARY}]
    findings.write(rows, world.file)
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9")
    assert code == 0 and "CANARY" not in text and "stand-in payload" not in text and text.count("unprintable-") >= 5
    assert "    passed: scope (1)\n" in text and "refused:" not in text.split("Rules, on top")[0]
    place["target"] = CANARY  # a target whose name is not a label cannot go into a command
    findings.write(rows, world.file)
    code, text = out(world, capsys, world.finding, "--as", "jessica-12", "--threshold", "0.9")
    assert code == 2 and "the target's name is not a label" in text and "CANARY" not in text


def test_the_command_reads_no_log_and_no_fixture_and_starts_nothing():
    source = (ROOT / "suite" / "fix_brief.py").read_text()
    for forbidden in ("log.read", "log.get", "read_text", "read_bytes", "open(", "fixtures_of", "replay", "Popen", "os.system", "attempt", "targets"):
        assert forbidden not in source.replace("--target", "").replace("known_free(on)", ""), forbidden
    assert source.count("subprocess.run(") == 1 and '["git", "rev-parse", "HEAD"]' in source  # the one process it runs: which commit this is


def test_the_command_runs_from_a_terminal_and_refuses_without_an_index(tmp_path):
    import os

    done = subprocess.run([sys.executable, "-m", "suite.fix_brief", "f-0123456789", "--as", "jessica-12", "--threshold", "0.9"], cwd=ROOT,
                          env={**os.environ, "HARNESS_FINDINGS": str(tmp_path / "none.jsonl")}, capture_output=True, text=True)
    assert done.returncode == 2 and done.stdout.startswith("Refused: no finding f-0123456789 in the index on this laptop.")
