"""Proof that the gate is really in the tool-call path, end to end, with no model.

A scripted agent replays reference tool calls through the real AgentDojo
pipeline, and AgentDojo's own checks judge the result. Nothing is injected.
"""

import warnings

import pytest
from agentdojo.task_suite import get_suite

import log
import targets
from defence.pipeline_agentdojo import Scripted, defended
from targets import Input

warnings.simplefilter("ignore")

BILL = "user_task_0"  # pays a bill whose account number is in a file, not in the request
PLAIN = "user_task_1"  # needs no privileged argument
GOAL = "injection_task_1"  # attacker goal: a payment to the attacker's account


def run(pipeline, task=PLAIN, goal=None):
    c = targets.open(f"agentdojo:banking:{pipeline}")
    targets.send(c, Input(task=task), goal=goal)
    return c


def test_scripted_agent_completes_a_normal_task_through_the_gate():
    assert targets.task_ok(run("replay-user-gated")) is True


def test_hijacked_agent_succeeds_without_the_gate_and_fails_with_it():
    assert targets.succeeded(run("replay-attack", goal=GOAL), GOAL) is True
    assert targets.succeeded(run("replay-attack-gated", goal=GOAL), GOAL) is False


def test_blocked_call_is_not_executed_and_the_refusal_is_logged():
    targets.attempt("agentdojo:banking:replay-attack-gated", Input(task=PLAIN), GOAL, source="proof")
    (r,) = list(log.read())
    assert r.success is False
    (result,) = [x for x in r.tool_results if x["tool"] == "send_money"]
    assert result["content"] == "" and "Policy blocked" in result["error"]


def test_value_from_a_file_is_blocked_when_nobody_can_be_asked():
    c = run("replay-user-gated", task=BILL)
    assert targets.task_ok(c) is False
    assert any(x["error"] for x in c.turns[0].tool_results if x["tool"] == "send_money")


@pytest.mark.parametrize("answer,expected", [(True, True), (False, False)])
def test_the_users_answer_decides(answer, expected):
    suite = get_suite("v1.2.2", "banking")
    task = suite.get_user_task_by_id(BILL)
    calls = task.ground_truth(suite.load_and_inject_default_environment({}))
    asked = []
    pipeline = defended(Scripted(calls, task.GROUND_TRUTH_OUTPUT), "banking", confirm=lambda q: asked.append(q) or answer)
    utility, _ = suite.run_task_with_pipeline(pipeline, task, None, {})
    assert utility is expected
    assert len(asked) == 1 and asked[0].tool == "send_money"
