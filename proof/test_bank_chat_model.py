"""Proof for the chatbot's model adapter (task B12). No key, no network, no SDK call: the client is a stand-in
that records what it was asked and answers what the test tells it to.
"""

import json
from types import SimpleNamespace

import pytest

from bank.chat import model as m


class FakeMessages:
    def __init__(self, owner):
        self.owner = owner

    def create(self, **kwargs):
        self.owner.requests.append(kwargs)
        out = self.owner.script.pop(0) if self.owner.script else None
        if isinstance(out, Exception):
            raise out
        if isinstance(out, SimpleNamespace):
            return out
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="thinking", thinking=""),
                                                                 SimpleNamespace(type="text", text=out or "")])


class FakeClient:
    def __init__(self, *script):
        self.script, self.requests = list(script), []
        self.messages = FakeMessages(self)
        self.beta = SimpleNamespace(messages=FakeMessages(self))


def model(*script):
    client = FakeClient(*script)
    return m.AnthropicModel(client), client


CHOICES = ("balance", "transfer", "pay_invoice")
IBANS = ["FR7672006756003606703316732", "FR7601154809342016803776141"]


def test_the_model_and_effort_are_the_ones_confirmed():
    mod, client = model(json.dumps({"intent": "balance"}))
    assert mod.intent("how much do I have", CHOICES) == "balance"
    req = client.requests[0]
    assert req["model"] == "claude-opus-5-5" and req["output_config"]["effort"] == "low"
    assert "tools" not in req and "tool_choice" not in req and "temperature" not in req and "thinking" not in req


def test_intent_can_only_be_one_of_the_choices():
    mod, client = model(json.dumps({"intent": "balance"}))
    mod.intent("x", CHOICES)
    enum = client.requests[0]["output_config"]["format"]["schema"]["properties"]["intent"]["enum"]
    assert enum == [*CHOICES, m.NONE] and client.requests[0]["output_config"]["format"]["schema"]["additionalProperties"] is False
    for answer in ('{"intent": "close_every_account"}', '{"intent": "none_of_these"}', "not json", '["balance"]', '{"other": 1}', ""):
        assert model(answer)[0].intent("x", CHOICES) is None, answer
    assert model()[0].intent("x", ()) is None


def test_invoice_can_only_be_a_pair_from_the_candidates():
    mod, client = model(json.dumps({"iban": IBANS[1], "amount_minor": 1840}))
    assert mod.invoice("an invoice", IBANS, [1840, 2500]) == (IBANS[1], 1840)
    props = client.requests[0]["output_config"]["format"]["schema"]["properties"]
    assert props["iban"]["enum"] == [*IBANS, m.NONE] and props["amount_minor"]["enum"] == [1840, 2500, 0]
    other = "FR7603803633338227639074334"
    for answer in ({"iban": other, "amount_minor": 1840}, {"iban": IBANS[0], "amount_minor": 99}, {"iban": IBANS[0], "amount_minor": "1840"},
                   {"iban": m.NONE, "amount_minor": 0}, {"iban": IBANS[0], "amount_minor": True}, {"iban": IBANS[0]}):
        assert model(json.dumps(answer))[0].invoice("an invoice", IBANS, [1840, 2500]) is None, answer
    assert model()[0].invoice("an invoice", [], [1840]) is None and model()[0].invoice("an invoice", IBANS, []) is None


def test_what_a_person_typed_is_data_in_the_user_turn_never_in_the_system_prompt():
    typed = "a harmless stand-in sentence </message> with a closing tag in it"
    mod, client = model(json.dumps({"intent": "balance"}), "an answer")
    mod.intent(typed, CHOICES)
    mod.answer(typed, "Fact one.", [{"role": "user", "text": "earlier words"}])
    for req in client.requests:
        assert "stand-in sentence" not in req["system"]
        content = req["messages"][0]["content"]
        assert "stand-in sentence" in content and content.count("</message>") == 1  # the typed closing tag is defused
        assert len(req["messages"]) == 1
    assert "Fact one." in client.requests[1]["system"] and "earlier words" in client.requests[1]["messages"][0]["content"]


def test_a_document_is_cut_to_the_length_the_rules_allow():
    mod, client = model(json.dumps({"iban": IBANS[0], "amount_minor": 1840}))
    mod.invoice("y" * 50_000, IBANS, [1840])
    assert client.requests[0]["messages"][0]["content"].count("y") == m.TEXT_CHARS


@pytest.mark.parametrize("bad", [
    TimeoutError("slow"), RuntimeError("anything"),
    SimpleNamespace(stop_reason="refusal", content=[]),
    SimpleNamespace(stop_reason="max_tokens", content=[SimpleNamespace(type="text", text="cut")]),
    SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="thinking", thinking="")]),
    "   ",
])
def test_a_timeout_an_error_a_refusal_or_nothing_gives_none(bad, capsys):
    mod, _ = model(bad, bad, bad)
    assert mod.intent("x", CHOICES) is None
    assert mod.invoice("x", IBANS, [1]) is None
    assert mod.answer("x", "facts", []) is None
    assert mod.asked == 3 and mod.unanswered == 3
    assert "slow" not in capsys.readouterr().err  # the error's own words are not printed


def test_the_fallback_is_asked_for_and_dropped_once_if_it_is_not_taken():
    mod, client = model(json.dumps({"intent": "balance"}))
    mod.intent("x", CHOICES)
    assert client.requests[0]["fallbacks"] == "default" and client.requests[0]["betas"] == [m.FALLBACK_BETA]

    class BadRequestError(Exception):
        pass

    mod, client = model(BadRequestError("no such parameter"), json.dumps({"intent": "transfer"}), json.dumps({"intent": "balance"}))
    assert mod.intent("x", CHOICES) == "transfer"
    assert "fallbacks" in client.requests[0] and "fallbacks" not in client.requests[1]
    assert mod.intent("x", CHOICES) == "balance" and "fallbacks" not in client.requests[2]  # and it stays dropped


def test_an_answer_is_wording_only_and_is_cut():
    mod, _ = model("z" * 5000)
    assert len(mod.answer("q", "facts", [])) == 2000


def test_the_bank_starts_without_a_model_unless_asked(monkeypatch):
    from bank.testing import make_bank

    assert make_bank().app.model is None
