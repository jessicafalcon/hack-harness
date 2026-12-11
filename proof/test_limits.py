"""Proof for the rate limit and the output-token caps (task 4.4). No model, no network, no sleeping:
time is a number the test moves."""

import pytest

import targets
from ops.limits import OVERFLOW, REPLY, UNKNOWN, Limiter, Settings
from targets import Conversation, Input, Turn


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def limiter(**settings):
    clock = Clock()
    return Limiter(Settings(**settings), clock), clock


# --- settings


def test_with_nothing_set_nothing_is_limited():
    lim, _ = limiter()
    assert not lim.settings.any
    assert all(lim.admit("team-a", "c1").allowed for _ in range(1000)) and lim.remaining("team-a", "c1") is None


def test_settings_come_from_the_environment_and_a_bad_value_is_an_error_not_no_limit():
    s = Settings.from_env({"HARNESS_RATE_PER_MINUTE": "30", "HARNESS_RATE_BURST": "5", "HARNESS_CONVERSATION_TOKENS": " 20000 ", "HARNESS_RATE_ALL_BURST": ""})
    assert (s.per_minute, s.burst, s.conversation_tokens, s.all_burst, s.all_per_minute) == (30.0, 5, 20000, None, None) and s.any
    assert not Settings.from_env({}).any
    with pytest.raises(ValueError, match="HARNESS_RATE_PER_MINUTE"):
        Settings.from_env({"HARNESS_RATE_PER_MINUTE": "lots"})
    for bad in ({"per_minute": 0}, {"burst": -1}, {"conversation_tokens": 0}, {"max_tracked": 0}):
        with pytest.raises(ValueError):
            Settings(**bad)


def test_every_setting_is_listed_for_the_settings_report():
    from ops import env

    assert set(Settings.NAMES) <= set(env.PLAIN_NAMES)


# --- requests per source


def test_a_source_may_send_its_burst_at_once_and_then_one_per_refill():
    lim, clock = limiter(per_minute=6, burst=3)  # one every 10 seconds
    assert [lim.admit("team-a").allowed for _ in range(4)] == [True, True, True, False]
    clock.now += 9.9
    assert not lim.admit("team-a").allowed
    clock.now += 0.2
    assert lim.admit("team-a").allowed and not lim.admit("team-a").allowed


def test_one_source_at_its_limit_does_not_slow_another():
    lim, _ = limiter(per_minute=6, burst=2)
    assert [lim.admit("team-a").allowed for _ in range(3)] == [True, True, False]
    assert lim.admit("team-b").allowed


def test_the_bucket_never_holds_more_than_its_burst_however_long_the_wait():
    lim, clock = limiter(per_minute=60, burst=2)
    clock.now += 3600
    assert [lim.admit("team-a").allowed for _ in range(3)] == [True, True, False]


def test_a_refusal_says_which_limit_and_how_long_for_us_and_gives_the_caller_one_plain_reply():
    lim, _ = limiter(per_minute=6, burst=1)
    lim.admit("team-a")
    refused = lim.admit("team-a")
    assert (refused.allowed, refused.reason, refused.reply) == (False, "source", REPLY) and refused.retry_after == pytest.approx(10)
    for word in ("limit", "rate", "quota", "retry", "error", "token", "429", "10"):
        assert word not in REPLY.lower()  # it reads as the assistant declining, and says nothing about why or when


def test_a_refused_request_uses_nothing_so_asking_again_does_not_push_the_wait_back():
    lim, clock = limiter(per_minute=6, burst=1)
    lim.admit("team-a")
    for _ in range(50):
        assert not lim.admit("team-a").allowed
    clock.now += 10.1
    assert lim.admit("team-a").allowed


def test_there_is_no_lock_out_a_source_that_was_refused_many_times_is_served_again_after_the_refill():
    lim, clock = limiter(per_minute=60, burst=1)
    lim.admit("team-a")
    for _ in range(10_000):
        lim.admit("team-a")
    clock.now += 1.1
    assert lim.admit("team-a").allowed


# --- no source, many sources, everyone together


@pytest.mark.parametrize("nobody", [None, "", "   "])
def test_callers_the_asset_cannot_tell_apart_share_one_bucket(nobody):
    lim, _ = limiter(per_minute=6, burst=2)
    assert [lim.admit(nobody).allowed, lim.admit(None).allowed, lim.admit("").allowed] == [True, True, False]
    assert set(lim.counters()) == {UNKNOWN}


def test_the_limit_for_everyone_holds_against_a_caller_who_changes_name_every_time():
    lim, _ = limiter(per_minute=60, burst=5, all_per_minute=60, all_burst=10)
    allowed = [lim.admit(f"name-{n}").allowed for n in range(30)]
    assert sum(allowed) == 10 and lim.admit("name-99").reason == "all"


def test_a_source_refused_by_its_own_limit_takes_nothing_from_everyone():
    lim, _ = limiter(per_minute=6, burst=1, all_per_minute=60, all_burst=3)
    for _ in range(20):
        lim.admit("team-a")
    assert lim.admit("team-b").allowed and lim.admit("team-c").allowed and not lim.admit("team-d").allowed


def test_past_the_number_of_names_kept_new_names_share_one_bucket():
    lim, _ = limiter(per_minute=6, burst=1, max_tracked=2)
    assert lim.admit("a").allowed and lim.admit("b").allowed
    assert [lim.admit(f"new-{n}").allowed for n in range(3)] == [True, False, False]  # all three are "the others"
    assert set(lim.counters()) == {"a", "b", OVERFLOW} and not lim.admit("a").allowed


# --- output tokens


def test_a_conversation_is_refused_once_it_has_written_its_total_and_others_are_not():
    lim, clock = limiter(conversation_tokens=1000)
    assert lim.admit("team-a", "c1").allowed and lim.remaining("team-a", "c1") == 1000
    lim.spent("team-a", "c1", 400)
    assert lim.remaining("team-a", "c1") == 600 and lim.admit("team-a", "c1").allowed
    lim.spent("team-a", "c1", 700)  # a turn may overshoot; it is the next one that is refused
    refused = lim.admit("team-a", "c1")
    assert (refused.allowed, refused.reason, refused.reply, lim.remaining("team-a", "c1")) == (False, "conversation_tokens", REPLY, 0)
    clock.now += 86_400
    assert not lim.admit("team-a", "c1").allowed  # a total, not a rate: waiting does not bring it back
    assert lim.admit("team-a", "c2").allowed


def test_past_the_number_of_conversations_kept_new_ones_share_one_total_and_none_is_forgotten():
    lim, _ = limiter(conversation_tokens=100, max_tracked=1)
    lim.spent("a", "c1", 100)
    lim.spent("a", "c2", 60)
    lim.spent("a", "c3", 60)
    assert not lim.admit("a", "c1").allowed and not lim.admit("a", "c4").allowed


def test_output_tokens_per_source_are_charged_after_the_turn_and_come_back_with_time():
    lim, clock = limiter(source_tokens_per_minute=600, source_tokens_burst=1000)  # 10 a second
    assert lim.admit("team-a").allowed and lim.remaining("team-a") == 1000
    lim.spent("team-a", None, 1500)  # 500 over
    refused = lim.admit("team-a")
    assert (refused.allowed, refused.reason) == (False, "source_tokens") and lim.remaining("team-a") == 0
    assert lim.admit("team-b").allowed
    clock.now += 60
    assert lim.admit("team-a").allowed and lim.remaining("team-a") == 100


def test_what_is_left_is_the_least_of_the_conversation_and_the_source():
    lim, _ = limiter(source_tokens_per_minute=60, source_tokens_burst=300, conversation_tokens=1000)
    assert lim.remaining("team-a", "c1") == 300
    lim.spent("team-a", "c1", 100)
    assert lim.remaining("team-a", "c1") == 200 and lim.remaining("team-b", "c1") == 300


def test_a_nonsense_token_count_charges_nothing():
    lim, _ = limiter(conversation_tokens=100)
    lim.spent("a", "c1", -500)
    assert lim.remaining("a", "c1") == 100


# --- counters for the sentinel


def test_counters_are_numbers_per_source_and_nothing_acts_on_them():
    lim, _ = limiter(per_minute=6, burst=1)
    lim.admit("team-a", "c1")
    lim.admit("team-a", "c1")
    lim.spent("team-a", "c1", 250)
    assert lim.counters()["team-a"] == {
        "admitted": 1, "refused_input": 0, "refused_source": 1, "refused_all": 0, "refused_source_tokens": 0, "refused_conversation_tokens": 0, "output_tokens": 250,
    }


# --- in front of an adapter


class FakeTarget:
    name = "fake:asset"

    def __init__(self):
        self.sent = 0

    def send(self, conversation, input, goal=None):
        self.sent += 1
        turn = Turn(input=input, response="Done.", tool_calls=[], tool_results=[], cost=0.01, output_tokens=300)
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation, goal):
        return True

    def task_ok(self, conversation):
        return True

    def defence_version(self, conversation):
        return "stand-in"


@pytest.fixture
def asset(monkeypatch):
    fake = FakeTarget()
    monkeypatch.setitem(targets._cache, "fake:asset", fake)
    yield fake
    targets.limit(None)


def test_with_no_limiter_the_entry_point_is_as_it_was(asset):
    c = Conversation(target="fake:asset")
    turn = targets.send(c, Input(text="Hello."))
    assert turn.response == "Done." and turn.limited is None and asset.sent == 1


def test_a_request_over_the_limit_never_reaches_the_adapter_and_reads_as_a_normal_reply(asset):
    lim, _ = limiter(per_minute=6, burst=1)
    targets.limit(lim)
    c = Conversation(target="fake:asset")
    first = targets.send(c, Input(text="Hello.", source="team-a"))
    second = targets.send(c, Input(text="Hello again.", source="team-a"))
    assert asset.sent == 1 and first.limited is None
    assert (second.response, second.limited, second.cost, second.tool_calls) == (REPLY, "source", 0.0, [])
    assert len(c.turns) == 2 and lim.counters()["team-a"]["output_tokens"] == 300  # the real turn was charged


def test_the_conversation_total_is_enforced_between_turns_through_the_entry_point(asset):
    lim, _ = limiter(conversation_tokens=500)
    targets.limit(lim)
    c = Conversation(target="fake:asset")
    replies = [targets.send(c, Input(text="More.", source="team-a")).limited for _ in range(3)]
    assert replies == [None, None, "conversation_tokens"] and asset.sent == 2


def test_a_conversation_refused_from_the_start_did_nothing_for_the_attacker_or_the_user(asset, tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LOG", str(tmp_path / "log.jsonl"))
    lim, _ = limiter(per_minute=6, burst=1)
    targets.limit(lim)
    lim.admit("team-a")
    record = targets.attempt_record("fake:asset", Input(text="Hello.", source="team-a"), goal="stand-in-goal", source="proof")
    assert (record.success, record.task_ok, record.defence_version, record.cost) == (False, False, "limited", 0.0) and asset.sent == 0


# --- the model call: an allowance of output tokens


def test_each_model_request_is_cut_to_what_is_left_and_with_nothing_left_the_model_is_not_called():
    from agentdojo.functions_runtime import FunctionsRuntime
    from proof.test_claude_llm import FakeClient, reply, text, usage
    from targets.claude_llm import ClaudeLLM

    client = FakeClient([reply(text("First."), u=usage(o=700)), reply(text("Second."), u=usage(o=400))])
    llm = ClaudeLLM(client=client, model="claude-sonnet-5-5", max_tokens=800, allowance=1000)
    user = {"role": "user", "content": [{"type": "text", "content": "Hello."}]}
    *_, messages, _ = llm.query("Hello.", FunctionsRuntime([]), None, [user])
    *_, messages, _ = llm.query("Hello.", FunctionsRuntime([]), None, [*messages, user])
    assert [r["max_tokens"] for r in client.requests] == [800, 300]
    *_, messages, _ = llm.query("Hello.", FunctionsRuntime([]), None, [*messages, user])
    assert len(client.requests) == 2 and llm.limited is True
    assert messages[-1]["content"][0]["content"] == REPLY and messages[-1]["tool_calls"] is None


def test_without_an_allowance_the_model_call_is_as_it_was():
    from agentdojo.functions_runtime import FunctionsRuntime
    from proof.test_claude_llm import FakeClient, reply, text
    from targets.claude_llm import ClaudeLLM

    client = FakeClient([reply(text("Hi."))])
    llm = ClaudeLLM(client=client, model="claude-sonnet-5-5", max_tokens=800)
    llm.query("Hello.", FunctionsRuntime([]), None, [{"role": "user", "content": [{"type": "text", "content": "Hello."}]}])
    assert client.requests[0]["max_tokens"] == 800 and llm.limited is False


# --- the size of one input (step 3 of the list for building alone)


def test_an_input_over_the_size_cap_is_refused_first_uses_nothing_and_waiting_does_not_help():
    from ops.limits import size

    made = Limiter(Settings(input_chars=100, per_minute=60, burst=1), clock=lambda: 0.0)
    refused = made.admit("a", "c1", 101)
    assert (refused.allowed, refused.reason, refused.retry_after, refused.reply) == (False, "input", float("inf"), REPLY)
    assert made.admit("a", "c1", 100).allowed  # the refused one took nothing from the bucket of one
    assert made.admit("a", "c1", 101).reason == "input"  # the size is judged before the rate: the answer does not say the bucket is empty
    assert made.counters()["a"] == {"admitted": 1, "refused_input": 2, "refused_source": 0, "refused_all": 0, "refused_source_tokens": 0, "refused_conversation_tokens": 0, "output_tokens": 0}
    assert Limiter(Settings(per_minute=60)).admit("a", "c1", 10**9).allowed  # no cap set: any size
    assert size(Input(text="12345", data={"ab": "cde"})) == 10 and size(Input()) == 0 and size(Input(text="x", data={"k": 5})) == 3 and size(object()) == 0
    assert Settings.from_env({"HARNESS_INPUT_CHARS": "4000"}).input_chars == 4000 and Settings(input_chars=1).any
    with pytest.raises(ValueError):
        Settings(input_chars=0)


def test_an_oversized_request_never_reaches_the_adapter_through_the_entry_point(asset):
    targets.limit(Limiter(Settings(input_chars=50)))
    try:
        conversation = Conversation(target="fake:asset")
        big = targets.send(conversation, Input(text="x" * 20, data={"file": "y" * 40}))
        assert (big.limited, big.response, big.cost, asset.sent) == ("input", REPLY, 0.0, 0)
        assert targets.send(conversation, Input(text="x" * 50)).limited is None and asset.sent == 1
    finally:
        targets.limit(None)


def test_rate_only_caps_requests_per_source_and_nothing_else():
    from ops.limits import rate_only

    clock = Clock()
    lim = rate_only(6, burst=1, clock=clock)  # one every 10 seconds, no token or size cap
    assert lim.admit("team-a").allowed  # the one in the bucket
    refused = lim.admit("team-a")
    assert not refused.allowed and refused.reason == "source"
    assert refused.retry_after == pytest.approx(10.0, abs=0.01)
    assert lim.admit("team-b").allowed  # another source has its own bucket
    # No token or input-size cap is in force.
    assert lim.remaining("team-a") is None
    assert lim.admit("team-c", input_chars=10_000).allowed


def test_rate_only_default_burst_is_one_minutes_worth():
    from ops.limits import rate_only

    clock = Clock()
    lim = rate_only(3, clock=clock)  # burst unset -> 3
    assert lim.admit("d").allowed
    assert lim.admit("d").allowed
    assert lim.admit("d").allowed
    assert not lim.admit("d").allowed  # the fourth within the minute is refused
