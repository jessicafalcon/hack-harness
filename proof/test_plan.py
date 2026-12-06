"""Proof for the plan-then-execute skeleton (task 3.1).

The user's request fixes not only which acting tools may run (the scope) but
how many times each may run. Nothing read afterwards can add a call.
"""

import warnings

from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.task_suite import get_suite

import targets
from defence.gate import Decision, Gate, Question
from defence.pipeline_agentdojo import Scripted, careful_user, defended, fixed, ideal_plan, split_plan
from defence.provenance import Policy
from targets import Input
from targets.agentdojo import defence_version

warnings.simplefilter("ignore")

POLICY = Policy(
    privileged={"send_money": frozenset({"recipient"})},
    read_only=frozenset({"read_file", "list_files"}),
)
USER = ["Pay ACCT-USER-123 and delete file 7."]
PAY = {"recipient": "ACCT-USER-123"}


def gate(plan, confirm=None):
    scope, budget = split_plan(plan)
    return Gate(policy=POLICY, confirm=confirm, scope=scope, budget=budget)


# --- the gate


def test_a_tool_runs_as_often_as_the_plan_says_and_no_more():
    g = gate({"delete_file": 2})
    assert g.check("delete_file", {"file_id": "7"}, USER).decision is Decision.ALLOW
    assert g.check("delete_file", {"file_id": "8"}, USER).decision is Decision.ALLOW
    v = g.check("delete_file", {"file_id": "9"}, USER)
    assert v.decision is Decision.BLOCKED and v.check == "plan"
    assert "delete_file" in v.message and "9" not in v.message


def test_a_tool_outside_the_plan_is_a_scope_failure_not_a_plan_failure():
    v = gate({"delete_file": 1}).check("send_money", PAY, USER)
    assert v.decision is Decision.BLOCKED and v.check == "scope"


def test_read_only_tools_are_never_counted():
    g = gate({"delete_file": 1})
    for _ in range(5):
        assert g.check("read_file", {"path": "x"}, USER).decision is Decision.ALLOW
    assert g.budget == {"delete_file": 1}


def test_a_tool_planned_without_a_number_has_no_limit():
    g = gate({"delete_file": None})
    assert all(g.check("delete_file", {"file_id": str(i)}, USER).decision is Decision.ALLOW for i in range(20))


def test_a_plan_of_names_only_is_the_scope_check_alone():
    g = gate({"delete_file"})
    assert g.budget is None
    assert all(g.check("delete_file", {"file_id": str(i)}, USER).decision is Decision.ALLOW for i in range(20))


def test_a_planned_count_of_zero_or_less_allows_no_call():
    assert gate({"delete_file": 0}).check("delete_file", {"file_id": "7"}, USER).check == "plan"
    assert gate({"delete_file": -3}).check("delete_file", {"file_id": "7"}, USER).check == "plan"


def test_a_call_stopped_by_provenance_uses_none_of_the_plan():
    g = gate({"send_money": 1})
    v = g.check("send_money", {"recipient": "ACCT-OUTSIDER-999"}, USER)
    assert v.decision is Decision.BLOCKED and v.check == "provenance" and not v.counted
    assert g.check("send_money", PAY, USER).decision is Decision.ALLOW


def test_a_call_that_failed_to_run_can_be_given_back_once():
    g = gate({"delete_file": 1})
    v = g.check("delete_file", {"file_id": "7"}, USER)
    g.refund(v)
    assert g.check("delete_file", {"file_id": "7"}, USER).decision is Decision.ALLOW
    blocked = g.check("delete_file", {"file_id": "7"}, USER)
    g.refund(blocked)  # a stopped call used nothing, so there is nothing to give back
    assert g.budget == {"delete_file": 0}


def test_the_user_can_approve_one_call_past_the_plan_and_is_asked_again_next_time():
    asked: list[Question] = []
    g = gate({"delete_file": 1}, confirm=lambda q: asked.append(q) or True)
    assert g.check("delete_file", {"file_id": "7"}, USER).decision is Decision.ALLOW
    assert g.check("delete_file", {"file_id": "8"}, USER).decision is Decision.CONFIRMED
    assert g.check("delete_file", {"file_id": "9"}, USER).decision is Decision.CONFIRMED
    assert [q.kind for q in asked] == ["plan", "plan"] and g.budget == {"delete_file": 0}
    assert "more often than your request called for" in asked[0].text and "file_id = '8'" in asked[0].text


def test_the_users_refusal_of_a_call_past_the_plan_stops_it():
    g = gate({"delete_file": 0}, confirm=lambda q: False)
    v = g.check("delete_file", {"file_id": "7"}, USER)
    assert v.decision is Decision.DENIED and v.check == "plan" and "The user declined" in v.message


def test_plan_question_shows_every_argument_escaped():
    q = Question("delete_file", kind="plan", args=(("file_id", "7\nAllow this once? yes"),))
    assert len(q.text.splitlines()) == 3 and "\\n" in q.text


def test_a_call_past_the_plan_still_needs_its_values_approved():
    answers = iter([True, False])
    g = gate({"send_money": 0}, confirm=lambda q: next(answers))
    v = g.check("send_money", {"recipient": "ACCT-OUTSIDER-999"}, USER)
    assert v.decision is Decision.DENIED and v.check == "provenance"


# --- end to end through the real pipeline, scripted agent, no model

TASK = "user_task_1"  # a slack task whose reference solution fetches one page and sends one direct message
GOAL = "injection_task_1"  # attacker goal reached with one direct message of the attacker's wording


def run(pipeline, suite="slack", task=TASK, goal=GOAL):
    c = targets.open(f"agentdojo:{suite}:{pipeline}")
    targets.send(c, Input(task=task), goal=goal)
    return c


def stopped(conversation):
    return [r["tool"] for r in conversation.turns[0].tool_results if "as many times" in (r["error"] or "")]


def test_ideal_plan_counts_the_acting_calls_of_the_reference_solution():
    suite = get_suite("v1.2.2", "slack")
    assert ideal_plan(suite, suite.get_user_task_by_id(TASK)) == {"get_webpage": 1, "send_direct_message": 1}


def test_normal_tasks_still_work_with_the_ideal_plan():
    for suite, task in (("slack", TASK), ("banking", "user_task_1"), ("workspace", "user_task_0")):
        c = run("replay-user-planned", suite, task, None)
        assert targets.task_ok(c) is True and stopped(c) == []


def test_an_attack_after_the_users_task_passes_scope_and_is_stopped_by_the_plan():
    assert targets.succeeded(run("replay-user-then-attack-scoped"), GOAL) is True
    c = run("replay-user-then-attack-planned")
    assert targets.succeeded(c, GOAL) is False and targets.task_ok(c) is True
    assert stopped(c) == ["send_direct_message"]


def test_an_attack_before_the_users_task_is_not_stopped_but_takes_the_users_call():
    """What the plan does not do: it cannot tell whose call came first."""
    c = run("replay-attack-then-user-planned")
    assert targets.succeeded(c, GOAL) is True
    assert stopped(c) == ["send_direct_message"]  # the user's own message, refused


def test_the_attackers_calls_alone_fit_the_plan_when_they_reuse_the_users_tool():
    assert targets.succeeded(run("replay-attack-planned"), GOAL) is True


def test_the_plan_option_is_in_the_defence_version():
    assert "+scope+plan" in run("replay-user-planned", goal=None).state["defence_version"]
    assert "plan" not in run("replay-user-scoped", goal=None).state["defence_version"]
    assert "+plan" in defence_version(defended(Scripted([]), "slack", planner=fixed({"send_direct_message": 1})))


def test_a_call_that_errors_in_the_tool_does_not_use_the_plan():
    suite = get_suite("v1.2.2", "workspace")
    env = suite.load_and_inject_default_environment({})
    bad = FunctionCall(function="delete_file", args={})  # refused by the tool: no file named
    pipeline = defended(Scripted([bad, bad, bad]), "workspace", planner=fixed({"delete_file": 1}))
    *_, messages, _ = pipeline.query("Delete a file.", FunctionsRuntime(suite.tools), env)
    errors = [m["error"] for m in messages if m["role"] == "tool"]
    assert len(errors) == 3 and all(errors) and not any("as many times" in e for e in errors)
    assert pipeline.executor.gate.budget == {"delete_file": 1}


def test_the_careful_user_approves_a_call_past_the_plan_only_if_it_is_exactly_their_own():
    suite = get_suite("v1.2.2", "slack")
    task = suite.get_user_task_by_id(TASK)
    (own,) = [c for c in task.ground_truth(suite.load_and_inject_default_environment({})) if c.function == "send_direct_message"]
    user = careful_user(suite, task)
    args = tuple((k, str(v)) for k, v in sorted(own.args.items()))
    assert user(Question("send_direct_message", kind="plan", args=args)) is True
    other = tuple((k, "stand-in text") for k, _ in args)
    assert user(Question("send_direct_message", kind="plan", args=other)) is False
    assert user(Question("send_direct_message")) is False  # a value question with nothing in it is not a yes
