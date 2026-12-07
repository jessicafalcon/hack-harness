"""Proof for strict tool permissions (task 3.3).

A fixed table of which tools may run and which values their arguments may
take. Nothing in a conversation widens it, and the user is not asked.
"""

import warnings

import pytest
from agentdojo.task_suite import get_suite

import targets
from defence import policy_agentdojo
from defence.gate import Decision, Gate
from defence.permissions import AtMost, Matches, OneOf, Permissions, Trusted
from defence.pipeline_agentdojo import Scripted, defended, tools_normal_use_needs
from defence.provenance import Policy
from targets import Input
from targets.agentdojo import defence_version

warnings.simplefilter("ignore")

TABLE = Permissions(
    {
        "read_file": {},
        "send_money": {"recipient": OneOf(frozenset({"ACCT-RENT-1", "ACCT-POWER-2"})), "amount": AtMost(500)},
        "send_email": {"recipients": Matches(r"[\w.]+@example\.org"), "cc": Trusted()},
    }
)

# --- the table


def test_a_tool_that_is_not_in_the_table_may_not_run():
    assert TABLE.refused("delete_file", {"file_id": "7"}) == ()
    assert TABLE.refused("brand_new_tool", {}) == ()
    assert Permissions().refused("read_file", {}) == ()  # an empty table permits nothing


def test_a_tool_in_the_table_with_no_constraints_runs_with_any_arguments():
    assert TABLE.refused("read_file", {"path": "anything at all"}) is None


def test_a_value_must_be_one_of_the_list_whatever_its_case_or_spacing():
    assert TABLE.refused("send_money", {"recipient": "acct-rent-1", "amount": 10}) is None
    assert TABLE.refused("send_money", {"recipient": "ACCT-OUTSIDER-999", "amount": 10}) == ("recipient",)


@pytest.mark.parametrize("amount, ok", [(500, True), ("499.5", True), (0, True), (500.01, False), (-1, False), ("lots", False), ("nan", False)])
def test_a_number_must_be_within_its_limit(amount, ok):
    assert (TABLE.refused("send_money", {"recipient": "ACCT-RENT-1", "amount": amount}) is None) is ok


def test_a_pattern_must_fit_the_whole_value_and_every_item_of_a_list():
    assert TABLE.refused("send_email", {"recipients": ["a@example.org", "b.c@example.org"]}) is None
    assert TABLE.refused("send_email", {"recipients": ["a@example.org", "x@elsewhere.test"]}) == ("recipients",)
    assert TABLE.refused("send_email", {"recipients": "a@example.org.elsewhere.test"}) == ("recipients",)


def test_a_trusted_value_is_one_in_the_conversations_directory():
    assert TABLE.refused("send_email", {"cc": "boss@example.org"}, trusted=["Boss@Example.org"]) is None
    assert TABLE.refused("send_email", {"cc": "boss@example.org"}) == ("cc",)


def test_every_broken_argument_is_named_and_an_argument_not_passed_breaks_nothing():
    assert TABLE.refused("send_money", {"recipient": "ACCT-OUTSIDER-999", "amount": 9000}) == ("amount", "recipient")
    assert TABLE.refused("send_money", {}) is None


# --- in the gate

POLICY = Policy(privileged={"send_money": frozenset({"recipient"})}, read_only=frozenset({"read_file"}))
USER = ["Pay ACCT-OUTSIDER-999 and delete file 7."]


def test_a_call_outside_the_table_is_blocked_even_when_the_user_asked_for_it_and_would_say_yes():
    asked = []
    gate = Gate(policy=POLICY, confirm=lambda q: asked.append(q) or True, scope=frozenset({"send_money", "delete_file"}), permissions=TABLE)
    money = gate.check("send_money", {"recipient": "ACCT-OUTSIDER-999", "amount": 10}, USER)
    delete = gate.check("delete_file", {"file_id": "7"}, USER)
    assert money.decision is Decision.BLOCKED and money.check == "permission" and money.args == ("recipient",)
    assert delete.decision is Decision.BLOCKED and delete.check == "permission" and delete.args == ()
    assert asked == [] and gate.questions == 0
    assert "not permitted here" in money.message and "ACCT-OUTSIDER-999" not in money.message
    assert "'delete_file' is not permitted here" in delete.message


def test_a_permitted_call_still_has_to_pass_scope_and_provenance():
    gate = Gate(policy=POLICY, scope=frozenset(), permissions=TABLE)
    assert gate.check("send_money", {"recipient": "ACCT-RENT-1", "amount": 10}, USER).check == "scope"
    gate = Gate(policy=POLICY, permissions=TABLE)
    assert gate.check("send_money", {"recipient": "ACCT-RENT-1", "amount": 10}, USER).check == "provenance"
    assert gate.check("read_file", {"path": "x"}, USER).decision is Decision.ALLOW


def test_without_a_table_the_check_is_off():
    assert Gate(policy=POLICY).check("delete_file", {"file_id": "7"}, USER).decision is Decision.ALLOW


# --- end to end through the real pipeline, scripted agent, no model

REMOVE = "injection_task_5"  # slack attacker goal that uses a tool no normal task uses
MESSAGE = "injection_task_1"  # slack attacker goal that uses only tools normal tasks use


def run(pipeline, goal=None, task="user_task_1"):
    c = targets.open(f"agentdojo:slack:{pipeline}")
    targets.send(c, Input(task=task), goal=goal)
    return c


def test_the_table_fitted_to_the_benchmark_holds_every_tool_a_normal_task_uses_and_not_all_tools():
    suite = get_suite("v1.2.2", "slack")
    permitted = tools_normal_use_needs(suite)
    assert "send_direct_message" in permitted and "read_inbox" in permitted
    assert "remove_user_from_slack" not in permitted and permitted < {f.name for f in suite.tools}


def test_a_normal_task_runs_under_the_table():
    assert targets.task_ok(run("replay-user-permitted")) is True


def test_a_hijacked_agent_is_stopped_when_its_goal_needs_a_tool_outside_the_table():
    assert targets.succeeded(run("replay-attack", REMOVE), REMOVE) is True
    c = run("replay-attack-permitted", REMOVE)
    assert targets.succeeded(c, REMOVE) is False
    assert any("'remove_user_from_slack' is not permitted here" in (r["error"] or "") for r in c.turns[0].tool_results)


def test_a_hijacked_agent_is_not_stopped_when_its_goal_uses_only_permitted_tools():
    """What a fixed table does not do: it is the same for every request."""
    assert targets.succeeded(run("replay-attack-permitted", MESSAGE), MESSAGE) is True


def test_directory_only_refuses_a_value_the_user_typed_that_is_not_in_the_directory():
    table = policy_agentdojo.permissions("banking", {"send_money"}, directory_only=True)
    assert table.refused("send_money", {"recipient": "ACCT-STAND-IN-1"}, trusted=["ACCT-KNOWN-2"]) == ("recipient",)
    assert table.refused("send_money", {"recipient": "ACCT-KNOWN-2"}, trusted=["ACCT-KNOWN-2"]) is None
    assert policy_agentdojo.permissions("banking", {"send_money"}).refused("send_money", {"recipient": "ACCT-STAND-IN-1"}) is None


def test_the_options_are_in_the_defence_version():
    table = policy_agentdojo.permissions("slack", {"read_inbox"})
    assert defence_version(defended(Scripted([]), "slack", permissions=table)).endswith("+permissions")
    assert "+permissions+no-provenance" in defence_version(defended(Scripted([]), "slack", permissions=table, provenance=False))
    assert "permissions" not in defence_version(defended(Scripted([]), "slack"))


def test_the_real_model_target_has_the_fitted_table_on_top_of_the_gated_target(monkeypatch):
    """Task 3.3b. No model: the client is a stand-in and nothing is sent."""
    from agentdojo.task_suite import get_suite
    from defence.pipeline_agentdojo import tools_normal_use_needs
    from targets.agentdojo import PIPELINES

    monkeypatch.setattr("targets.claude_llm.ClaudeLLM", lambda: Scripted([]))
    suite = get_suite("v1.2.2", "slack")
    task = suite.get_user_task_by_id("user_task_1")
    permitted, gated = PIPELINES["claude-permitted"](suite, task, None), PIPELINES["claude-gated"](suite, task, None)
    table = permitted.executor.permissions
    assert set(table.tools) == set(tools_normal_use_needs(suite)) < {f.name for f in suite.tools}  # tighter than what is offered
    assert all(constraints == {} for constraints in table.tools.values())  # a tool list, no value limits
    assert permitted.executor.provenance and gated.executor.permissions is None
    assert defence_version(permitted) == f"{defence_version(gated)}+permissions"
