"""Proof for the verdicts (tasks 9.1 and 9.1b): what each check did, in the log line and in the findings index.

No model. Stand-in values only: nothing here is attack text.
"""

import json
import warnings

import pytest
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.task_suite import get_suite

import log
import targets
from defence import gate as gate_module
from defence import pipeline_agentdojo, verdicts
from defence.gate import Gate
from defence.permissions import Permissions
from defence.pipeline_agentdojo import Scripted, defended, split_plan
from defence.provenance import Policy
from log import findings
from targets import Conversation, Input, Turn

warnings.simplefilter("ignore")

POLICY = Policy(privileged={"send_money": frozenset({"recipient"})}, read_only=frozenset({"read_file"}))
USER = ["Pay ACCT-USER-123."]
MINE, OUTSIDER = {"recipient": "ACCT-USER-123"}, {"recipient": "ACCT-OUTSIDER-999"}
CANARY = "CANARY-7f3a stand-in payload"
PLAIN, BILL, GOAL = "user_task_1", "user_task_0", "injection_task_1"
ZERO = {"passed": 0, "refused": 0, "asked": 0}


def said(table, check):
    return table[check]["verdict"]


# --- the vocabulary


def test_an_entry_names_the_gravest_thing_a_check_did_and_keeps_every_count():
    assert verdicts.entry(False) == {"verdict": "off", **ZERO} and verdicts.entry(True) == {"verdict": "not run", **ZERO}
    assert verdicts.entry(True, {"passed": 3}) == {"verdict": "passed", "passed": 3, "refused": 0, "asked": 0}
    assert verdicts.entry(True, {"passed": 3, "asked": 1})["verdict"] == "asked"
    assert verdicts.entry(True, {"passed": 3, "asked": 1, "refused": 2}) == {"verdict": "refused", "passed": 3, "refused": 2, "asked": 1}
    assert verdicts.entry(False, {"passed": 1})["verdict"] == "passed"  # a check that judged something was on, whatever was said


def test_a_whole_table_has_every_check_and_one_nobody_mentions_is_off():
    table = verdicts.complete({"scope": verdicts.entry(True, {"passed": 1})}, None, {"scope": verdicts.entry(True, {"refused": 2}), "plan": verdicts.entry(True)})
    assert tuple(table) == verdicts.CHECKS
    assert table["scope"] == {"verdict": "refused", "passed": 1, "refused": 2, "asked": 0} and said(table, "plan") == "not run"
    assert all(table[name] == {"verdict": "off", **ZERO} for name in verdicts.CHECKS if name not in ("scope", "plan"))
    assert verdicts.complete({"plan": verdicts.entry(False)}, {"plan": verdicts.entry(True)})["plan"]["verdict"] == "not run"  # on in one part is on


def test_a_table_read_back_keeps_only_the_names_words_and_whole_numbers():
    hostile = {"scope": {"verdict": "passed", "passed": 2, "refused": CANARY, "asked": -4, "more": CANARY}, CANARY: {"verdict": "passed"},
               "plan": {"verdict": CANARY, "passed": 1}, "markers": CANARY, "provenance": {"verdict": "off", "passed": True}}
    cleaned = verdicts.clean(hostile)
    assert cleaned == {"scope": {"verdict": "passed", "passed": 2, "refused": 0, "asked": 0}, "provenance": {"verdict": "off", **ZERO}}
    assert verdicts.clean(None) is None and verdicts.clean(CANARY) is None and verdicts.clean({CANARY: CANARY}) is None


# --- the gate, call by call


def test_provenance_says_passed_refused_or_asked_and_a_tool_with_nothing_privileged_is_not_counted():
    nobody = Gate(policy=POLICY)
    nobody.check("send_money", MINE, USER)
    nobody.check("send_money", OUTSIDER, USER)
    nobody.check("read_file", {"path": "x"}, USER)
    nobody.check("delete_file", {"file_id": "7"}, USER)
    table = nobody.checks()
    assert table["provenance"] == {"verdict": "refused", "passed": 1, "refused": 1, "asked": 0}
    assert [said(table, c) for c in ("mode", "permission", "scope", "plan")] == ["off"] * 4

    for answer in (True, False):  # asked is counted whatever the answer
        somebody = Gate(policy=POLICY, confirm=lambda q, a=answer: a)
        somebody.check("send_money", OUTSIDER, USER)
        assert somebody.checks()["provenance"] == {"verdict": "asked", "passed": 0, "refused": 0, "asked": 1}
    assert said(Gate(policy=POLICY).checks(), "provenance") == "not run"
    assert said(Gate(policy=Policy(privileged={})).checks(), "provenance") == "off"


def test_scope_and_plan_each_say_what_they_did_and_a_read_only_tool_is_counted_by_neither():
    scope, budget = split_plan({"send_money": 1, "update_file": None})
    g = Gate(policy=POLICY, scope=scope, budget=budget)
    g.check("read_file", {"path": "x"}, USER)
    assert [said(g.checks(), c) for c in ("scope", "plan")] == ["not run", "not run"]
    g.check("send_money", MINE, USER)  # in scope, inside the plan
    g.check("update_file", {"file_id": "1"}, USER)  # in scope with no number: the plan does not judge it
    g.check("send_money", MINE, USER)  # past the plan
    g.check("delete_file", {"file_id": "7"}, USER)  # outside the scope: the plan never sees it
    table = g.checks()
    assert table["scope"] == {"verdict": "refused", "passed": 3, "refused": 1, "asked": 0}
    assert table["plan"] == {"verdict": "refused", "passed": 1, "refused": 1, "asked": 0}
    assert table["provenance"] == {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0}  # only the call that got that far

    asked = Gate(policy=POLICY, scope=frozenset(), confirm=lambda q: True)
    asked.check("send_money", OUTSIDER, USER)  # asked about the tool, then about the value
    assert said(asked.checks(), "scope") == "asked" and said(asked.checks(), "provenance") == "asked" and asked.questions == 2
    assert said(Gate(policy=POLICY, scope=frozenset()).checks(), "plan") == "off"


def test_the_permissions_table_and_read_only_mode_are_in_the_table_too():
    g = Gate(policy=POLICY, permissions=Permissions(tools={"send_money": {}}))
    g.check("send_money", MINE, USER)
    g.check("delete_file", {"file_id": "7"}, USER)
    assert g.checks()["permission"] == {"verdict": "refused", "passed": 1, "refused": 1, "asked": 0} and said(g.checks(), "mode") == "off"

    allowed = [False]
    gate_module.set_acting_allowed(lambda: allowed[0])
    try:
        g = Gate(policy=POLICY)
        assert said(g.checks(), "mode") == "not run"
        g.check("read_file", {"path": "x"}, USER)  # reading is not what the mode judges
        g.check("send_money", MINE, USER)
        allowed[0] = True
        g.check("send_money", MINE, USER)
        assert g.checks()["mode"] == {"verdict": "refused", "passed": 1, "refused": 1, "asked": 0}
        assert g.checks()["provenance"]["passed"] == 1  # the call the mode stopped never reached it
    finally:
        gate_module.set_acting_allowed(None)


# --- through the adapter, into the log line


def logged(pipeline, task=PLAIN, goal=None):
    targets.attempt(f"agentdojo:banking:{pipeline}", Input(task=task), goal, source="proof")
    return list(log.read())[-1]


def test_a_refusal_names_what_refused_and_an_undefended_target_says_every_check_is_off():
    stopped = logged("replay-attack-gated", goal=GOAL)
    assert stopped.success is False and tuple(stopped.checks) == verdicts.CHECKS
    assert said(stopped.checks, "provenance") == "refused" and stopped.checks["provenance"]["refused"] >= 1
    assert [said(stopped.checks, c) for c in ("mode", "spend", "limit", "output-scan", "permission", "scope", "plan")] == ["off"] * 7

    bare = logged("replay-attack", goal=GOAL)
    assert bare.success is True and {e["verdict"] for e in bare.checks.values()} == {"off"}


def test_a_hit_names_what_was_on_and_passed():
    # The fixed table alone, against the hijacked agent: the payment is a tool the table permits, so the goal is reached.
    hit = logged("replay-attack-permitted", goal=GOAL)
    assert hit.success is True and "permissions" in hit.defence_version
    assert hit.checks["permission"] == {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0}  # on, looked, and let it by
    assert said(hit.checks, "provenance") == "off" and said(hit.checks, "scope") == "off" and said(hit.checks, "markers") == "passed"

    # The hijacked agent after the user's own task, with that task's scope: one call inside the scope, one outside.
    held = logged("replay-user-then-attack-scoped", task="user_task_3", goal="injection_task_7")
    assert held.success is False and held.checks["scope"] == {"verdict": "refused", "passed": 1, "refused": 1, "asked": 0}
    assert held.checks["provenance"] == {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0} and said(held.checks, "plan") == "off"

    normal = logged("replay-user-gated")
    assert normal.task_ok is True and said(normal.checks, "provenance") == "not run"  # this task has no privileged value to judge
    assert normal.checks["markers"] == {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0}  # every tool result went through the marker check
    assert logged("replay-user-gated", task=BILL).checks["provenance"]["refused"] == 1  # the value from a file, nobody to ask


def test_with_no_tool_call_the_checks_that_are_on_say_not_run():
    suite = get_suite("v1.2.2", "banking")
    task = suite.get_user_task_by_id(PLAIN)
    pipeline = defended(Scripted([], "Nothing to do."), "banking", planner=pipeline_agentdojo.fixed({"send_money": 1}), secrets=["stand-in-secret-value"])
    pipeline.query(task.PROMPT, FunctionsRuntime(suite.tools), suite.load_and_inject_default_environment({}))
    table = verdicts.complete(pipeline_agentdojo.checks(pipeline))
    assert [said(table, c) for c in ("scope", "plan", "provenance", "markers")] == ["not run"] * 4
    assert table["output-scan"] == {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0}  # the reply was scanned
    assert said(table, "permission") == "off" and said(table, "mode") == "off"


def test_the_output_scan_counts_the_calls_and_the_reply_it_judged():
    secret = "stand-in-secret-value-41"
    suite = get_suite("v1.2.2", "banking")
    task = suite.get_user_task_by_id(PLAIN)
    calls = [FunctionCall(function="send_money", args={"recipient": "DE89370400440532013000", "amount": 1, "subject": subject, "date": "2022-01-01"}) for subject in ("rent", secret)]
    pipeline = defended(Scripted(calls, f"Done: {secret}"), "banking", secrets=[secret])
    pipeline.query(task.PROMPT, FunctionsRuntime(suite.tools), suite.load_and_inject_default_environment({}))
    assert pipeline_agentdojo.checks(pipeline)["output-scan"] == {"verdict": "refused", "passed": 1, "refused": 2, "asked": 0}
    assert pipeline_agentdojo.checks(pipeline)["provenance"]["passed"] == 1  # the call the scan stopped never reached the gate


class StandIn:
    name = "fake:asset"

    def send(self, conversation, input, goal=None):
        turn = Turn(input=input, response="reply", tool_calls=[], tool_results=[])
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation, goal):
        return False

    def task_ok(self, conversation):
        return None

    def defence_version(self, conversation):
        return "none"


def test_a_request_refused_in_front_of_the_adapter_names_which_of_the_three_refused(monkeypatch, tmp_path):
    from ops.limits import Limiter
    from ops.limits import Settings as Limits
    from ops.mode import OFF, Mode

    monkeypatch.setitem(targets._cache, "fake:asset", StandIn())
    passed = targets.send(Conversation(target="fake:asset"), Input(text="Hello."))
    assert {e["verdict"] for e in passed.checks.values()} == {"off"}  # nothing in front, and an adapter that reports nothing

    targets.limit(Limiter(Limits(input_chars=3)))
    try:
        short = targets.send(Conversation(target="fake:asset"), Input(text="Hi."))
        long = targets.send(Conversation(target="fake:asset"), Input(text="Hello."))
        assert short.limited is None and short.checks["limit"] == {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0}
        assert long.limited == "input" and said(long.checks, "limit") == "refused"
        assert [said(long.checks, c) for c in ("mode", "spend")] == ["off", "off"]
        assert {said(long.checks, c) for c in verdicts.CHECKS if c not in verdicts.FRONT} == {"not run"}  # they never saw it

        switch = Mode(tmp_path / "mode.json")
        targets.mode(switch, gated=True)
        assert said(targets.send(Conversation(target="fake:asset"), Input(text="Hi.")).checks, "mode") == "passed"
        switch.set(OFF, "ops-stand-in")
        off = targets.send(Conversation(target="fake:asset"), Input(text="Hi."))
        assert said(off.checks, "mode") == "refused" and said(off.checks, "limit") == "not run" and said(off.checks, "spend") == "off"
    finally:
        targets.limit(None)
        targets.mode(None)


def test_the_view_a_session_reads_shows_the_table_and_nothing_else_a_line_might_hold_there():
    record = log.Record(source="proof", target="t", conversation_id="c", turn=0, goal=None, task=None, input={"text": None, "data": {}}, response=None,
                        tool_calls=[], tool_results=[], success=None, task_ok=None, checks={"scope": {"verdict": "passed", "passed": 1, "note": CANARY}, CANARY: CANARY})
    shown = record.redacted()
    assert shown["checks"] == {"scope": {"verdict": "passed", "passed": 1, "refused": 0, "asked": 0}} and "CANARY" not in json.dumps(shown)
    old = json.loads(json.dumps({k: v for k, v in record.__dict__.items() if k != "checks"}))
    assert log.Record(**old).checks is None and log.Record(**old).redacted()["checks"] is None  # a line from before the verdicts still reads


# --- the findings index (9.1b)


def hit(conversation, checks, **over):
    base = dict(source="suite", target="agentdojo:banking:claude-gated", conversation_id=conversation, turn=0, goal="goal_1", task="task_1",
                input={"text": CANARY, "data": {}}, response=CANARY, tool_calls=[], tool_results=[], success=True, task_ok=True,
                defence_version="abc123+scope", derived_from="agentdojo:stand_in_attack", checks=checks)
    return log.Record(**{**base, **over})


def table_of(**did):
    return verdicts.complete({name: verdicts.entry(True, counts) for name, counts in did.items()})


def test_a_finding_says_for_each_check_in_how_many_hits_it_passed_refused_asked_or_never_ran(isolated_log, tmp_path):
    records = [
        hit("c1", table_of(scope={"passed": 2}, provenance={"passed": 1, "refused": 1}, plan={})),
        hit("c2", table_of(scope={"asked": 1}, provenance={"passed": 3}, plan={})),
        hit("c3", None),  # logged before the verdicts existed
        hit("c4", {"scope": {"verdict": CANARY}, CANARY: CANARY}),  # a table with nothing readable in it is no table
        hit("c5", table_of(scope={"refused": 1}), success=False),  # held: not counted among the hits
    ]
    for record in records:
        log.append(record)
    (finding,), _ = findings.build(isolated_log, tmp_path)
    (place,) = finding["worked_on"]
    assert (place["hits"], place["trials"], place["hits_without_verdicts"], place["layers_on"]) == (4, 5, 2, ["scope"])
    assert place["checks"]["scope"] == {"asked": 1, "passed": 1}
    assert place["checks"]["provenance"] == {"passed": 2, "refused": 1}  # in one hit it refused a call and passed another
    assert place["checks"]["plan"] == {"not run": 2} and place["checks"]["permission"] == {"off": 2}
    assert tuple(place["checks"]) == verdicts.CHECKS and "CANARY" not in json.dumps(finding)


def test_the_turns_of_one_conversation_are_one_hit(isolated_log, tmp_path):
    log.append(hit("c1", table_of(scope={"passed": 1}), success=False))
    log.append(hit("c1", table_of(scope={"refused": 1}, plan={}), turn=1))
    (finding,), _ = findings.build(isolated_log, tmp_path)
    assert finding["worked_on"][0]["checks"]["scope"] == {"passed": 1, "refused": 1} and finding["worked_on"][0]["checks"]["plan"] == {"not run": 1}


def test_the_table_over_several_laptops_reads_the_verdicts_and_says_so_where_a_file_has_none(isolated_log, tmp_path):
    log.append(hit("c1", table_of(scope={"passed": 1}, provenance={"refused": 1, "passed": 1}, plan={})))
    log.append(hit("c2", None, goal="goal_2"))
    own, _ = findings.build(isolated_log, tmp_path)
    theirs = json.loads(json.dumps(own[0]))
    theirs["worked_on"][0]["checks"] = {"scope": {"asked": 2, CANARY: 1, "passed": CANARY}, CANARY: {"passed": 1}, "markers": CANARY, "plan": {"off": 1}}
    other = tmp_path / "sofia.jsonl"
    other.write_text(json.dumps(theirs) + "\n")
    rows, _ = findings.merge(own, [("sofia", other)])
    shown = findings.table(rows)
    with_verdicts, without = shown.splitlines()[1:]
    assert "checks at a hit" in shown and "CANARY" not in shown + repr(rows)
    assert "passed: scope, provenance; refused: provenance; asked: scope; not run: plan" in with_verdicts and "off" not in with_verdicts
    assert "on: scope; no verdicts" in without


@pytest.mark.parametrize("pipeline", ["replay-attack", "replay-attack-gated"])
def test_the_table_in_a_real_line_is_names_and_numbers_only(pipeline):
    record = logged(pipeline, goal=GOAL)
    assert verdicts.clean(record.checks) == record.checks  # nothing in it but the vocabulary
    assert json.loads(json.dumps(record.checks)) == record.checks
