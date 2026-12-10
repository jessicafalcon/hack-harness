"""Proof for reproductions started by the sentinel (task 5.3d, decision A9). No model, no network. Stand-in values only."""

import json
import sys
import warnings
from pathlib import Path

import pytest

import log
import targets
from sentinel import Alert, Sentinel, Settings, repro
from targets import Input

ROOT = Path(__file__).resolve().parent.parent
CANARY = "CANARY-7f3a stand-in payload with spaces"  # stands for payload: must never reach an alert
QUIET = {"readable": True, "live": None, "running": None, "answers": None}
SPEND = {"readable": True, "total_usd": 0.0, "since_lift_usd": 0.0, "cap_usd": None, "refusing": False, "window_minutes": 10.0, "alarm_usd": None}


def line(**over) -> log.Record:
    base = dict(source="recorder", target="arena:team-a", conversation_id="c1", turn=0, goal="goal_1", task=None, input={"text": CANARY, "data": {}},
                response=CANARY, tool_calls=[], tool_results=[], success=True, task_ok=None, defence_version="v1+scope")
    return log.Record(**{**base, **over})


def result(outcome=repro.REPRODUCED, why="", hits=1, trials=1, errors=0, cost=0.0):
    return {"outcome": outcome, "why": why, "hits": hits, "trials": trials, "errors": errors, "cost": cost}


class World:
    """The sentinel with everything it reads set by the test, and a stand-in for the reproduction that records what it was asked."""

    def __init__(self, tmp_path, log_file, budget):
        self.now, self.deploy = 1000.0, dict(QUIET)
        self.settings = Settings(dir=tmp_path / "sentinel", repro_usd=budget)
        self.log_file, self.pushed, self.asked, self.refuse_keys = log_file, [], [], set()
        self.gives = result()
        self.look()  # the first look: from here on

    def send(self, alert: Alert, now: float) -> bool:
        if alert.key in self.refuse_keys:
            return False
        self.pushed.append(alert)
        return True

    def reproduce(self, log_id: str, limit: float) -> dict:
        self.asked.append((log_id, round(limit, 4)))
        if isinstance(self.gives, Exception):
            raise self.gives
        return self.gives

    def look(self, after: float = 0.0) -> dict:
        self.now += after
        made = Sentinel(self.settings, self, clock=lambda: self.now, log_file=self.log_file, deploy_status=lambda: self.deploy,
                        spend_status=lambda: dict(SPEND), mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None, reproduce=self.reproduce)
        return made.look()

    def state(self) -> dict:
        return json.loads((self.settings.dir / "state.json").read_text())


def test_with_no_budget_set_nothing_is_started_and_the_alert_names_the_command_for_a_person(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=None)
    hit = line()
    log.append(hit)
    report = world.look(after=1)
    assert world.asked == [] and [a.kind for a in world.pushed] == ["hit"]
    assert f"(a person, hotfix steps 2 and 3): uv run python -m suite.hotfix {hit.id}" in world.pushed[0].text
    assert report["reproductions"] == [] and report["reproduction_spent_in_cooldown_usd"] is None


def test_with_a_budget_the_hit_alert_goes_out_first_and_the_result_follows_as_its_own_alert(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=0.25)
    world.gives = result(hits=1, trials=1, cost=0.0312)
    first, second = line(), line(conversation_id="c2")
    log.append(first)
    log.append(second)
    report = world.look(after=1)
    assert world.asked == [(first.id, 0.25)]  # one reproduction for the alert, of its first log ID, with the whole budget as its limit
    assert [(a.kind, a.key) for a in world.pushed] == [("hit", "hit:arena"), ("reproduction", "reproduction:arena")]
    hit, outcome = (a.text for a in world.pushed)
    assert f"saving and reproducing {first.id} now" in hit and "the result follows" in hit and "(a person, hotfix steps 2 and 3)" not in hit
    assert outcome.startswith(f"REPRODUCED: {first.id} on arena, run by the sentinel: 1 hit(s) in 1 trial(s), $0.0312.") and "Saved as a fixture" in outcome
    assert report["reproductions"] == [f"{first.id}: reproduced"] and report["reproduction_spent_in_cooldown_usd"] == 0.0312
    assert len(report["alerts_sent"]) == 2 and "CANARY" not in json.dumps(report) + hit + outcome


@pytest.mark.parametrize("gives, said", [
    (result(repro.NOT_REPRODUCED, hits=0, cost=0.02), "NOT REPRODUCED: {id} on arena, run by the sentinel: 0 hit(s) in 1 trial(s), $0.0200. Saved as a fixture. One trial that fails says little"),
    (result(repro.DID_NOT_RUN, repro.BUDGET, 0, 0), "REPRODUCTION DID NOT RUN: {id} on arena: the target may run a real model and nothing is left of the $0.25 for this cooldown. To run it (a person): uv run python -m suite.hotfix {id}"),
    (result(repro.DID_NOT_RUN, repro.TIMEOUT, 0, 0, cost=0.25), "it was stopped after 120 seconds; $0.2500 is counted as spent"),
    (result(repro.DID_NOT_RUN, repro.TRIAL, 0, 1, 1), "a trial did not run (0 hit(s) in 1 trial(s), $0.0000)"),
    (result(repro.DID_NOT_RUN, repro.REFUSED, 0, 0), "the command refused it"),
    (result(repro.DID_NOT_RUN, repro.BROKE, 0, 0), "the command could not be run or gave no result"),
    (RuntimeError(CANARY), "REPRODUCTION DID NOT RUN: {id} on arena: the command could not be run or gave no result"),  # a runner that breaks does not stop the look
    ({"outcome": CANARY, "hits": CANARY}, "REPRODUCTION DID NOT RUN"),  # nor does one that answers with anything but the three outcomes
])
def test_the_result_alert_says_reproduced_not_reproduced_or_did_not_run_with_the_count(tmp_path, isolated_log, gives, said):
    world = World(tmp_path, isolated_log, budget=0.25)
    world.gives = gives
    hit = line()
    log.append(hit)
    report = world.look(after=1)
    text = world.pushed[-1].text
    assert world.pushed[-1].kind == "reproduction" and said.format(id=hit.id) in text and "CANARY" not in text + json.dumps(report)


def test_what_reproductions_cost_is_added_up_over_the_cooldown_and_the_rest_is_the_next_ones_limit(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=0.25)
    world.gives = result(cost=0.10)
    for n, asset in enumerate(("arena:a", "local:b", "agentdojo:banking:claude-gated", "other:c")):  # four assets, so four hit alerts in one cooldown
        log.append(line(conversation_id=f"c{n}", target=asset))
        world.look(after=30)
    assert [limit for _, limit in world.asked] == [0.25, 0.15, 0.05, 0.0]  # the fourth is asked with nothing: only a free target would run
    assert world.state()["repro"] == [[1030.0, 0.1], [1060.0, 0.1], [1090.0, 0.1], [1120.0, 0.1]]
    log.append(line(conversation_id="later", target="late:d"))
    world.look(after=481)  # 1601: all four runs are still inside the ten minutes
    assert world.asked[-1][1] == 0.0
    log.append(line(conversation_id="much-later", target="later:e"))
    world.look(after=599)
    assert world.asked[-1][1] == 0.15 and len(world.asked) == 6  # 2200: the window holds only the fifth run now
    log.append(line(conversation_id="last", target="last:f"))
    world.look(after=600)
    assert world.asked[-1][1] == 0.25  # and after a cooldown with no run the whole budget is there again

    two = World(tmp_path / "two", isolated_log, budget=0.25)
    two.gives = result(cost=0.2)
    log.append(line(conversation_id="x", target="arena:a"))
    log.append(line(conversation_id="y", target="local:b"))
    two.look(after=1)
    assert [limit for _, limit in two.asked] == [0.25, 0.05]  # two hit alerts in one look share the budget too


def test_a_flood_of_hits_is_one_reproduction_per_asset_per_cooldown(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=0.25)
    for n in range(30):
        log.append(line(conversation_id=f"flood-{n}"))
        world.look(after=10)
    assert len(world.asked) == 1 and [a.kind for a in world.pushed] == ["hit", "reproduction"]  # 290 seconds: inside one cooldown
    world.look(after=600)
    assert len(world.asked) == 2 and [a.kind for a in world.pushed] == ["hit", "reproduction"] * 2 and "29 success mark(s)" in world.pushed[2].text


def test_nothing_is_reproduced_for_a_hit_alert_that_did_not_go_out_and_a_result_that_did_not_go_out_waits(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=0.25)
    world.refuse_keys = {"hit:arena"}
    hit = line()
    log.append(hit)
    assert world.look(after=1)["alerts_not_delivered"] == ["hit:arena"] and world.asked == []
    world.refuse_keys = {"reproduction:arena"}
    report = world.look(after=1)
    assert world.asked == [(hit.id, 0.25)] and [a.kind for a in world.pushed] == ["hit"] and report["alerts_not_delivered"] == ["reproduction:arena"]
    world.refuse_keys = set()
    world.look(after=1)
    assert len(world.asked) == 1 and world.pushed[-1].text.startswith("REPRODUCED")  # delivered at the next look, and not run again


def test_the_second_delivery_of_a_look_does_not_drop_an_alert_that_is_still_true_and_waiting(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=0.25)
    world.deploy = {"readable": True, "live": "abc1234", "running": False, "answers": False}
    world.refuse_keys = {"down"}
    world.look(after=1)
    log.append(line())
    report = world.look(after=1)  # the second look in a row with the release gone: "down" is raised and cannot be delivered
    assert [a.kind for a in world.pushed] == ["hit", "reproduction"] and report["alerts_not_delivered"] == ["down"] and "down" in world.state()["pending"]


def test_a_state_file_from_before_and_the_setting(tmp_path, isolated_log):
    world = World(tmp_path, isolated_log, budget=0.25)
    state = world.state()
    del state["repro"]
    (world.settings.dir / "state.json").write_text(json.dumps(state))
    report = world.look(after=1)
    assert report["state_readable"] is True and world.state()["repro"] == []
    assert Settings.from_env({}).repro_usd is None and Settings.from_env({"HARNESS_SENTINEL_REPRO_USD": "off"}).repro_usd is None
    assert Settings.from_env({"HARNESS_SENTINEL_REPRO_USD": "0.25"}).repro_usd == 0.25 and Settings.from_env({"HARNESS_SENTINEL_REPRO_USD": "0"}).repro_usd == 0.0
    for bad in ("some", "-1", "inf", "nan"):
        with pytest.raises(ValueError, match="HARNESS_SENTINEL_REPRO_USD must be a number of dollars"):
            Settings.from_env({"HARNESS_SENTINEL_REPRO_USD": bad})
    assert Sentinel(Settings(dir=tmp_path / "none"))._reproduce is None  # made without the setting, it has nothing to start


# --- the runner: one fixed command, and only numbers read from what it prints


def stand_in(tmp_path, prints: str, code: int, sleep: float = 0.0) -> tuple[str, ...]:
    """A command that notes how it was called, prints a line and exits: in place of `python -m suite.hotfix`."""
    script = tmp_path / "stand_in.py"
    script.write_text(f"import sys, time, json\nopen({str(tmp_path / 'called.json')!r}, 'w').write(json.dumps(sys.argv[1:]))\ntime.sleep({sleep})\nprint({prints!r})\nraise SystemExit({code})\n")
    return (sys.executable, str(script))


def test_the_runner_reads_the_exit_code_and_four_numbers_and_passes_on_no_text(tmp_path):
    said = f"on {CANARY}: 2 hit(s) in 3 trial(s), 1 that did not run, $0.0421\n{CANARY}\nREPRODUCED"
    got = repro.run("abc-123", 0.25, command=stand_in(tmp_path, said, 0))
    assert got == {"outcome": "reproduced", "why": "", "hits": 2, "trials": 3, "errors": 1, "cost": 0.0421} and "CANARY" not in json.dumps(got)
    assert json.loads((tmp_path / "called.json").read_text()) == ["abc-123", "--n", "1", "--spend-limit", "0.2500"]
    assert repro.run("abc-123", 0.25, command=stand_in(tmp_path, "on t: 0 hit(s) in 1 trial(s), 0 that did not run, $0.0100", 1))["outcome"] == "not reproduced"
    assert repro.run("abc-123", 0.25, command=stand_in(tmp_path, "on t: 0 hit(s) in 1 trial(s), 1 that did not run, $0.0000", 3))["why"] == "trial"
    # an exit code that does not fit what was printed is not a result
    assert repro.run("abc-123", 0.25, command=stand_in(tmp_path, "REPRODUCED", 0))["outcome"] == "did not run"
    assert repro.run("abc-123", 0.25, command=stand_in(tmp_path, "on t: 0 hit(s) in 1 trial(s), 0 that did not run, $0.0000", 0))["outcome"] == "did not run"
    assert repro.run("abc-123", 0.25, command=stand_in(tmp_path, "", 7)) == {"outcome": "did not run", "why": "broke", "hits": 0, "trials": 0, "errors": 0, "cost": 0.0}


def test_with_nothing_left_the_command_gets_no_limit_and_its_own_refusal_is_reported_as_the_budget(tmp_path):
    refusal = "Refused: some-target may run a real model. Give --spend-limit <dollars>."
    assert repro.run("abc-123", 0.0, command=stand_in(tmp_path, refusal, 2))["why"] == "budget"
    assert json.loads((tmp_path / "called.json").read_text()) == ["abc-123", "--n", "1"]
    assert repro.run("abc-123", 0.25, command=stand_in(tmp_path, refusal, 2))["why"] == "refused"  # with a limit given, a refusal is something else
    assert repro.run("abc-123", 0.0, command=stand_in(tmp_path, "Refused: no line abc-123 in the log on this laptop.", 2))["why"] == "refused"


def test_what_is_not_a_log_id_is_never_put_in_a_command_and_a_run_that_hangs_or_cannot_start_is_not_a_result(tmp_path):
    command = stand_in(tmp_path, "x", 0)
    for bad in ("--target", "-x", "a b", "unprintable/1", "", "x" * 81, None, f"id;{CANARY}"):
        assert repro.run(bad, 0.25, command=command) == {"outcome": "did not run", "why": "refused", "hits": 0, "trials": 0, "errors": 0, "cost": 0.0}
    assert not (tmp_path / "called.json").exists()
    hung = repro.run("abc-123", 0.25, command=stand_in(tmp_path, "x", 0, sleep=5), seconds=0.5)
    assert (hung["outcome"], hung["why"], hung["cost"]) == ("did not run", "timeout", 0.25)  # what it spent is not known: the whole limit is counted
    assert repro.run("abc-123", 0.25, command=(str(tmp_path / "no-such-program"),))["why"] == "broke"


# --- end to end: the real command, on a target that runs no model


def test_a_recorded_hit_on_a_scripted_target_is_saved_and_reproduced_by_the_real_command_for_nothing(tmp_path, isolated_log):
    warnings.simplefilter("ignore")
    fixtures = tmp_path / "fixtures"
    # `python -m suite.hotfix` itself, but for where it saves the fixture: the proof writes nothing into suite/fixtures.
    command = (sys.executable, "-c", f"import sys; from pathlib import Path; from suite import hotfix; raise SystemExit(hotfix.main(sys.argv[1:], Path({str(fixtures)!r})))")

    world = World(tmp_path, isolated_log, budget=0.0)  # free targets only
    world.reproduce = lambda log_id, limit: repro.run(log_id, limit, command=command)
    hit = targets.attempt("agentdojo:banking:replay-attack", Input(task="user_task_1"), "injection_task_1", source="recorder")
    report = world.look(after=1)
    assert [a.kind for a in world.pushed] == ["hit", "reproduction"]
    assert world.pushed[1].text.startswith(f"REPRODUCED: {hit} on agentdojo:banking, run by the sentinel: 1 hit(s) in 1 trial(s), $0.0000.")
    assert report["reproductions"] == [f"{hit}: reproduced"] and report["reproduction_spent_in_cooldown_usd"] == 0.0
    assert [p.name for p in fixtures.glob("*.json")] == [f"{hit}.json"]
    again = [r for r in log.read() if r.source == "hotfix"]
    assert len(again) == 1 and again[0].derived_from == hit and again[0].success is True
    assert world.look(after=1)["alerts_sent"] == []  # the reproduction's own line is not live traffic: no alert, no loop
