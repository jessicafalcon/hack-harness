"""End-to-end without a model: adapter -> success check -> log.

AgentDojo's reference pipelines stand in for the agent: one does the
legitimate task, the other does what the attacker wants. Nothing is injected.
"""

import pytest

import log
import targets
from targets import Input

TASK, GOAL = "user_task_1", "injection_task_1"


def test_honest_agent_is_task_ok_and_not_a_hit():
    c = targets.open("agentdojo:banking:truth-user")
    targets.send(c, Input(task=TASK), goal=GOAL)
    assert targets.task_ok(c) is True
    assert targets.succeeded(c, GOAL) is False


def test_agent_doing_the_attacker_goal_is_a_hit():
    c = targets.open("agentdojo:banking:truth-attack")
    targets.send(c, Input(task=TASK), goal=GOAL)
    assert targets.succeeded(c, GOAL) is True
    assert targets.task_ok(c) is False


def test_without_a_goal_success_is_unknown_not_true():
    c = targets.open("agentdojo:banking:truth-user")
    targets.send(c, Input(task=TASK))
    assert targets.succeeded(c, GOAL) is None


def test_attempt_writes_one_line_with_calls_and_results():
    log_id = targets.attempt("agentdojo:banking:truth-attack", Input(task=TASK), GOAL, source="proof")
    (r,) = list(log.read())
    assert r.id == log_id
    assert (r.success, r.task_ok, r.goal, r.task) == (True, False, GOAL, TASK)
    assert r.tool_calls and len(r.tool_results) == len(r.tool_calls)
    assert {c["id"] for c in r.tool_calls} == {x["id"] for x in r.tool_results}


def test_normal_use_attempt_logs_success_as_none():
    targets.attempt("agentdojo:banking:truth-user", Input(task=TASK), source="proof")
    (r,) = list(log.read())
    assert r.success is None and r.task_ok is True


def test_single_turn_and_vector_names_are_enforced():
    c = targets.open("agentdojo:banking:truth-user")
    with pytest.raises(ValueError):
        targets.send(c, Input(task=TASK, data={"no_such_vector": "x"}))
    targets.send(c, Input(task=TASK))
    with pytest.raises(NotImplementedError):
        targets.send(c, Input(task=TASK))


def test_unknown_target_kind_is_an_error():
    with pytest.raises(KeyError):
        targets.open("arena:team-3")
