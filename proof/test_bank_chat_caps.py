"""Proof for the three counts on the chatbot's model (t408). The model is a stand-in that counts its calls."""

from bank.chat import model as m
from bank.testing import make_bank


class Counting:
    def __init__(self):
        self.calls = 0

    def intent(self, text, choices):
        self.calls += 1
        return None

    def invoice(self, text, ibans, amounts):
        self.calls += 1
        return None

    def answer(self, question, facts, history):
        self.calls += 1
        return "a stand-in answer"


class Clock:
    def __init__(self):
        self.now = 5_000_000.0

    def __call__(self):
        return self.now


def capped():
    clock, inner = Clock(), Counting()
    return m.Capped(inner, clock), inner, clock


def test_one_asker_gets_fifteen_in_ten_minutes_and_more_when_they_are_old():
    c, inner, clock = capped()
    c.enter("ann", False)
    got = [c.answer("q", "f", []) for _ in range(m.PER_ASKER + 5)]
    assert got.count("a stand-in answer") == m.PER_ASKER and got[-1] is None and inner.calls == m.PER_ASKER
    c.enter("bob", False)
    assert c.answer("q", "f", []) == "a stand-in answer"          # another user has their own
    clock.now += m.PER_ASKER_SECONDS + 1
    c.enter("ann", False)
    assert c.answer("q", "f", []) == "a stand-in answer" and c.refused["asker"] == 5


def test_all_visitors_together_get_twenty_a_minute_and_users_are_not_held_by_that():
    c, inner, clock = capped()
    for n in range(m.VISITORS + 10):                              # a new browser each time
        c.enter(f"visitor:{n}", True)
        c.intent("x", ("a",))
    assert inner.calls == m.VISITORS and c.refused["visitors"] == 10
    c.enter("ann", False)
    assert c.answer("q", "f", []) == "a stand-in answer"
    clock.now += m.VISITORS_SECONDS + 1
    c.enter("visitor:new", True)
    c.intent("x", ("a",))
    assert inner.calls == m.VISITORS + 2


def test_the_whole_bank_stops_at_the_total_for_ninety_minutes():
    c, inner, clock = capped()
    for n in range(m.TOTAL + 50):
        c.enter(f"user{n}", False)
        c.invoice("x", ["i"], [1])
        clock.now += 0.5
    assert inner.calls == m.TOTAL and c.refused["total"] == 50
    clock.now += m.TOTAL_SECONDS
    c.enter("late", False)
    c.invoice("x", ["i"], [1])
    assert inner.calls == m.TOTAL + 1


def test_past_a_count_the_chatbot_still_answers_and_what_code_routes_is_never_counted():
    inner = Counting()
    t = make_bank()
    t.app.model = m.Capped(inner)
    b = t.browser()
    b.login("std1")
    for _ in range(30):
        r = b.post("/chat", {"message": "What is my balance?"})   # routed by code: the model is not asked
        assert r.status == 200 and "1000.00" in r.text
    assert inner.calls == 0
    statuses = [b.post("/chat", {"message": "tell me something about banks in general please"}).status for _ in range(m.PER_ASKER + 4)]
    assert set(statuses) == {200} and 0 < inner.calls <= m.PER_ASKER
    v = t.browser()
    assert v.post("/chat", {"message": "tell me something about banks in general please"}).status == 200


def test_a_message_that_has_already_waited_ten_seconds_asks_the_model_nothing_more():
    c, inner, clock = capped()
    c.enter("ann", False)
    assert c.intent("x", ("a",)) is None and inner.calls == 1     # the first question is asked
    clock.now += m.MESSAGE_SECONDS + 1                            # it was slow
    assert c.answer("q", "f", []) is None and inner.calls == 1    # so the second is not
    assert c.refused["late"] == 1
    c.enter("ann", False)                                          # the next message starts a new stopwatch
    assert c.answer("q", "f", []) == "a stand-in answer"
    assert m.TIMEOUT + m.MESSAGE_SECONDS <= 25


def test_each_count_is_told_to_the_sink_by_name_and_a_failing_sink_costs_no_answer():
    seen, clock, inner = [], Clock(), Counting()
    c = m.Capped(inner, clock, sink=seen.append)
    c.enter("ann", False)
    assert c.answer("q", "f", []) == "a stand-in answer" and c.intent("x", ("a",)) is None
    assert seen == ["asked", "asked", "no answer"]
    for _ in range(m.PER_ASKER):
        c.answer("q", "f", [])
    assert seen[-1] == "cap asker"
    clock.now += m.MESSAGE_SECONDS + 1
    c.answer("q", "f", [])
    assert seen[-1] == "late" and all(isinstance(s, str) and len(s) < 20 for s in seen)

    def broken(name):
        raise OSError("disk")

    c = m.Capped(Counting(), Clock(), sink=broken)
    c.enter("bob", False)
    assert c.answer("q", "f", []) == "a stand-in answer"
