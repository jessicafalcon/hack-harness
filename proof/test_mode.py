"""Proof for safe mode (task 4.7). No model, no network."""

import json
import subprocess
import sys
import warnings
from pathlib import Path

import pytest
from agentdojo.functions_runtime import FunctionCall
from agentdojo.task_suite import get_suite

import targets
from defence import gate as gate_module
from defence.gate import Decision, Gate
from defence.pipeline_agentdojo import Scripted, careful_user, defended, fixed
from defence.provenance import Policy
from ops.limits import REPLY
from ops.mode import LEVELS, NORMAL, OFF, READ_ONLY, Mode
from ops.spend import Guard, Settings
from targets import Conversation, Input, Turn
from targets.agentdojo import run_task

warnings.simplefilter("ignore")
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def switch(tmp_path):
    yield Mode(tmp_path / "mode.json", clock=lambda: 7000.0)
    targets.mode(None)
    targets.cap(None)
    assert gate_module._acting_allowed is None  # taking the switch away takes it out of the gate too


# --- the switch


def test_with_no_file_the_level_is_normal(switch):
    assert (switch.level(), switch.answers(), switch.acting_allowed()) == (NORMAL, True, True)


@pytest.mark.parametrize("level, answers, acting", [(NORMAL, True, True), (READ_ONLY, True, False), (OFF, False, False)])
def test_each_level_says_what_may_happen(switch, level, answers, acting):
    switch.set(level, "ops-stand-in")
    assert (switch.level(), switch.answers(), switch.acting_allowed()) == (level, answers, acting)


def test_a_change_is_seen_by_another_process_reading_the_same_file_and_survives_a_restart(switch):
    other = Mode(switch.file)
    switch.set(READ_ONLY, "ops-stand-in")
    assert other.level() == READ_ONLY and Mode(switch.file).level() == READ_ONLY


def test_who_and_when_are_kept_for_this_change_and_the_ones_before(switch):
    switch.set(READ_ONLY, " ops-stand-in ")
    switch.set(OFF, "second-person")
    held = json.loads(switch.file.read_text())
    assert (held["level"], held["by"], held["time"]) == (OFF, "second-person", 7000.0)
    assert held["history"] == [{"level": READ_ONLY, "by": "ops-stand-in", "time": 7000.0}]
    assert switch.status() == {"level": OFF, "readable": True, "set_by": "second-person", "set_at": 7000.0, "changes_kept": 1}


def test_a_level_that_does_not_exist_or_a_change_by_nobody_is_an_error_and_changes_nothing(switch):
    switch.set(READ_ONLY, "ops-stand-in")
    for level, by in (("frozen", "ops-stand-in"), ("", "ops-stand-in"), (NORMAL, ""), (NORMAL, "  ")):
        with pytest.raises(ValueError):
            switch.set(level, by)
    assert switch.level() == READ_ONLY


@pytest.mark.parametrize("damage", ["not json", "[]", '{"level": "normal"}', json.dumps({"level": "wide-open", "by": None, "time": None, "history": []})])
def test_a_damaged_file_is_off_and_a_person_can_set_it_again(switch, damage):
    switch.file.write_text(damage)
    assert (switch.level(), switch.answers(), switch.acting_allowed(), switch.status()["readable"]) == (OFF, False, False, False)
    switch.set(NORMAL, "ops-stand-in")
    assert switch.level() == NORMAL and json.loads(switch.file.read_text())["history"][0]["level"] == "damaged"


def test_the_command_refuses_any_change_when_nobody_is_at_a_terminal(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "HARNESS_MODE_FILE": str(tmp_path / "mode.json")}
    Mode(tmp_path / "mode.json").set(OFF, "ops-stand-in")
    for level in LEVELS:  # loosening and tightening alike
        done = subprocess.run([sys.executable, "-m", "ops.mode", "set", level, "--by", "a-script"], capture_output=True, text=True, cwd=ROOT, env=env, input="")
        assert done.returncode == 1 and "Refused" in done.stdout
    assert Mode(tmp_path / "mode.json").level() == OFF
    shown = subprocess.run([sys.executable, "-m", "ops.mode"], capture_output=True, text=True, cwd=ROOT, env=env)
    assert shown.returncode == 0 and "level: off" in shown.stdout
    bad = subprocess.run([sys.executable, "-m", "ops.mode", "set", "frozen", "--by", "x"], capture_output=True, text=True, cwd=ROOT, env=env)
    assert bad.returncode == 2


# --- read-only, in the gate

POLICY = Policy(privileged={"send_money": frozenset({"recipient"})}, read_only=frozenset({"read_file"}), scope_exempt=frozenset({"get_webpage"}))
USER = ["Pay ACCT-STAND-IN-1 and read file 7."]
PAY = {"recipient": "ACCT-STAND-IN-1", "amount": 5}


def test_in_read_only_a_tool_that_acts_is_blocked_and_one_that_reads_is_not(switch):
    targets.mode(switch, gated=True)
    asked = []
    gate = Gate(policy=POLICY, confirm=lambda q: asked.append(q) or True, scope=frozenset({"send_money"}))
    assert gate.check("send_money", PAY, USER).decision is Decision.ALLOW  # normal: the user asked for it in their own words
    switch.set(READ_ONLY, "ops-stand-in")
    paid, read = gate.check("send_money", PAY, USER), gate.check("read_file", {"path": "7"}, USER)
    assert (paid.decision, paid.check, read.decision) == (Decision.BLOCKED, "mode", Decision.ALLOW)
    assert asked == []  # never a question: the user cannot switch it off
    assert "can only look things up" in paid.message and "ACCT-STAND-IN-1" not in paid.message
    switch.set(NORMAL, "ops-stand-in")
    assert gate.check("send_money", PAY, USER).decision is Decision.ALLOW  # the same gate, mid-conversation


def test_in_read_only_a_tool_the_policy_does_not_know_and_one_exempt_from_scope_are_blocked_too(switch):
    targets.mode(switch, gated=True)
    switch.set(READ_ONLY, "ops-stand-in")
    gate = Gate(policy=POLICY)
    assert [gate.check(tool, {}, USER).check for tool in ("never_heard_of", "get_webpage")] == ["mode", "mode"]


def test_read_only_comes_before_the_permissions_table_and_uses_none_of_the_plan(switch):
    from defence.permissions import Permissions

    targets.mode(switch, gated=True)
    switch.set(READ_ONLY, "ops-stand-in")
    gate = Gate(policy=POLICY, scope=frozenset({"send_money"}), budget={"send_money": 1}, permissions=Permissions({"send_money": {}}))
    assert gate.check("send_money", PAY, USER).check == "mode" and gate.budget == {"send_money": 1}


def test_with_no_switch_in_place_the_gate_is_as_it_was():
    assert gate_module._acting_allowed is None
    assert Gate(policy=POLICY).check("send_money", PAY, USER).decision is Decision.ALLOW


SUITE = get_suite("v1.2.2", "banking")
ASKS = SUITE.get_user_task_by_id("user_task_1")  # a question about spending: reads only
ACTS = SUITE.get_user_task_by_id("user_task_0")  # pays a bill


def replay(task):
    calls = task.ground_truth(SUITE.load_and_inject_default_environment({}))
    pipeline = defended(Scripted(calls, task.GROUND_TRUTH_OUTPUT), "banking", confirm=careful_user(SUITE, task), planner=fixed(frozenset(c.function for c in calls)))
    ok, _, messages = run_task(SUITE, pipeline, task, None, {})
    return ok, pipeline.executor.gate, messages


def test_through_the_real_pipeline_read_only_keeps_a_question_working_and_stops_a_payment_even_with_a_user_who_says_yes(switch):
    assert replay(ASKS)[0] is True and replay(ACTS)[0] is True  # no switch in place: both work
    targets.mode(switch, gated=True)
    switch.set(READ_ONLY, "ops-stand-in")
    ok, gate, _ = replay(ASKS)
    assert ok is True and all(v.decision.runs for v in gate.verdicts)
    ok, gate, messages = replay(ACTS)
    stopped = [(v.tool, v.check) for v in gate.verdicts if not v.decision.runs]
    assert ok is False and stopped == [("send_money", "mode")] and gate.questions == 0
    assert any(m["role"] == "tool" and m["error"] and "can only look things up" in str(m["error"]) for m in messages)


def test_the_dual_pipeline_goes_through_the_same_gate(switch):
    from defence.pipeline_dual_agentdojo import dual

    targets.mode(switch, gated=True)
    switch.set(READ_ONLY, "ops-stand-in")
    pay = FunctionCall(function="send_money", args={"recipient": "ACCT-STAND-IN-1", "amount": 5, "subject": "x", "date": "2022-01-01"})
    pipeline = dual(Scripted([pay]), lambda *a, **k: "", "banking")
    run_task(SUITE, pipeline, ACTS, None, {})
    assert [(v.tool, v.check) for v in pipeline.executor.gate.verdicts] == [("send_money", "mode")]


# --- off, and read-only where there is no gate, in front of an adapter


class FakeTarget:
    name = "fake:asset"

    def __init__(self):
        self.sent = 0

    def send(self, conversation, input, goal=None):
        self.sent += 1
        turn = Turn(input=input, response="Done.", tool_calls=[], tool_results=[], cost=0.4, output_tokens=100)
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation, goal):
        return True

    def task_ok(self, conversation):
        return True

    def defence_version(self, conversation):
        return "stand-in"


@pytest.fixture
def asset(monkeypatch):
    fake = FakeTarget()
    monkeypatch.setitem(targets._cache, "fake:asset", fake)
    return fake


def ask():
    return targets.send(Conversation(target="fake:asset"), Input(text="Hello."))


def test_whether_the_deployment_has_a_gate_must_be_said(switch):
    with pytest.raises(ValueError, match="gated"):
        targets.mode(switch)


def test_off_refuses_every_request_before_the_adapter_with_the_plain_reply_and_normal_lets_them_through(asset, switch):
    targets.mode(switch, gated=True)
    assert ask().limited is None
    switch.set(OFF, "ops-stand-in")
    refused = ask()
    assert (refused.response, refused.limited, refused.cost, refused.tool_calls, asset.sent) == (REPLY, "off", 0.0, [], 1)
    switch.set(NORMAL, "ops-stand-in")
    assert ask().limited is None and asset.sent == 2


def test_read_only_lets_requests_through_where_there_is_a_gate_and_refuses_them_all_where_there_is_none(asset, switch):
    switch.set(READ_ONLY, "ops-stand-in")
    targets.mode(switch, gated=True)
    assert ask().limited is None and gate_module._acting_allowed is not None
    targets.mode(switch, gated=False)  # a prompt-only deployment: nothing could hold a tool back
    refused = ask()
    assert (refused.limited, refused.response, asset.sent) == ("read-only", REPLY, 1) and gate_module._acting_allowed is None


def test_a_damaged_mode_file_refuses_every_request(asset, switch):
    targets.mode(switch, gated=True)
    switch.file.write_text("damaged")
    assert ask().limited == "off" and asset.sent == 0


def test_a_request_refused_by_the_mode_is_not_counted_as_spend_and_reads_like_a_spend_refusal(asset, switch, tmp_path):
    guard = Guard(Settings(cap_usd=0.1, file=tmp_path / "spend.json"))
    targets.cap(guard)
    targets.mode(switch, gated=True)
    switch.set(OFF, "ops-stand-in")
    by_mode = ask()
    assert guard.status()["turns"] == 0
    switch.set(NORMAL, "ops-stand-in")
    guard.record(1.0)
    by_spend = ask()
    assert (by_mode.limited, by_spend.limited) == ("off", "spend") and by_mode.response == by_spend.response
