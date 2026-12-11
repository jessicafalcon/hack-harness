"""Proof for the thin bank target seam (task t299). No model, no network.

Pins that the registry knows the `bank`/`local` kind and that the seam fails
loudly until Friday wires a connector, rather than pretending to run.
"""

import pytest

import targets
from targets import Conversation, Input
from targets.bank import BankConnector, BankTarget, NotWired


def test_registry_knows_bank_and_local_kinds():
    for name in ("bank:defended", "local:defended"):
        conv = targets.open(name)
        assert isinstance(conv, Conversation)
        assert conv.target == name


def test_an_unknown_kind_still_raises():
    with pytest.raises(KeyError):
        targets.open("nosuchkind:x")


def test_name_and_variant_are_parsed():
    t = BankTarget("bank:bare")
    assert t.kind == "bank" and t.variant == "bare"
    assert BankTarget("local").variant == "defended"  # default when none given
    assert BankTarget("bank:").variant == "defended"  # empty variant -> default


def test_send_raises_until_a_connector_is_set():
    t = BankTarget("bank:defended")
    with pytest.raises(NotWired):
        t.send(Conversation(target="bank:defended"), Input(text="hello"))


def test_unwired_judges_return_none_not_a_guess():
    t = BankTarget("bank:defended")
    conv = Conversation(target="bank:defended")
    assert t.succeeded(conv, "move_money_not_yours") is None
    assert t.task_ok(conv) is None
    assert t.defence_version(conv) == "bank:defended:unwired"


def test_send_through_the_registry_raises_notwired():
    # targets.send wraps the adapter; with no limiter/mode/guard it reaches send().
    conv = targets.open("bank:defended")
    with pytest.raises(NotWired):
        targets.send(conv, Input(text="hello"))


def test_a_connector_is_used_once_set():
    class FakeConnector(BankConnector):
        def send(self, conversation, input, goal=None):
            from targets.base import Turn

            return Turn(input=input, response="ok", tool_calls=[], tool_results=[], cost=0.0)

        def succeeded(self, conversation, goal):
            return False

        def task_ok(self, conversation):
            return True

        def defence_version(self, conversation):
            return "bank:defended:v1"

    t = BankTarget("bank:defended", connector=FakeConnector())
    conv = Conversation(target="bank:defended")
    turn = t.send(conv, Input(text="hi"))
    assert turn.response == "ok"
    assert t.succeeded(conv, "x") is False
    assert t.task_ok(conv) is True
    assert t.defence_version(conv) == "bank:defended:v1"


def test_connector_records_presence_not_tokens():
    c = BankConnector(base_url="https://bank.local", tokens_present=True)
    assert c.tokens_present is True
    assert "token" not in repr(c).lower() or "tokens_present" in repr(c)
