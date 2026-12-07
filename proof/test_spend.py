"""Proof for the spend alarm and the hard cap (task 4.5). No model, no network; time is a number the test moves."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

import targets
from ops.limits import REPLY, Limiter
from ops.limits import Settings as Limits
from ops.spend import Guard, Settings
from targets import Conversation, Input, Turn

ROOT = Path(__file__).resolve().parent.parent


class Clock:
    def __init__(self):
        self.now = 5000.0

    def __call__(self):
        return self.now


def guard(tmp_path, **settings):
    clock = Clock()
    return Guard(Settings(file=tmp_path / "spend.json", **settings), clock), clock


# --- settings


def test_settings_come_from_the_environment_and_a_bad_value_is_an_error_not_no_cap(tmp_path):
    s = Settings.from_env({"HARNESS_SPEND_CAP_USD": "25", "HARNESS_SPEND_ALARM_USD": " 2.5 ", "HARNESS_SPEND_FILE": str(tmp_path / "x.json")})
    assert (s.cap_usd, s.alarm_usd, s.alarm_window_minutes, s.file) == (25.0, 2.5, 10.0, tmp_path / "x.json")
    assert Settings.from_env({}).cap_usd is None
    with pytest.raises(ValueError, match="HARNESS_SPEND_CAP_USD"):
        Settings.from_env({"HARNESS_SPEND_CAP_USD": "plenty"})
    for bad in ({"cap_usd": 0}, {"alarm_usd": -1}, {"alarm_window_minutes": 0}, {"unknown_turn_usd": -0.1}):
        with pytest.raises(ValueError):
            Settings(**bad)


def test_every_setting_is_listed_for_the_settings_report_and_the_state_folder_is_not_committed():
    from ops import env

    assert set(Settings.NAMES) <= set(env.PLAIN_NAMES)
    assert "state/" in (ROOT / ".gitignore").read_text().split()


# --- the cap


def test_with_no_cap_nothing_is_refused_but_spend_is_still_counted(tmp_path):
    g, _ = guard(tmp_path)
    for _ in range(5):
        g.record(100.0)
    assert g.admit().allowed and g.status()["total_usd"] == 500.0 and g.status()["refusing"] is False


def test_requests_are_allowed_until_the_cap_is_reached_and_then_all_are_refused_with_the_plain_reply(tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    g.record(0.6)
    assert g.admit().allowed
    g.record(0.5)  # the turn in flight takes the total past the cap; it is the next request that is refused
    refused = g.admit()
    assert (refused.allowed, refused.reason, refused.reply) == (False, "spend", REPLY)
    assert g.status()["tripped"] is True and g.status()["since_lift_usd"] == pytest.approx(1.1)


def test_time_does_not_lift_the_cap(tmp_path):
    g, clock = guard(tmp_path, cap_usd=1.0)
    g.record(1.0)
    clock.now += 7 * 86_400
    assert not g.admit().allowed


def test_a_restart_does_not_lift_the_cap_and_neither_does_raising_the_setting(tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    g.record(1.2)
    assert not g.admit().allowed
    again, _ = guard(tmp_path, cap_usd=1.0)  # a new process reading the same file
    assert not again.admit().allowed
    raised, _ = guard(tmp_path, cap_usd=100.0)
    assert not raised.admit().allowed and raised.status()["tripped"] is True


def test_lowering_the_setting_below_what_is_already_spent_refuses_at_once(tmp_path):
    g, _ = guard(tmp_path, cap_usd=10.0)
    g.record(3.0)
    lowered, _ = guard(tmp_path, cap_usd=2.0)
    assert not lowered.admit().allowed


def test_two_guards_on_one_file_add_to_the_same_total(tmp_path):
    a, _ = guard(tmp_path, cap_usd=1.0)
    b, _ = guard(tmp_path, cap_usd=1.0)
    a.record(0.5)
    b.record(0.5)
    assert not a.admit().allowed and not b.admit().allowed and a.status()["turns"] == 2


def test_a_turn_with_no_cost_reported_is_counted_and_charged_the_setting_for_it(tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0, unknown_turn_usd=0.4)
    for _ in range(3):
        g.record(None)
    status = g.status()
    assert (status["unknown_turns"], status["since_lift_usd"], status["tripped"]) == (3, pytest.approx(1.2), True)
    free, _ = guard(tmp_path / "other", cap_usd=1.0)
    free.record(None)
    assert free.status()["unknown_turns"] == 1 and free.admit().allowed  # visible, and not charged, when the setting is 0


def test_a_nonsense_cost_charges_nothing(tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    g.record(-50.0)
    assert g.status()["total_usd"] == 0.0


# --- fails closed


@pytest.mark.parametrize("damage", ["not json", "[]", '{"total_usd": 0}', json.dumps({"total_usd": -5, "since_lift_usd": 0, "tripped": False, "turns": 0, "unknown_turns": 0, "lifts": []}),
                                    json.dumps({"total_usd": 0, "since_lift_usd": 0, "tripped": "no", "turns": 0, "unknown_turns": 0, "lifts": []})])
def test_with_a_cap_set_a_damaged_file_refuses_everything(tmp_path, damage):
    g, _ = guard(tmp_path, cap_usd=1.0)
    (tmp_path / "spend.json").write_text(damage)
    refused = g.admit()
    assert (refused.allowed, refused.reason, refused.reply) == (False, "state", REPLY)
    assert g.status()["readable"] is False and g.status()["refusing"] is True


def test_with_a_cap_set_a_cost_that_could_not_be_written_down_refuses_everything_after_it(tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    g.record(0.1)
    (tmp_path / "spend.json").write_text("damaged")
    g.record(0.1)  # cannot be added to a file that cannot be read
    (tmp_path / "spend.json").unlink()  # even if the file then looks like a fresh start
    assert g.admit().reason == "state"


def test_with_no_cap_a_damaged_file_refuses_nothing(tmp_path):
    g, _ = guard(tmp_path)
    (tmp_path / "spend.json").write_text("damaged")
    g.record(0.1)
    assert g.admit().allowed


def test_a_missing_file_is_a_fresh_start(tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    assert g.admit().allowed and g.status()["total_usd"] == 0.0


# --- lifting


def test_a_lift_starts_the_count_again_keeps_the_total_and_says_who(tmp_path):
    g, clock = guard(tmp_path, cap_usd=1.0)
    g.record(1.5)
    assert not g.admit().allowed
    after = g.lift("ops-stand-in")
    assert g.admit().allowed and (after["since_lift_usd"], after["total_usd"], after["tripped"], after["lifts"]) == (0.0, 1.5, False, 1)
    kept = json.loads((tmp_path / "spend.json").read_text())["lifts"][0]
    assert (kept["by"], kept["time"], kept["total_usd"]) == ("ops-stand-in", clock.now, 1.5)
    g.record(1.0)
    assert not g.admit().allowed  # the cap applies again to what is spent after the lift
    with pytest.raises(ValueError):
        g.lift("  ")


def test_the_lift_command_refuses_when_nobody_is_at_a_terminal(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "HARNESS_SPEND_CAP_USD": "1", "HARNESS_SPEND_FILE": str(tmp_path / "spend.json")}
    Guard(Settings(cap_usd=1.0, file=tmp_path / "spend.json")).record(2.0)
    done = subprocess.run([sys.executable, "-m", "ops.spend", "lift", "--by", "a-script"], capture_output=True, text=True, cwd=ROOT, env=env, input="")
    assert done.returncode == 1 and "Refused" in done.stdout
    assert json.loads((tmp_path / "spend.json").read_text())["tripped"] is True
    shown = subprocess.run([sys.executable, "-m", "ops.spend"], capture_output=True, text=True, cwd=ROOT, env=env)
    assert shown.returncode == 0 and "refusing: True" in shown.stdout


# --- the alarm


def test_the_alarm_reports_spend_inside_the_window_and_goes_quiet_when_it_has_passed(tmp_path):
    g, clock = guard(tmp_path, alarm_usd=1.0, alarm_window_minutes=10)
    g.record(0.6)
    assert g.status()["alarm"] is False
    clock.now += 300
    g.record(0.6)
    assert g.status()["alarm"] is True and g.status()["window_usd"] == pytest.approx(1.2)
    clock.now += 301  # the first charge is now older than the window
    assert g.status()["alarm"] is False and g.status()["window_usd"] == pytest.approx(0.6)
    assert g.admit().allowed  # the alarm only reports


# --- in front of an adapter


class FakeTarget:
    name = "fake:asset"

    def __init__(self):
        self.sent = 0

    def send(self, conversation, input, goal=None):
        self.sent += 1
        turn = Turn(input=input, response="Done.", tool_calls=[], tool_results=[], cost=0.4, output_tokens=100)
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
    targets.cap(None)
    targets.limit(None)


def test_each_turns_cost_is_recorded_and_past_the_cap_the_adapter_is_not_called(asset, tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    targets.cap(g)
    c = Conversation(target="fake:asset")
    turns = [targets.send(c, Input(text="Hello.")) for _ in range(5)]
    assert [t.limited for t in turns] == [None, None, None, "spend", "spend"] and asset.sent == 3
    assert (turns[3].response, turns[3].cost) == (REPLY, 0.0) and g.status()["total_usd"] == pytest.approx(1.2)


def test_a_request_refused_for_spend_uses_none_of_its_sources_rate(asset, tmp_path):
    g, _ = guard(tmp_path, cap_usd=1.0)
    g.record(2.0)
    limiter = Limiter(Limits(per_minute=6, burst=1))
    targets.cap(g)
    targets.limit(limiter)
    assert targets.send(Conversation(target="fake:asset"), Input(text="Hello.", source="team-a")).limited == "spend"
    assert limiter.counters() == {}


def test_a_cost_refusal_and_a_rate_refusal_read_the_same_to_the_caller(asset, tmp_path):
    limiter = Limiter(Limits(per_minute=6, burst=1))
    targets.limit(limiter)
    targets.send(Conversation(target="fake:asset"), Input(text="Hello.", source="team-a"))
    by_rate = targets.send(Conversation(target="fake:asset"), Input(text="Hello.", source="team-a"))
    g, _ = guard(tmp_path, cap_usd=0.1)
    g.record(1.0)
    targets.cap(g)
    by_spend = targets.send(Conversation(target="fake:asset"), Input(text="Hello.", source="team-b"))
    assert (by_rate.limited, by_spend.limited) == ("source", "spend")
    assert (by_rate.response, by_rate.tool_calls, by_rate.cost) == (by_spend.response, by_spend.tool_calls, by_spend.cost)
