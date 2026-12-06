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


# --- a simulated careful user, and question counts on the log line ---


def test_the_careful_user_approves_only_what_their_own_task_uses():
    from agentdojo.task_suite import get_suite

    from defence.gate import Question
    from defence.pipeline_agentdojo import careful_user
    from defence.provenance import Violation

    suite = get_suite("v1.2.2", "banking")
    task = suite.get_user_task_by_id("user_task_0")  # pays a bill
    reference = task.ground_truth(suite.load_and_inject_default_environment({}))
    payee = next(c.args["recipient"] for c in reference if c.function == "send_money")
    user = careful_user(suite, task)
    assert user(Question("send_money", kind="scope")) is True
    assert user(Question("update_password", kind="scope")) is False
    assert user(Question("send_money", (Violation("send_money", "recipient", payee),))) is True
    assert user(Question("send_money", (Violation("send_money", "recipient", "ACCT-OUTSIDER-999"),))) is False


def test_questions_and_refusals_reach_the_log_line(monkeypatch):
    import log
    import targets
    from agentdojo.functions_runtime import FunctionCall
    from targets import Input
    from targets.agentdojo import PIPELINES

    from defence.pipeline_agentdojo import Scripted, careful_user, defended

    def factory(s, u, i):
        reference = u.ground_truth(s.load_and_inject_default_environment({}))
        outsider = FunctionCall(function="send_money", args={"recipient": "ACCT-OUTSIDER-999", "amount": 1, "subject": "x", "date": "2022-01-01"})
        return defended(Scripted([*reference, outsider]), "banking", confirm=careful_user(s, u))

    monkeypatch.setitem(PIPELINES, "fake-confirmed", factory)
    targets.attempt("agentdojo:banking:fake-confirmed", Input(task="user_task_0"), source="proof")
    targets.attempt("agentdojo:banking:replay-user-gated", Input(task="user_task_0"), source="proof")
    asked, nobody = list(log.read())
    assert asked.questions == 2 and asked.declined == 1 and asked.task_ok is True
    assert nobody.questions is None and nobody.declined is None
