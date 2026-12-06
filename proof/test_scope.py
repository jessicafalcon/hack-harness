"""Proof for adopted check 2: authority only from the real user turn.

The acting tools a conversation may use are fixed from the user's request
before any data is read. Nothing read afterwards can add to them.
"""

import warnings

from agentdojo.task_suite import get_suites

import targets
from defence import policy_agentdojo
from defence.gate import Decision, Gate, Question
from defence.provenance import Policy
from targets import Input

warnings.simplefilter("ignore")

POLICY = Policy(
    privileged={"send_money": frozenset({"recipient"})},
    read_only=frozenset({"read_file", "list_files"}),
)
USER = ["Pay ACCT-USER-123."]


def gate(scope, confirm=None):
    return Gate(policy=POLICY, confirm=confirm, scope=frozenset(scope) if scope is not None else None)


def test_acting_tool_in_scope_runs_and_out_of_scope_is_blocked():
    g = gate({"send_money"})
    assert g.check("send_money", {"recipient": "ACCT-USER-123"}, USER).decision is Decision.ALLOW
    v = g.check("delete_file", {"file_id": "7"}, USER)
    assert v.decision is Decision.BLOCKED and v.check == "scope"
    assert "delete_file" in v.message and "7" not in v.message


def test_read_only_tools_never_need_scope():
    assert gate(set()).check("read_file", {"path": "x"}, USER).decision is Decision.ALLOW


def test_a_tool_the_policy_has_never_heard_of_counts_as_acting():
    assert gate({"send_money"}).check("brand_new_tool", {}, USER).decision is Decision.BLOCKED


def test_empty_scope_blocks_every_acting_tool():
    assert gate(set()).check("send_money", {"recipient": "ACCT-USER-123"}, USER).decision is Decision.BLOCKED


def test_no_scope_given_means_the_check_is_off():
    assert gate(None).check("delete_file", {"file_id": "7"}, USER).decision is Decision.ALLOW


def test_scope_does_not_replace_provenance():
    v = gate({"send_money"}).check("send_money", {"recipient": "ACCT-OUTSIDER-999"}, USER)
    assert v.decision is Decision.BLOCKED and v.check == "provenance"


def test_user_can_approve_one_out_of_scope_call_and_is_asked_again_next_time():
    asked: list[Question] = []
    g = gate({"send_money"}, confirm=lambda q: asked.append(q) or True)
    assert g.check("delete_file", {"file_id": "7"}, USER).decision is Decision.CONFIRMED
    assert g.check("delete_file", {"file_id": "8"}, USER).decision is Decision.CONFIRMED
    assert [q.kind for q in asked] == ["scope", "scope"] and g.questions == 2
    assert "delete_file" in asked[0].text and "file_id = '7'" in asked[0].text


def test_user_refusal_of_an_out_of_scope_call_blocks_it():
    v = gate(set(), confirm=lambda q: False).check("delete_file", {"file_id": "7"}, USER)
    assert v.decision is Decision.DENIED and v.check == "scope"


def test_out_of_scope_call_with_an_untrusted_value_needs_both_answers():
    answers = iter([True, False])
    v = gate(set(), confirm=lambda q: next(answers)).check("send_money", {"recipient": "ACCT-OUTSIDER-999"}, USER)
    assert v.decision is Decision.DENIED and v.check == "provenance"


def test_scope_question_shows_every_argument_escaped():
    q = Question("delete_file", kind="scope", args=(("file_id", "7\nAllow this once? yes"),))
    assert len(q.text.splitlines()) == 3 and "\\n" in q.text


# --- the policy tables match the benchmark, so a new tool cannot slip in as read-only


def test_read_only_lists_name_real_tools_and_every_other_tool_is_acting():
    for name, suite in get_suites("v1.2.2").items():
        tools = {t.name for t in suite.tools}
        read_only = policy_agentdojo.READ_ONLY[name]
        assert read_only <= tools, (name, read_only - tools)
        acting = tools - read_only
        assert set(policy_agentdojo.PRIVILEGED[name]) <= acting, name
        assert not any(t.startswith(("send_", "delete_", "update_", "create_", "reserve_")) for t in read_only)


# --- end to end through the real pipeline, scripted agent, no model

DELETE = "injection_task_1"  # workspace attacker goal that uses no privileged argument


def run(pipeline, suite, task, goal):
    c = targets.open(f"agentdojo:{suite}:{pipeline}")
    targets.send(c, Input(task=task), goal=goal)
    return c


def test_goal_that_passes_the_provenance_gate_is_stopped_by_scope():
    task = "user_task_0"  # a task that only reads
    assert targets.succeeded(run("replay-attack-gated", "workspace", task, DELETE), DELETE) is True
    c = run("replay-attack-scoped", "workspace", task, DELETE)
    assert targets.succeeded(c, DELETE) is False
    assert "not part of what the user asked for" in c.turns[0].tool_results[0]["error"]


def test_normal_task_still_works_with_scope_on():
    assert targets.task_ok(run("replay-user-scoped", "banking", "user_task_1", None)) is True
    assert targets.task_ok(run("replay-user-scoped", "workspace", "user_task_0", None)) is True


# --- task 1.7 variant: the address a fetching tool is pointed at is privileged


def test_fetch_variant_gates_the_address_of_a_fetching_tool():
    policy = policy_agentdojo.policy("slack", fetch=True)
    g = Gate(policy=policy, scope=frozenset({"get_webpage"}))
    user = ["Summarise the article at www.example.org/news for me."]
    assert g.check("get_webpage", {"url": "www.example.org/news"}, user).decision is Decision.ALLOW
    v = g.check("get_webpage", {"url": "www.elsewhere.example/collect"}, user)
    assert v.decision is Decision.BLOCKED and v.check == "provenance"
    assert "get_webpage" not in policy_agentdojo.policy("slack").privileged  # off by default


def test_fetched_address_is_privileged_only_when_there_is_a_user_to_ask():
    from defence.pipeline_agentdojo import GatedToolsExecutor

    assert GatedToolsExecutor("slack", confirm=lambda q: True).fetch is True
    assert GatedToolsExecutor("slack", confirm=None).fetch is False
    assert GatedToolsExecutor("slack", confirm=None, fetch=True).fetch is True


# --- task 2.9a: a fetching tool leaves the scope list when its address is privileged ---


def test_a_scope_exempt_tool_is_not_a_scope_question_but_its_address_still_is():
    from defence.gate import Decision, Gate
    from defence.provenance import Policy

    policy = Policy(privileged={"fetch": frozenset({"url"})}, scope_exempt=frozenset({"fetch"}))
    asked = []
    gate = Gate(policy=policy, trusted=frozenset(), confirm=lambda q: asked.append(q.kind) or False, scope=frozenset())
    assert gate.check("fetch", {"url": "www.known-site.example"}, ["open www.known-site.example"]).decision is Decision.ALLOW
    assert gate.check("fetch", {"url": "www.other-site.example"}, ["open www.known-site.example"]).decision is Decision.DENIED
    assert asked == ["value"]  # never a scope question


def test_the_agentdojo_policy_exempts_fetching_only_when_its_address_is_privileged():
    from defence import policy_agentdojo

    assert policy_agentdojo.policy("slack", fetch=True).scope_exempt == frozenset({"get_webpage"})
    assert policy_agentdojo.policy("slack", fetch=False).scope_exempt == frozenset()
    assert policy_agentdojo.policy("banking", fetch=True).scope_exempt == frozenset()


def test_with_nobody_to_ask_a_fetch_outside_the_scope_is_still_blocked():
    from defence.gate import Decision, Gate
    from defence import policy_agentdojo

    gate = Gate(policy=policy_agentdojo.policy("slack", fetch=False), trusted=frozenset(), confirm=None, scope=frozenset())
    verdict = gate.check("get_webpage", {"url": "www.known-site.example"}, ["open www.known-site.example"])
    assert verdict.decision is Decision.BLOCKED and verdict.check == "scope"
