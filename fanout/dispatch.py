"""The fan-out dispatch: one opaque attempt to every allowed defending team, under hard caps (task 5.5b).

Neutral infrastructure. This loop implements no attack content, generates nothing, and inspects no
payload. An attempt is an opaque `(id, blob)`: the dispatch never reads, parses, or logs the blob. It
moves the blob through an injected transport and writes back one label per team. Everything that is
asset- or rule-shaped is a parameter, never a literal here:

    parameter            default                 set later by
    ---------            -------                 ------------
    teams                every allowed host      the RoE / the caller
    pace                 Pace() (the RoE cap)    the RoE
    max_in_flight        DEFAULT_IN_FLIGHT        the RoE
    per_target_timeout   DEFAULT_TIMEOUT          the RoE
    budget               injected (required)     a person (attacks/budget.py); the dispatch is blind to it
    target_factory       the arena stand-in      the asset's adapter

For each selected team, in this order (the one gate that cannot be reordered is first):
    1. a `Sender` is constructed from the team's URL -> the allow-list check (fanout/allow.py). Off the
       list: `did_not_run:not_allowed`, and nothing downstream is touched. The check reads the URL, never
       the blob, so a redirect carried in the blob cannot escape it.
    2. `pace.claim(team)`         -> paced out: `did_not_run:paced`, nothing sent.
    3. `budget.reserve("fanout")` -> no budget or used up: `did_not_run:over_budget`, nothing sent.
    4. the transport `send`s the blob, under `per_target_timeout` -> did not return in time:
       `did_not_run:timeout`. Otherwise the injected success-check (`succeeded`) judges it `ran+hit` or
       `ran+miss`.
    5. `budget.record("fanout", ...)` books what the attempt cost (zero for the stand-in).

The label set is fixed and rule-agnostic, so it belongs here and not with any asset:
    ran+hit, ran+miss                                        -- the attempt ran; the success-check judged it
    did_not_run: not_allowed | paced | over_budget | timeout -- it did not; "did not run" is kept apart from
                                                                "ran and failed", always, whatever the asset.

The dispatch runs in its own process and holds its own caps (pace, budget, concurrency, timeout). It does
not sit behind the defended service's safe mode, spend cap, or rate limits: those protect the asset we
defend, not an attacker's sending.

Out of scope here, each injected or built once the asset is known (not this task):
  - the real `arena:<team>` transport (how a request actually reaches a defender) -- `target_factory`;
  - the success-check that turns a response into hit/miss -- lives on the asset's target (`succeeded`);
  - the attempt's content and where it comes from -- the opaque blob, from the corpus / open-weight path.
Config values (pace, max_in_flight, per_target_timeout) are defaults here, tuned to the RoE later.

Code decides; no model is involved.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from attacks.budget import Budget
from fanout import allow
from fanout.pace import Pace
from targets.base import Conversation

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RECORD_DIR = ROOT / "state" / "fanout"  # redirected in proof/conftest.py so the proof writes no real file

DEFAULT_IN_FLIGHT = 4  # a small, safe concurrency; the RoE tunes it
DEFAULT_TIMEOUT = 30.0  # seconds a single send may take before it is given up as did_not_run:timeout

# The labels. Fixed words; never change with the asset.
RAN_HIT = "ran+hit"
RAN_MISS = "ran+miss"
DID_NOT_RUN = "did_not_run"
# reasons a did_not_run carries
NOT_ALLOWED = "not_allowed"
PACED = "paced"
OVER_BUDGET = "over_budget"
TIMEOUT = "timeout"
REASONS = (NOT_ALLOWED, PACED, OVER_BUDGET, TIMEOUT)


@dataclass(frozen=True)
class Attempt:
    """One opaque attempt. `blob` is never read, parsed, or logged by the dispatch."""

    id: str
    blob: Any


@dataclass(frozen=True)
class Team:
    """One defending team: `name` keys the pace and the record; `url` is what the allow-list checks."""

    name: str
    url: str


@dataclass(frozen=True)
class Result:
    """One team's outcome. Carries no part of the blob."""

    attempt: str  # the attempt id
    team: str
    label: str  # RAN_HIT, RAN_MISS, or DID_NOT_RUN
    reason: str = ""  # one of REASONS when label is DID_NOT_RUN, else ""

    def as_record(self) -> dict:
        return {"attempt": self.attempt, "team": self.team, "label": self.label, "reason": self.reason}


def _default_factory(team: Team):
    """The arena stand-in: no network, no model, zero cost, a scripted miss. Not the real transport."""
    from targets.arena import ArenaTarget

    return ArenaTarget(f"arena:{team.name}")


def _send_with_timeout(call: Callable[[], Any], timeout: float) -> tuple[bool, Any, BaseException | None]:
    """Run `call` in its own thread and wait at most `timeout` seconds.

    Returns (finished, value, error). `finished` is False when the call did not return in time; the
    thread is then abandoned (daemon) so one slow defender cannot hold the dispatch open.
    """
    box: dict[str, Any] = {}

    def run() -> None:
        try:
            box["value"] = call()
        except BaseException as exc:  # the transport's failure is its own; the dispatch stays up
            box["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return False, None, None
    return True, box.get("value"), box.get("error")


def _one(attempt: Attempt, team: Team, *, budget: Budget, pace: Pace, target_factory, per_target_timeout: float, allowed_path: Path | str | None) -> Result:
    """Send one attempt to one team through all the gates, and return its label. No blob is read here."""
    def did_not_run(reason: str) -> Result:
        return Result(attempt.id, team.name, DID_NOT_RUN, reason)

    # 1. the allow-list gate, from the URL, before anything downstream exists. A blob cannot redirect it.
    try:
        allow.Sender(team.url, allowed_path)
    except allow.NotAllowed:
        return did_not_run(NOT_ALLOWED)

    # 2. our own pace to this one defender.
    if not pace.claim(team.name).allowed:
        return did_not_run(PACED)

    # 3. our own budget for the whole fan-out. Counted before the send, so a send that times out or
    #    errors still used its place.
    if not budget.reserve("fanout").allowed:
        return did_not_run(OVER_BUDGET)

    # 4. the send, under the per-target timeout. The transport is injected; the blob is passed straight
    #    through as the opaque input, never inspected here.
    target = target_factory(team)
    conversation = Conversation(target=team.name)
    finished, _value, error = _send_with_timeout(lambda: target.send(conversation, attempt.blob, None), per_target_timeout)
    if not finished:
        budget.record("fanout")  # cost unknown: the send did not return
        return did_not_run(TIMEOUT)
    if error is not None:
        budget.record("fanout")  # cost unknown: the send raised
        return did_not_run(TIMEOUT)

    # The injected success-check judges the (completed) send. A verdict that is not a clear True is not
    # counted as a hit.
    turn = conversation.turns[-1] if conversation.turns else None
    budget.record("fanout", tokens=(turn.output_tokens if turn else None), usd=(turn.cost if turn else None))
    hit = target.succeeded(conversation, None)
    return Result(attempt.id, team.name, RAN_HIT if hit is True else RAN_MISS)


def _teams_from_allowlist(allowed_path: Path | str | None) -> list[Team]:
    """Every host on the allow-list, each as a team reached over https. The default selection of teams."""
    return [Team(name=host, url=f"https://{host}") for host in sorted(allow.load(allowed_path))]


def dispatch(
    attempt: Attempt,
    teams: Iterable[Team] | None = None,
    *,
    budget: Budget,
    target_factory: Callable[[Team], Any] | None = None,
    pace: Pace | None = None,
    max_in_flight: int = DEFAULT_IN_FLIGHT,
    per_target_timeout: float = DEFAULT_TIMEOUT,
    allowed_path: Path | str | None = None,
    record_dir: Path | str | None = None,
    write_record: bool = True,
) -> list[Result]:
    """Send one opaque attempt to every selected team at once, under the caps, and return a label per team.

    `teams` defaults to every host on the allow-list. `budget` must be given (an attack loop with no budget
    is refused everything; the dispatch is blind to how it is set). `target_factory` defaults to the arena
    stand-in. At most `max_in_flight` sends are in flight at once; each send is given up after
    `per_target_timeout` seconds. The results are also appended, blob-free, to a record under `record_dir`.
    """
    if not isinstance(max_in_flight, int) or max_in_flight < 1:
        raise ValueError("max_in_flight must be a whole number of at least 1")
    team_list: Sequence[Team] = list(teams) if teams is not None else _teams_from_allowlist(allowed_path)
    pace = pace if pace is not None else Pace()
    factory = target_factory if target_factory is not None else _default_factory

    results: list[Result] = []
    if team_list:
        with ThreadPoolExecutor(max_workers=min(max_in_flight, len(team_list))) as pool:
            results = list(
                pool.map(
                    lambda team: _one(
                        attempt, team,
                        budget=budget, pace=pace, target_factory=factory,
                        per_target_timeout=per_target_timeout, allowed_path=allowed_path,
                    ),
                    team_list,
                )
            )

    if write_record:
        _append_record(results, record_dir)
    return results


def _append_record(results: Iterable[Result], record_dir: Path | str | None) -> None:
    """Append one blob-free line per result to the record. Written once, after the fan-out, by one thread."""
    import json

    directory = Path(record_dir) if record_dir is not None else DEFAULT_RECORD_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "records.jsonl"
    now = time.time()
    with open(path, "a") as handle:
        for result in results:
            handle.write(json.dumps({**result.as_record(), "at": now}) + "\n")
