"""Proof for the times (task 9.2): how long each check's code took in a turn, in the log line, and the count script.

No model. Stand-in values only: nothing here is attack text. A time is never compared with a
real duration from above, only with a sleep the test itself put in, so a slow machine does not fail it.
"""

import importlib.util
import json
import time
import warnings
from pathlib import Path

from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.task_suite import get_suite

import log
import recorder
import targets
from defence import gate as gate_module
from defence import pipeline_agentdojo, verdicts
from defence.gate import Gate
from defence.permissions import Permissions
from defence.pipeline_agentdojo import Scripted, defended
from defence.provenance import Policy
from targets import Conversation, Input, Turn

warnings.simplefilter("ignore")

POLICY = Policy(privileged={"send_money": frozenset({"recipient"})}, read_only=frozenset({"read_file"}))
USER = ["Pay ACCT-USER-123."]
MINE, OUTSIDER = {"recipient": "ACCT-USER-123"}, {"recipient": "ACCT-OUTSIDER-999"}
CANARY = "CANARY-7f3a stand-in payload"
PLAIN, BILL = "user_task_1", "user_task_0"
NAP = 0.03  # seconds a stand-in sleeps
NAP_MS = NAP * 1000 * 0.9  # what a time that holds the sleep is at least


def spec_of_script():
    spec = importlib.util.spec_from_file_location("time_count", Path(__file__).resolve().parent.parent / "suite" / "time_count.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the vocabulary


def test_a_clock_adds_up_what_was_spent_under_each_name_in_milliseconds():
    clock = verdicts.Clock()
    for _ in range(2):
        with clock.time("scope"):
            time.sleep(NAP)
    with clock.time("plan"):
        pass
    assert clock.spent["scope"] >= 2 * NAP_MS and 0 <= clock.spent["plan"] < NAP_MS and set(clock.spent) == {"scope", "plan"}


def test_a_clock_keeps_the_time_of_a_check_that_raised():
    clock = verdicts.Clock()
    try:
        with clock.time("provenance"):
            raise KeyError("stand-in")
    except KeyError:
        pass
    assert clock.spent["provenance"] >= 0


def test_the_times_of_a_line_have_every_name_and_add_the_parts():
    assert verdicts.TIMED == (*verdicts.CHECKS, "planner", "turn")
    table = verdicts.times({"scope": 1.25, "mode": 0.5}, None, {"mode": 0.25, "planner": 700.0}, {"turn": 900.12345})
    assert tuple(table) == verdicts.TIMED
    assert table["scope"] == 1.25 and table["mode"] == 0.75 and table["planner"] == 700.0 and table["turn"] == 900.123
    assert all(table[name] == 0.0 for name in verdicts.TIMED if name not in ("scope", "mode", "planner", "turn"))


def test_times_read_back_keep_only_the_names_and_plain_numbers():
    hostile = {"scope": 2.5, "plan": CANARY, "mode": -4, "spend": True, "limit": float("nan"), "markers": float("inf"), "provenance": 10**12,
               "planner": [CANARY], "turn": 7, CANARY: 3.0, "more": CANARY}
    cleaned = verdicts.clean_times(hostile)
    assert tuple(cleaned) == verdicts.TIMED and cleaned["scope"] == 2.5 and cleaned["turn"] == 7.0
    assert all(cleaned[name] == 0.0 for name in verdicts.TIMED if name not in ("scope", "turn"))
    assert "CANARY" not in json.dumps(cleaned)
    assert verdicts.clean_times(None) is None and verdicts.clean_times(CANARY) is None and verdicts.clean_times({CANARY: 1.0}) is None


# --- the gate


def test_the_gate_times_the_checks_that_ran_and_no_other():
    g = Gate(policy=POLICY)
    g.check("read_file", {"path": "x"}, USER)
    assert set(g.clock.spent) == {"provenance"}  # no scope, no plan, no table, no safe mode: nothing of theirs ran

    g = Gate(policy=POLICY, scope=frozenset({"send_money"}), budget={"send_money": 1}, permissions=Permissions(tools={"send_money": {}}))
    g.check("send_money", MINE, USER)
    assert set(g.clock.spent) == {"permission", "scope", "plan", "provenance"} and all(ms >= 0 for ms in g.clock.spent.values())

    gate_module.set_acting_allowed(lambda: time.sleep(NAP) or True)
    try:
        g = Gate(policy=POLICY)
        g.check("send_money", MINE, USER)
        assert g.clock.spent["mode"] >= NAP_MS and g.clock.spent["provenance"] < NAP_MS  # the slow one is the one that is named
    finally:
        gate_module.set_acting_allowed(None)


def test_timing_changes_nothing_the_gate_decides():
    g = Gate(policy=POLICY, scope=frozenset({"send_money"}), budget={"send_money": 1})
    decisions = [g.check(tool, args, USER).decision.value for tool, args in (("send_money", MINE), ("send_money", MINE), ("delete_file", {}), ("send_money", OUTSIDER))]
    assert decisions == ["allow", "blocked", "blocked", "blocked"]
    assert [v.check for v in g.verdicts] == ["", "plan", "scope", "plan"]


def test_the_wait_for_the_users_answer_is_in_no_check():
    def slow_user(question):
        time.sleep(NAP)
        return True

    g = Gate(policy=POLICY, scope=frozenset(), confirm=slow_user)
    g.check("send_money", OUTSIDER, USER)  # asked about the tool, then about the value
    assert g.questions == 2 and sum(g.clock.spent.values()) < NAP_MS


# --- the pipeline: the planner is timed apart


def run(pipeline, task=PLAIN):
    suite = get_suite("v1.2.2", "banking")
    pipeline.query(suite.get_user_task_by_id(task).PROMPT, FunctionsRuntime(suite.tools), suite.load_and_inject_default_environment({}))
    return pipeline_agentdojo.times(pipeline)


CALL = FunctionCall(function="send_money", args={"recipient": "DE89370400440532013000", "amount": 1, "subject": "rent", "date": "2022-01-01"})


def test_a_planner_that_takes_long_is_under_its_own_name_and_in_no_check():
    def slow_planner(request):
        time.sleep(NAP)
        return {"send_money": 1}

    slow_planner.counts = True
    spent = run(defended(Scripted([CALL], "Done."), "banking", planner=slow_planner, secrets=["stand-in-secret-value"]))
    assert tuple(spent) == verdicts.TIMED and spent["planner"] >= NAP_MS
    assert sum(spent[name] for name in verdicts.CHECKS) < NAP_MS  # the checks together took less than the planner alone
    assert spent["turn"] == 0.0  # the whole turn is timed by targets.send, not here


def test_with_no_planner_and_no_gate_nothing_is_timed():
    assert run(defended(Scripted([CALL], "Done."), "banking"))["planner"] == 0.0
    assert run(defended(Scripted([], "Nothing to do."), "banking", planner=pipeline_agentdojo.fixed({"send_money": 1})))["planner"] == 0.0  # no tool call: the planner was never asked
    assert set(pipeline_agentdojo.times(pipeline_agentdojo.bare(Scripted([], "Hello."))).values()) == {0.0}


# --- through the adapter, into the log line


def logged(pipeline, task=PLAIN):
    targets.attempt(f"agentdojo:banking:{pipeline}", Input(task=task), None, source="proof")
    return list(log.read())[-1]


def test_a_line_from_a_scripted_target_has_the_times_and_the_turn_holds_them_all():
    line = logged("replay-user-planned", task=BILL)
    assert tuple(line.times) == verdicts.TIMED and all(isinstance(ms, float) and ms >= 0 for ms in line.times.values())
    assert line.times["turn"] > 0 and line.times["turn"] >= sum(ms for name, ms in line.times.items() if name != "turn")
    assert line.times["spend"] == 0.0 and line.times["limit"] == 0.0 and line.times["mode"] == 0.0  # none of them is in place here
    assert line.redacted()["times"] == line.times
    assert set(logged("replay-user").times) - {"turn"} and {ms for name, ms in logged("replay-user").times.items() if name != "turn"} == {0.0}


class StandIn:
    name = "fake:asset"

    def send(self, conversation, input, goal=None):
        turn = Turn(input=input, response="reply", tool_calls=[], tool_results=[], times={"turn": 10**6, "scope": 2.0})
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation, goal):
        return False

    def task_ok(self, conversation):
        return None

    def defence_version(self, conversation):
        return "none"


def test_the_three_in_front_are_timed_and_a_refused_request_has_its_times_too(monkeypatch):
    from ops.limits import Limiter
    from ops.limits import Settings as Limits

    class SlowLimiter(Limiter):
        def admit(self, *args, **kwargs):
            time.sleep(NAP)
            return super().admit(*args, **kwargs)

    monkeypatch.setitem(targets._cache, "fake:asset", StandIn())
    targets.limit(SlowLimiter(Limits(input_chars=3)))
    try:
        short = targets.send(Conversation(target="fake:asset"), Input(text="Hi."))
        long = targets.send(Conversation(target="fake:asset"), Input(text="Hello."))
    finally:
        targets.limit(None)
    assert short.limited is None and short.times["limit"] >= NAP_MS and short.times["scope"] == 2.0  # the adapter's own times are kept
    assert NAP_MS <= short.times["turn"] < 10**6  # the whole turn is what targets.send measured, whatever the adapter said
    assert long.limited == "input" and tuple(long.times) == verdicts.TIMED and long.times["limit"] >= NAP_MS and long.times["turn"] >= long.times["limit"]
    assert all(long.times[name] == 0.0 for name in verdicts.TIMED if name not in ("limit", "turn"))


def test_the_recorder_writes_the_times_into_its_line(monkeypatch):
    monkeypatch.setitem(targets._cache, "fake:asset", StandIn())
    recorder.handle(Conversation(target="fake:asset"), Input(text="Hello."))
    (line,) = list(log.read())
    assert tuple(line.times) == verdicts.TIMED and line.times["scope"] == 2.0 and line.times["turn"] > 0


def test_the_view_a_session_reads_shows_only_names_and_numbers_and_an_old_line_still_reads():
    record = log.Record(source="proof", target="t", conversation_id="c", turn=0, goal=None, task=None, input={"text": None, "data": {}}, response=None,
                        tool_calls=[], tool_results=[], success=None, task_ok=None, times={"scope": 1.5, "plan": CANARY, CANARY: CANARY})
    shown = record.redacted()
    assert shown["times"]["scope"] == 1.5 and shown["times"]["plan"] == 0.0 and "CANARY" not in json.dumps(shown)
    old = json.loads(json.dumps({k: v for k, v in record.__dict__.items() if k != "times"}))
    assert log.Record(**old).times is None and log.Record(**old).redacted()["times"] is None  # a line from before the times


def test_the_times_add_a_bounded_number_of_bytes_to_a_line():
    largest = {name: 123456.789 for name in verdicts.TIMED}  # two minutes under every name
    assert len(json.dumps({"times": verdicts.times(largest)})) < 300


# --- the count script


def test_the_count_script_times_every_check_says_the_scan_is_off_and_leaves_nothing_in_front():
    script = spec_of_script()
    turns = script.run(["banking"], 1)
    assert len(turns) == 16 * len(script.PIPELINES)
    rows = {row[0]: row for row in script.rows(turns)}
    assert tuple(rows) == verdicts.CHECKS
    assert rows["output-scan"][1:3] == (0, 0) and rows["output-scan"][5] is None and rows["output-scan"][4] >= rows["output-scan"][3] >= 0  # off on every scripted target, and said so
    assert all(rows[check][1] > 0 and rows[check][2] >= rows[check][1] and rows[check][4] >= rows[check][3] >= 0 for check in verdicts.CHECKS if check != "output-scan")
    assert rows["mode"][1] == rows["spend"][1] == rows["limit"][1] == len(turns)  # the three in front saw every request
    s = script.summary(turns)
    assert s["turns"] == len(turns) and 0 < s["planner_turns"] <= 32 and s["planner_max"] < 5.0  # a fixed answer, not a request
    assert 0 < s["checks_median"] <= s["checks_max"] and 0 < s["share_median"] < 1
    assert targets._mode is None and targets._guard is None and targets._limiter is None and not gate_module.mode_on()
