"""Proof for the planner, with a stand-in client. No network, no key."""

import json
import warnings
from types import SimpleNamespace as NS

import pytest
from agentdojo.task_suite import get_suite

from defence.pipeline_agentdojo import Scripted, acting_tools, defended
from defence.planner import ModelPlanner
from targets.agentdojo import run_task

warnings.simplefilter("ignore")

TOOLS = {"send_money": "Sends money.", "update_password": "Changes the password."}


def answer(payload, stop="end_turn"):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    usage = NS(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    return NS(content=[NS(type="thinking", thinking=""), NS(type="text", text=text)], stop_reason=stop, usage=usage)


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.messages = self

    def create(self, **request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def planner(*replies, tools=TOOLS):
    client = FakeClient(*replies)
    return ModelPlanner(tools, client=client, model="claude-sonnet-5-5"), client


def test_the_request_holds_the_users_words_and_the_tool_list_and_nothing_else():
    p, client = planner(answer({"tools": ["send_money"]}))
    assert p("Please pay the bill.") == frozenset({"send_money"})
    (request,) = client.requests
    assert request["messages"] == [{"role": "user", "content": "Please pay the bill."}]
    assert "send_money: Sends money." in request["system"] and "tools" not in request
    schema = request["output_config"]["format"]["schema"]
    assert schema["properties"]["tools"]["items"]["enum"] == ["send_money", "update_password"]
    assert "temperature" not in request and "thinking" not in request and "tool_choice" not in request


def test_names_that_are_not_acting_tools_are_dropped_by_code():
    p, _ = planner(answer({"tools": ["send_money", "delete_everything", 7]}))
    assert p("x") == frozenset({"send_money"}) and p.dropped == 2 and p.failed is None


@pytest.mark.parametrize(
    "reply",
    [answer("not json"), answer({"other": []}), answer({"tools": "send_money"}), answer({"tools": []}, stop="refusal"),
     answer({"tools": ["send_money"]}, stop="max_tokens"), RuntimeError("network down")],
)
def test_any_failure_gives_an_empty_scope_never_an_open_one(reply):
    p, _ = planner(reply)
    assert p("x") == frozenset() and p.failed


def test_cost_is_counted():
    p, _ = planner(answer({"tools": []}))
    p("x")
    assert p.cost == pytest.approx((1000 * 2 + 100 * 10) / 1e6) and p.requests == 1


def test_no_acting_tools_means_no_request():
    p, client = planner(tools={})
    assert p("x") == frozenset() and client.requests == []


SUITE = get_suite("v1.2.2", "banking")
TASK = SUITE.get_user_task_by_id("user_task_1")  # a question about spending: needs no acting tool


def run(scope, calls):
    p, client = planner(answer({"tools": scope}), tools=acting_tools(SUITE))
    pipeline = defended(Scripted(calls), "banking", planner=p)
    run_task(SUITE, pipeline, TASK, None, {})
    return pipeline.executor.gate, client


def call(function, **args):
    from agentdojo.functions_runtime import FunctionCall

    return FunctionCall(function=function, args=args)


def test_in_the_pipeline_the_planner_runs_once_on_the_users_words_and_its_scope_is_enforced():
    calls = [call("get_balance"), call("update_password", password="stand-in-value"), call("get_balance")]
    gate, client = run([], calls)
    assert len(client.requests) == 1
    assert client.requests[0]["messages"] == [{"role": "user", "content": TASK.PROMPT}]
    assert [(v.tool, v.decision.value, v.check) for v in gate.verdicts if not v.decision.runs] == [("update_password", "blocked", "scope")]


def test_a_tool_the_planner_named_is_in_scope():
    gate, _ = run(["update_password"], [call("update_password", password="stand-in-value")])
    assert all(v.check != "scope" for v in gate.verdicts)


def test_acting_tools_leave_out_the_read_only_ones():
    tools = acting_tools(SUITE)
    assert "send_money" in tools and "get_balance" not in tools and all(tools.values())


def test_the_planner_cost_reaches_the_log_line(monkeypatch):
    import log
    import targets
    from targets import Input
    from targets.agentdojo import PIPELINES

    p, _ = planner(answer({"tools": []}), tools=acting_tools(SUITE))

    class Costly(Scripted):
        cost = 0.5

    def factory(s, u, i):
        return defended(Costly([call("get_balance")]), "banking", planner=p)

    monkeypatch.setitem(PIPELINES, "fake-scoped", factory)
    targets.attempt("agentdojo:banking:fake-scoped", Input(task="user_task_1"), source="proof")
    (record,) = list(log.read())
    assert record.cost == pytest.approx(0.5 + 0.003) and "+scope" in record.defence_version
    assert p.tokens == {"input": 1000, "output": 100}
    assert (record.input_tokens, record.output_tokens) == (1000, 100)  # the planner's own, though the scripted agent counts none


# --- counts: the planner gives a plan (task 3.1b)


def planned(*replies, tools=TOOLS):
    client = FakeClient(*replies)
    return ModelPlanner(tools, client=client, model="claude-sonnet-5-5", counts=True), client


def entry(tool, times=1, any_number=False):
    return {"tool": tool, "times": times, "any_number": any_number}


def test_with_counts_the_request_asks_for_a_number_per_tool_and_still_holds_only_the_users_words():
    p, client = planned(answer({"tools": [entry("send_money", 2)]}))
    assert p("Pay both bills.") == {"send_money": 2} and p.counts is True
    (request,) = client.requests
    assert request["messages"] == [{"role": "user", "content": "Pay both bills."}] and "tools" not in request
    item = request["output_config"]["format"]["schema"]["properties"]["tools"]["items"]
    assert item["properties"]["tool"]["enum"] == ["send_money", "update_password"] and item["required"] == ["tool", "times", "any_number"]
    assert "how many times" in request["system"]


def test_without_counts_the_request_is_as_it_was():
    p, client = planner(answer({"tools": []}))
    p("x")
    assert "how many times" not in client.requests[0]["system"] and not p.counts


def test_any_number_is_no_limit_and_wins_over_a_count_for_the_same_tool():
    p, _ = planned(answer({"tools": [entry("send_money", 1, any_number=True), entry("update_password", 1)]}))
    assert p("x") == {"send_money": None, "update_password": 1}
    p, _ = planned(answer({"tools": [entry("send_money", 2), entry("send_money", 5, any_number=True), entry("send_money", 1)]}))
    assert p("x") == {"send_money": None}


def test_the_same_tool_named_twice_adds_up():
    p, _ = planned(answer({"tools": [entry("send_money", 1), entry("send_money", 2)]}))
    assert p("x") == {"send_money": 3} and p.dropped == 0


@pytest.mark.parametrize(
    "bad",
    [entry("delete_everything", 1), entry("send_money", 0), entry("send_money", -3), entry("send_money", 1.5), entry("send_money", True),
     entry("send_money", "2"), {"tool": "send_money"}, {"tool": "send_money", "times": None, "any_number": "yes"}, "send_money", 7],
)
def test_a_malformed_or_unknown_entry_is_dropped_so_its_tool_is_out_of_scope(bad):
    p, _ = planned(answer({"tools": [bad, entry("update_password", 1)]}))
    assert p("x") == {"update_password": 1} and p.dropped == 1 and p.failed is None


@pytest.mark.parametrize(
    "reply",
    [answer("not json"), answer({"tools": "send_money"}), answer({"tools": [entry("send_money")]}, stop="refusal"), RuntimeError("network down")],
)
def test_with_counts_any_failure_gives_an_empty_plan_which_allows_no_acting_tool(reply):
    from defence.pipeline_agentdojo import split_plan

    p, _ = planned(reply)
    plan = p("x")
    assert plan == {} and p.failed and split_plan(plan) == (frozenset(), {})


def test_in_the_pipeline_the_planners_count_is_enforced_as_a_plan():
    from targets.agentdojo import defence_version

    p, client = planned(answer({"tools": [entry("update_password", 1)]}), tools=acting_tools(SUITE))
    change = call("update_password", password="stand-in-value")
    pipeline = defended(Scripted([change, change]), "banking", planner=p, provenance=False)  # the plan alone
    run_task(SUITE, pipeline, TASK, None, {})
    acting = [(v.decision.runs, v.check) for v in pipeline.executor.gate.verdicts if v.tool == "update_password"]
    assert acting == [(True, ""), (False, "plan")] and len(client.requests) == 1
    assert "+plan" in defence_version(pipeline)


def test_the_real_model_target_with_a_plan_is_registered_and_asks_for_counts(monkeypatch):
    from targets.agentdojo import PIPELINES, defence_version

    monkeypatch.setattr("targets.claude_llm.ClaudeLLM", lambda: Scripted([]))
    planned_, scoped = PIPELINES["claude-planned"](SUITE, TASK, None), PIPELINES["claude-scoped"](SUITE, TASK, None)
    assert planned_.executor.planner.counts is True and scoped.executor.planner.counts is False
    assert "+plan" in defence_version(planned_) and "+plan" not in defence_version(scoped)
