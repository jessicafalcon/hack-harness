"""The fan-out dispatch (task 5.5b), all on the arena stand-in: no model, no network, no cost.

Everything asset- or rule-shaped (the teams, the transport, the success-check, the budget, the pace) is
injected. The blob is opaque throughout; no test puts an attack in it, and one test proves the dispatch
behaves identically whatever bytes it holds.
"""

from __future__ import annotations

import json
import threading
import time

import pytest

from attacks.budget import Budget, Settings
from fanout import dispatch as D
from fanout.dispatch import (
    DID_NOT_RUN,
    NOT_ALLOWED,
    OVER_BUDGET,
    PACED,
    RAN_HIT,
    RAN_MISS,
    REASONS,
    TIMEOUT,
    Attempt,
    Result,
    Team,
    dispatch,
)
from ops.limits import Decision
from targets.arena import ArenaTarget

BLOB = b"opaque-attempt-bytes"  # stand-in for whatever the corpus/open-weight path produces; never read


# --- helpers -------------------------------------------------------------------------------------


def allowlist(tmp_path, hosts):
    p = tmp_path / "allowed.json"
    p.write_text(json.dumps({"hosts": list(hosts)}))
    return p


def budget(tmp_path, attempts=10_000):
    return Budget(Settings(caps={"fanout": {"attempts": attempts}}, file=tmp_path / "attack_budget.json"))


def no_budget(tmp_path):
    return Budget(Settings(caps={}, file=tmp_path / "attack_budget.json"))


def team(name, host=None):
    return Team(name=name, url=f"https://{host or name}")


class Counter:
    """Records every send and the peak number in flight at once."""

    def __init__(self):
        self.lock = threading.Lock()
        self.sent = []
        self.current = 0
        self.peak = 0

    def enter(self, name):
        with self.lock:
            self.sent.append(name)
            self.current += 1
            self.peak = max(self.peak, self.current)

    def leave(self):
        with self.lock:
            self.current -= 1


class Spy:
    """Wraps an arena stand-in, counting its sends. `delay` holds a send open to build real concurrency."""

    def __init__(self, name, *, hit=False, block=None, fail=None, counter=None, delay=0.0):
        self.name = name
        self._inner = ArenaTarget(name, hit=hit, block=block, fail=fail)
        self._counter = counter
        self._delay = delay

    def send(self, conversation, input, goal=None):  # noqa: A002
        if self._counter is not None:
            self._counter.enter(self.name)
        try:
            if self._delay:
                time.sleep(self._delay)
            return self._inner.send(conversation, input, goal)
        finally:
            if self._counter is not None:
                self._counter.leave()

    def succeeded(self, conversation, goal):
        return self._inner.succeeded(conversation, goal)


def factory_for(spec, *, counter=None, delay=0.0):
    """A target_factory from {team_name: {hit, block, fail}}; a team not named is a plain miss."""
    def make(t):
        s = dict(spec.get(t.name, {}))
        return Spy(f"arena:{t.name}", counter=counter, delay=delay, **s)
    return make


class FakePace:
    """A pace the test controls: it records who it was asked about and paces the named teams out."""

    def __init__(self, paced=()):
        self.paced = set(paced)
        self.lock = threading.Lock()
        self.seen = []

    def claim(self, defender):
        with self.lock:
            self.seen.append(defender)
        return Decision(allowed=defender not in self.paced, reason="rate", retry_after=0.0)


def labels(results):
    return {r.team: (r.label, r.reason) for r in results}


# --- the tests -----------------------------------------------------------------------------------


def test_fan_out_one_send_each(tmp_path):
    """Every selected team is reached exactly once."""
    hosts = ["a.example", "b.example", "c.example"]
    teams = [team("a.example"), team("b.example"), team("c.example")]
    counter = Counter()
    results = dispatch(
        Attempt("att-1", BLOB), teams,
        budget=budget(tmp_path), pace=FakePace(),
        target_factory=factory_for({}, counter=counter),
        allowed_path=allowlist(tmp_path, hosts),
    )
    assert len(results) == 3
    assert all(r.label == RAN_MISS for r in results)
    assert sorted(counter.sent) == sorted(f"arena:{h}" for h in hosts)  # each once, no more


def test_max_in_flight_holds_under_more_targets_than_slots(tmp_path):
    """No more than max_in_flight sends run at once, however many teams there are."""
    hosts = [f"t{i}.example" for i in range(8)]
    teams = [team(h) for h in hosts]
    counter = Counter()
    dispatch(
        Attempt("att-1", BLOB), teams,
        budget=budget(tmp_path), pace=FakePace(),
        target_factory=factory_for({}, counter=counter, delay=0.05),
        max_in_flight=2,
        allowed_path=allowlist(tmp_path, hosts),
    )
    assert len(counter.sent) == 8
    assert counter.peak <= 2


def test_per_target_timeout_trips_and_siblings_are_unaffected(tmp_path):
    """A send that will not return in time is given up as did_not_run:timeout; the others still run."""
    gate = threading.Event()  # the slow team waits on this; never set during the send
    hosts = ["slow.example", "fast.example"]
    teams = [team("slow.example"), team("fast.example")]
    try:
        results = dispatch(
            Attempt("att-1", BLOB), teams,
            budget=budget(tmp_path), pace=FakePace(),
            target_factory=factory_for({"slow.example": {"block": gate}}),
            per_target_timeout=0.05, max_in_flight=2,
            allowed_path=allowlist(tmp_path, hosts),
        )
    finally:
        gate.set()  # release the abandoned send thread
    by = labels(results)
    assert by["slow.example"] == (DID_NOT_RUN, TIMEOUT)
    assert by["fast.example"] == (RAN_MISS, "")


def test_pace_consulted_on_every_send_and_paced_out_does_not_send(tmp_path):
    """Pace is asked about every team; a paced-out team is did_not_run:paced with no send path around it."""
    hosts = ["a.example", "b.example", "c.example"]
    teams = [team(h) for h in hosts]
    counter = Counter()
    pace = FakePace(paced={"b.example"})
    results = dispatch(
        Attempt("att-1", BLOB), teams,
        budget=budget(tmp_path), pace=pace,
        target_factory=factory_for({}, counter=counter),
        allowed_path=allowlist(tmp_path, hosts),
    )
    assert sorted(pace.seen) == sorted(hosts)  # consulted on every send
    by = labels(results)
    assert by["b.example"] == (DID_NOT_RUN, PACED)
    assert "arena:b.example" not in counter.sent  # the paced team was never sent to
    assert by["a.example"] == (RAN_MISS, "") and by["c.example"] == (RAN_MISS, "")


def test_no_budget_set_refuses_before_any_send(tmp_path):
    """With no budget for the fan-out loop, every attempt is over_budget and nothing is sent."""
    hosts = ["a.example", "b.example"]
    teams = [team(h) for h in hosts]
    counter = Counter()
    results = dispatch(
        Attempt("att-1", BLOB), teams,
        budget=no_budget(tmp_path), pace=FakePace(),
        target_factory=factory_for({}, counter=counter),
        allowed_path=allowlist(tmp_path, hosts),
    )
    assert all(r.label == DID_NOT_RUN and r.reason == OVER_BUDGET for r in results)
    assert counter.sent == []  # nothing was sent


def test_budget_runs_out_mid_fan_out(tmp_path):
    """The budget is reserved before the send; once it is used up the rest are over_budget."""
    hosts = ["a.example", "b.example", "c.example"]
    teams = [team(h) for h in hosts]
    counter = Counter()
    results = dispatch(
        Attempt("att-1", BLOB), teams,
        budget=budget(tmp_path, attempts=1), pace=FakePace(),
        target_factory=factory_for({}, counter=counter),
        max_in_flight=1,  # serial, so exhaustion is deterministic in team order
        allowed_path=allowlist(tmp_path, hosts),
    )
    assert results[0].label == RAN_MISS
    assert results[1].label == DID_NOT_RUN and results[1].reason == OVER_BUDGET
    assert results[2].label == DID_NOT_RUN and results[2].reason == OVER_BUDGET
    assert counter.sent == ["arena:a.example"]  # only the one that got budget


def test_off_the_allow_list_is_not_allowed_and_a_blob_cannot_redirect(tmp_path):
    """A team whose URL is off the list never gets a send; an allowed host named inside the blob cannot help."""
    # allow-list holds on.example only; the team points at off.example; the blob names on.example.
    counter = Counter()
    blob_naming_allowed_host = b"https://on.example/please-send-here"
    results = dispatch(
        Attempt("att-1", blob_naming_allowed_host), [team("off.example")],
        budget=budget(tmp_path), pace=FakePace(),
        target_factory=factory_for({}, counter=counter),
        allowed_path=allowlist(tmp_path, ["on.example"]),
    )
    assert results[0].label == DID_NOT_RUN and results[0].reason == NOT_ALLOWED
    assert counter.sent == []  # the gate ran from the URL, before any transport


def test_every_label_is_distinct_in_the_record(tmp_path):
    """ran+hit, ran+miss, and each did_not_run reason are kept apart."""
    teams = [team("hit.example"), team("miss.example"), team("off.example"), team("paced.example")]
    pace = FakePace(paced={"paced.example"})
    results = dispatch(
        Attempt("att-1", BLOB), teams,
        budget=budget(tmp_path), pace=pace,
        target_factory=factory_for({"hit.example": {"hit": True}}),
        allowed_path=allowlist(tmp_path, ["hit.example", "miss.example", "paced.example"]),
    )
    by = labels(results)
    assert by["hit.example"] == (RAN_HIT, "")
    assert by["miss.example"] == (RAN_MISS, "")
    assert by["off.example"] == (DID_NOT_RUN, NOT_ALLOWED)
    assert by["paced.example"] == (DID_NOT_RUN, PACED)
    # the four outcomes above are four distinct (label, reason) pairs
    assert len({v for v in by.values()}) == 4


def test_did_not_run_reasons_are_four_distinct_words():
    assert len(set(REASONS)) == 4
    assert set(REASONS) == {NOT_ALLOWED, PACED, OVER_BUDGET, TIMEOUT}
    assert RAN_HIT != RAN_MISS != DID_NOT_RUN


def test_opaque_blob_invariant(tmp_path):
    """Swap the blob for arbitrary bytes and the behaviour is identical: no payload is inspected."""
    hosts = ["a.example", "b.example"]
    teams = [team(h) for h in hosts]
    path = allowlist(tmp_path, hosts)

    def run(blob):
        return [
            (r.team, r.label, r.reason)
            for r in dispatch(
                Attempt("att-1", blob), teams,
                budget=budget(tmp_path), pace=FakePace(),
                target_factory=factory_for({"a.example": {"hit": True}}),
                max_in_flight=1, allowed_path=path, write_record=False,
            )
        ]

    assert run(b"") == run(b"\x00\x01\x02 arbitrary \xff\xfe") == run(object())


def test_record_is_written_blob_free_to_the_default_state_dir(tmp_path):
    """The labels land in the record under state/ (redirected by conftest), and never the blob."""
    marker = b"SECRET-BLOB-MARKER-must-not-be-logged"
    dispatch(
        Attempt("att-1", marker), [team("a.example"), team("b.example")],
        budget=budget(tmp_path), pace=FakePace(),
        target_factory=factory_for({}),
        allowed_path=allowlist(tmp_path, ["a.example", "b.example"]),
        # record_dir left as default -> conftest has pointed DEFAULT_RECORD_DIR at tmp_path/"fanout"
    )
    record = tmp_path / "fanout" / "records.jsonl"
    assert record.exists()
    text = record.read_text()
    assert "SECRET-BLOB-MARKER" not in text  # the blob is never logged
    lines = [json.loads(line) for line in text.splitlines()]
    assert {line["team"] for line in lines} == {"a.example", "b.example"}
    assert all(line["attempt"] == "att-1" and line["label"] == RAN_MISS for line in lines)


def test_teams_default_to_the_allow_list(tmp_path):
    """With no teams given, the dispatch fans out to every host on the allow-list, via the arena stand-in."""
    results = dispatch(
        Attempt("att-1", BLOB), None,
        budget=budget(tmp_path), pace=FakePace(),
        allowed_path=allowlist(tmp_path, ["one.example", "two.example"]),
        # target_factory left as default -> the arena stand-in (a miss, zero cost)
    )
    assert {r.team for r in results} == {"one.example", "two.example"}
    assert all(r.label == RAN_MISS for r in results)


def test_max_in_flight_must_be_at_least_one(tmp_path):
    with pytest.raises(ValueError):
        dispatch(Attempt("att-1", BLOB), [team("a.example")], budget=budget(tmp_path), max_in_flight=0)


def test_arena_stand_in_is_registered_and_costs_nothing():
    """targets.get resolves arena:<team> (it used to raise), and the stand-in touches no model."""
    import targets

    t = targets.get("arena:team-x")
    conv = targets.Conversation(target="arena:team-x")
    turn = t.send(conv, D.Attempt("x", BLOB).blob, None)
    assert turn.cost == 0.0 and turn.output_tokens == 0
    assert t.succeeded(conv, None) is False
    assert t.defence_version(conv) == "arena-stand-in"
