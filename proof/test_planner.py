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
