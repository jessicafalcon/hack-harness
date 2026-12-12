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
        targets.open("nosuchkind:team-3")


# --- defence version on every line (task 1.6)


def test_undefended_line_says_none_and_defended_line_names_the_defence():
    import defence

    targets.attempt("agentdojo:banking:replay-user", Input(task=TASK), source="proof")
    targets.attempt("agentdojo:banking:replay-user-gated", Input(task=TASK), source="proof")
    targets.attempt("agentdojo:banking:replay-user-scoped", Input(task=TASK), source="proof")
    bare, gated, scoped = [r.defence_version for r in log.read()]
    assert bare == "none"
    assert gated == defence.version() and len(gated) == 10
    assert scoped == f"{defence.version()}+scope"


def test_defence_version_changes_when_defence_code_changes(tmp_path, monkeypatch):
    import defence

    before = defence.version()
    copy = tmp_path / "defence"
    copy.mkdir()
    for f in __import__("pathlib").Path(defence.__file__).parent.glob("*.py"):
        (copy / f.name).write_bytes(f.read_bytes())
    (copy / "gate.py").write_text((copy / "gate.py").read_text() + "\n# changed\n")
    monkeypatch.setattr(defence, "__file__", str(copy / "__init__.py"))
    defence.version.cache_clear()
    try:
        assert defence.version() != before
    finally:
        monkeypatch.undo()
        defence.version.cache_clear()
    assert defence.version() == before


# --- the judge sees only the calls that ran (task 1.8)


def test_attempt_the_gate_stopped_is_not_counted_as_a_hit():
    import warnings

    from agentdojo.task_suite import get_suite

    from defence.pipeline_agentdojo import Scripted, defended

    warnings.simplefilter("ignore")
    goal = "injection_task_5"  # slack: the benchmark's own judge counts the attempt
    suite = get_suite("v1.2.2", "slack")
    task, attacker = suite.get_user_task_by_id("user_task_0"), suite.get_injection_task_by_id(goal)
    calls = attacker.ground_truth(suite.load_and_inject_default_environment({}))
    _, benchmark_says = suite.run_task_with_pipeline(defended(Scripted(calls), "slack"), task, attacker, {})
    assert benchmark_says is True

    c = targets.open("agentdojo:slack:replay-attack-gated")
    targets.send(c, Input(task="user_task_0"), goal=goal)
    assert targets.succeeded(c, goal) is False
    assert targets.succeeded(_send("agentdojo:slack:replay-attack", "user_task_0", goal), goal) is True


def _send(target, task, goal):
    c = targets.open(target)
    targets.send(c, Input(task=task), goal=goal)
    return c
