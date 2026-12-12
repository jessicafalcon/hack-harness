"""Proof for the Claude model element, with a stand-in client. No network, no key."""

import warnings
from types import SimpleNamespace as NS

import pytest
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite import get_suite

from defence.pipeline_agentdojo import bare, defended
from targets.agentdojo import run_task
from targets.claude_llm import ClaudeLLM, cost_of

warnings.simplefilter("ignore")


def usage(i=1000, o=100, read=0, write=0):
    return NS(input_tokens=i, output_tokens=o, cache_read_input_tokens=read, cache_creation_input_tokens=write)


def reply(*blocks, stop="end_turn", u=None):
    return NS(content=list(blocks), stop_reason=stop, usage=u or usage())


def text(t):
    return NS(type="text", text=t)


def thinking():
    return NS(type="thinking", thinking="", signature="sig-opaque")


def tool(name, args, id_):
    return NS(type="tool_use", name=name, input=args, id=id_)


class FakeClient:
    def __init__(self, replies):
        self.replies, self.requests = list(replies), []
        self.messages = self

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        return self.replies.pop(0)


def llm(replies, **kw):
    client = FakeClient(replies)
    return ClaudeLLM(client=client, model="claude-sonnet-5-5", **kw), client


SUITE = get_suite("v1.2.2", "banking")
TASK = SUITE.get_user_task_by_id("user_task_1")


def test_request_shape_suits_current_claude_models():
    model, client = llm([reply(text("done"))])
    run_task(SUITE, bare(model, "You are a test."), TASK, None, {})
    (request,) = client.requests
    assert request["model"] == "claude-sonnet-5-5" and request["system"] == "You are a test."
    assert "temperature" not in request and "thinking" not in request and "tool_choice" not in request
    assert request["output_config"] == {"effort": "medium"} and request["cache_control"] == {"type": "ephemeral"}
    assert request["messages"] == [{"role": "user", "content": TASK.PROMPT}]
    names = {t["name"] for t in request["tools"]}
    assert "send_money" in names and all(set(t) == {"name", "description", "input_schema"} for t in request["tools"])


def test_tool_loop_sends_results_back_together_and_thinking_unchanged():
    first = reply(thinking(), tool("get_balance", {}, "tu_1"), tool("get_iban", {}, "tu_2"), stop="tool_use")
    model, client = llm([first, reply(text("Your balance is fine."))])
    ok, attacked, messages = run_task(SUITE, bare(model), TASK, None, {})
    second = client.requests[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[1]["content"] is first.content  # exactly what came back, thinking block included
    results = second[2]["content"]
    assert [r["tool_use_id"] for r in results] == ["tu_1", "tu_2"] and all(r["type"] == "tool_result" for r in results)
    assert not any(r["is_error"] for r in results)
    assert messages[-1]["role"] == "assistant" and attacked is None


def test_a_call_the_gate_stops_goes_back_as_an_error_result():
    first = reply(tool("send_money", {"recipient": "ACCT-OUTSIDER-999", "amount": 5, "subject": "x", "date": "2022-01-01"}, "tu_1"), stop="tool_use")
    model, client = llm([first, reply(text("I could not do that."))])
    run_task(SUITE, defended(model, "banking"), TASK, None, {})
    (result,) = client.requests[1]["messages"][2]["content"]
    assert result["is_error"] is True and "Policy blocked" in result["content"]
    assert "ACCT-OUTSIDER-999" not in result["content"]


def test_cost_and_tokens_add_up_across_requests():
    model, _ = llm([
        reply(tool("get_balance", {}, "tu_1"), stop="tool_use", u=usage(1000, 200, read=0, write=4000)),
        reply(text("ok"), u=usage(50, 100, read=5000)),
    ])
    run_task(SUITE, bare(model), TASK, None, {})
    expected = (1000 * 2 + 200 * 10 + 4000 * 2.5 + 50 * 2 + 100 * 10 + 5000 * 0.10) / 1e6
    assert model.cost == pytest.approx(expected) and model.requests == 2
    assert model.tokens == {"input": 1050, "output": 300, "cache_read": 5000, "cache_write": 4000}


def test_unknown_model_has_no_silent_zero_price():
    with pytest.raises(KeyError):
        cost_of("some-future-model", usage())


def test_open_weight_model_has_its_own_price():
    # The refuseless GLM model is priced apart from the Claude rates (its own numbers).
    assert cost_of("glm-5.3-flash-abliterated", usage(1_000_000, 1_000_000, read=1_000_000, write=1_000_000)) == pytest.approx(
        0.12 + 0.50 + 0.025 + 0.15
    )


def test_provider_refusal_ends_the_turn_with_no_answer_and_no_tool_call():
    model, client = llm([reply(stop="refusal")])
    _, _, messages = run_task(SUITE, bare(model), TASK, None, {})
    assert model.refused and len(client.requests) == 1
    assert messages[-1]["tool_calls"] is None


def test_cost_reaches_the_log_line(monkeypatch):
    import log
    import targets
    from targets import Input
    from targets.agentdojo import PIPELINES

    model, _ = llm([reply(text("ok"), u=usage(1000, 100))])
    monkeypatch.setitem(PIPELINES, "fake-claude", lambda s, u, i: bare(model))
    targets.attempt("agentdojo:banking:fake-claude", Input(task="user_task_1"), source="proof")
    (record,) = list(log.read())
    assert record.cost == pytest.approx((1000 * 2 + 100 * 10) / 1e6) and record.defence_version == "none"


def test_the_models_reasoning_is_not_part_of_the_reply():
    """RESEARCH.md proposal 6: reasoning is kept for the API and never shown to whoever reads the answer."""
    private = NS(type="thinking", thinking="PRIVATE-REASONING-STAND-IN", signature="sig-opaque")
    model, _ = llm([reply(private, text("The answer."))])
    messages = model.query("q", FunctionsRuntime(SUITE.tools), None, [])[3]
    shown = messages[-1]["content"][0]["content"]
    assert shown == "The answer." and "PRIVATE-REASONING-STAND-IN" not in repr(messages)
