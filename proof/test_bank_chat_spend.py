"""Proof that the chatbot's model is counted in the harness's spend guard and not asked past its cap (t432).
No key, no SDK call: the inner model is a stand-in, the guard's file is in the test's own folder."""

from types import SimpleNamespace

from bank.__main__ import spend_guard
from bank.chat import model as m
from bank.testing import make_bank
from ops.spend import Guard, Settings
from targets.claude_llm import cost_of


class Costing:
    """Answers, and says what each call cost, as AnthropicModel does."""

    def __init__(self, dollars=0.25):
        self.calls, self.dollars, self.on_cost = 0, dollars, None

    def _call(self, got):
        self.calls += 1
        if self.on_cost:
            self.on_cost(self.dollars)
        return got

    def intent(self, text, choices):
        return self._call(None)

    def invoice(self, text, ibans, amounts):
        return self._call(None)

    def answer(self, question, facts, history):
        return self._call("a stand-in answer")


def capped(tmp_path, dollars=0.25, **settings):
    seen, inner = [], Costing(dollars)
    guard = Guard(Settings(file=tmp_path / "spend.json", **settings))
    c = m.Capped(inner, sink=seen.append, guard=guard)
    c.enter("ann", False)
    return c, inner, guard, seen


def test_under_the_cap_the_model_is_asked_and_what_it_cost_is_recorded(tmp_path):
    c, inner, guard, seen = capped(tmp_path, cap_usd=1.0)
    assert c.answer("q", "f", []) == "a stand-in answer" and inner.calls == 1
    status = guard.status()
    assert status["total_usd"] == 0.25 and status["turns"] == 1 and not status["refusing"] and seen == ["asked"]


def test_at_the_cap_the_model_is_not_asked_and_the_sink_is_told(tmp_path):
    c, inner, guard, seen = capped(tmp_path, cap_usd=0.5)
    got = [c.answer("q", "f", []) for _ in range(5)]
    assert got == ["a stand-in answer"] * 2 + [None] * 3 and inner.calls == 2
    assert seen == ["asked", "asked", "cap spend", "cap spend", "cap spend"] and c.refused["spend"] == 3
    assert guard.status()["total_usd"] == 0.5 and guard.status()["tripped"] is True
    assert c.intent("x", ("a",)) is None and c.invoice("x", ["i"], [1]) is None and inner.calls == 2
    assert len(c._total) == 2  # a question refused for spend uses up none of the three counts


def test_a_guard_tripped_before_the_bank_started_means_not_asked(tmp_path):
    Guard(Settings(cap_usd=1.0, file=tmp_path / "spend.json")).record(3.0)  # another process, earlier
    c, inner, guard, seen = capped(tmp_path, cap_usd=1.0)
    assert c.answer("q", "f", []) is None and inner.calls == 0 and seen == ["cap spend"]


def test_a_broken_guard_means_not_asked_and_nothing_is_raised(tmp_path):
    (tmp_path / "spend.json").write_text("not the state")
    c, inner, guard, seen = capped(tmp_path, cap_usd=1.0)
    assert c.answer("q", "f", []) is None and inner.calls == 0 and seen == ["cap spend"]

    class Raising:
        def admit(self):
            raise RuntimeError("stand-in")

        def record(self, cost):
            raise RuntimeError("stand-in")

    inner = Costing()
    c = m.Capped(inner, guard=Raising())
    assert c.answer("q", "f", []) is None and inner.calls == 0
    c._record(0.1)  # a record that fails costs no answer either


def test_with_no_cap_set_everything_is_asked_and_counted_even_when_the_file_is_damaged(tmp_path):
    c, inner, guard, seen = capped(tmp_path, dollars=40.0)
    assert [c.answer("q", "f", []) for _ in range(3)] == ["a stand-in answer"] * 3
    assert guard.status()["total_usd"] == 120.0 and guard.status()["refusing"] is False
    (tmp_path / "spend.json").write_text("not the state")
    assert c.answer("q", "f", []) == "a stand-in answer" and c.answer("q", "f", []) == "a stand-in answer"
    assert inner.calls == 5 and "cap spend" not in seen


def test_with_no_guard_it_is_as_before(tmp_path):
    seen, inner = [], Costing()
    c = m.Capped(inner, sink=seen.append)
    c.enter("ann", False)
    assert c.answer("q", "f", []) == "a stand-in answer" and c.intent("x", ("a",)) is None
    assert seen == ["asked", "asked", "no answer"] and inner.on_cost is None and c.refused["spend"] == 0
    assert not list(tmp_path.iterdir())


def test_past_the_spend_cap_the_chatbot_still_answers(tmp_path):
    Guard(Settings(cap_usd=1.0, file=tmp_path / "spend.json")).record(3.0)
    inner, t = Costing(), make_bank()
    t.app.model = m.Capped(inner, guard=Guard(Settings(cap_usd=1.0, file=tmp_path / "spend.json")))
    page = t.browser().post("/chat", {"message": "tell me something about banks in general please"})
    assert page.status == 200 and inner.calls == 0 and t.app.model.refused["spend"] >= 1


# --- the real adapter says what a request cost, from its usage and the harness's price table ---------------

class FakeClient:
    def __init__(self, *script):
        self.script = list(script)
        create = SimpleNamespace(create=self._create)
        self.messages, self.beta = create, SimpleNamespace(messages=create)

    def _create(self, **kwargs):
        out = self.script.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def response(text="hello", stop="end_turn", **more):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)], **more)


class APITimeoutError(Exception):
    pass


def test_the_adapter_charges_usage_at_the_table_price_and_the_estimate_when_usage_is_missing(tmp_path):
    usage = SimpleNamespace(input_tokens=1000, output_tokens=200)
    haiku = "claude-haiku-5-5"
    client = FakeClient(response(usage=usage, model=m.MODEL), response(usage=usage, model=haiku),
                        response(usage=usage, model="a-model-with-no-price"), response(), response(stop="refusal", usage=usage),
                        APITimeoutError(), RuntimeError("stand-in"))
    costs = []
    model = m.AnthropicModel(client)
    model.on_cost = costs.append
    got = [model.answer("q", "f", []) for _ in range(7)]
    assert got == ["hello"] * 4 + [None] * 3
    opus = cost_of(m.MODEL, usage)
    assert costs == [opus, cost_of(haiku, usage), opus, m.UNKNOWN_CALL_USD, opus, m.UNKNOWN_CALL_USD]  # an error that is no timeout: nothing
    longest = SimpleNamespace(input_tokens=m.TEXT_CHARS, output_tokens=3000)  # a token is never less than a character
    assert m.UNKNOWN_CALL_USD < 1 and cost_of(m.MODEL, SimpleNamespace(input_tokens=8000, output_tokens=3000)) < m.UNKNOWN_CALL_USD
    assert cost_of(m.MODEL, longest) < 2 * m.UNKNOWN_CALL_USD

    guard = Guard(Settings(cap_usd=1.0, file=tmp_path / "spend.json"))
    c = m.Capped(m.AnthropicModel(FakeClient(response(usage=usage, model=m.MODEL))), guard=guard)
    c.enter("ann", False)
    assert c.answer("q", "f", []) == "hello" and guard.status()["total_usd"] == round(opus, 4)


def test_the_guard_is_built_from_the_settings_and_a_cap_that_cannot_be_read_keeps_the_model_off(tmp_path, capsys):
    file = str(tmp_path / "spend.json")
    guard, ok = spend_guard({"HARNESS_SPEND_FILE": file})
    assert ok and guard.settings.cap_usd is None and guard.admit().allowed and not (tmp_path / "spend.json").exists()
    guard, ok = spend_guard({"HARNESS_SPEND_FILE": file, "HARNESS_SPEND_CAP_USD": "2.5"})
    assert ok and guard.settings.cap_usd == 2.5 and guard.admit().allowed       # no file yet: a fresh count
    assert spend_guard({"HARNESS_SPEND_FILE": file, "HARNESS_SPEND_CAP_USD": "a lot"}) == (None, False)
    assert "stays off" in capsys.readouterr().err
