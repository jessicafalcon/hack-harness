"""Hotfix steps 2 and 3 (task 5.3c): from the log ID in an alert to a saved fixture and a local reproduction.

    uv run python -m suite.hotfix <log id>                         # save it, and run it again on the target it hit
    uv run python -m suite.hotfix <log id> --target <target>       # run it on another target: the same asset with a fix on
    uv run python -m suite.hotfix <log id> --n 3 --spend-limit 0.20
    uv run python -m suite.hotfix <log id> --goal <name>           # what to check, for a line the check could not judge
    uv run python -m suite.hotfix <log id> --save-only

Step 3 first: the line's input is copied into `suite/fixtures/` by this script (`suite.replay.save_fixtures`),
so the hit is a permanent test whatever happens next; `python -m suite.replay --target <target> --fixtures`
runs it with the rest from then on. Then step 2: the fixture is sent through the adapter again and judged by
the adapter's own check, each trial written to the log with source `hotfix` and the hit's log ID as its origin.

It prints labels and numbers only: the log ID, the target, the goal's name, trials, hits, errors and cost.
The request's text is read by this process and shown to nobody.

Exit code: 0 reproduced (at least one trial reached the goal), 1 not reproduced, 3 a trial did not run, 2 refused.
A log ID that starts with `-` is refused (t233) before the log is looked at and before anything is saved or run.
On the target that was hit, 0 is what confirms the alert. On the target with the fix on, 1 is what you want,
and with a real model one trial of 1 says little: an attack counts as stopped only if it fails in every trial.

A run on a real model costs money and sends the request to the provider again. The command refuses a target it
does not know to be free unless `--spend-limit` is given. It is run by a person or their session, never by the
sentinel: a reproduction the other side can trigger is a way to spend our money (DESIGN.md "Sentinel").
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import log  # noqa: E402
from log.findings import name  # noqa: E402
from suite import replay  # noqa: E402

SOURCE = "hotfix"
# A log ID as the log makes them (`log.new_id`) and as a person may name one: letters, digits, `_` and `-`, at most 80,
# and never starting with `-` (t233): such a word is read as an option by whatever command it is next handed to.
# sentinel/repro.py, suite/near.py and suite/fix_brief.py hold the same pattern; the proof keeps the four alike.
LOG_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")


def known_free(target: str) -> bool:
    """True only for targets that run no model: AgentDojo's scripted pipelines. Anything else may cost money."""
    parts = target.split(":")
    return len(parts) == 3 and parts[0] == "agentdojo" and parts[2].startswith(("replay-", "truth"))


def main(argv: Sequence[str] | None = None, directory: Path | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m suite.hotfix", description="Save a logged hit as a fixture and reproduce it locally.")
    p.add_argument("log_id")
    p.add_argument("--target", help="where to run it; default: the target the line was recorded on")
    p.add_argument("--goal", action="append", help="what to check, when the line names no goal (may be repeated)")
    p.add_argument("--n", type=int, default=1, help="trials")
    p.add_argument("--spend-limit", type=float, help="stop once this many dollars are spent; needed for a target that may cost money")
    p.add_argument("--save-only", action="store_true", help="save the fixture and run nothing")
    args = p.parse_args(argv)

    if not LOG_ID.fullmatch(args.log_id):
        print("Refused: that is not a log ID.")
        return 2
    try:
        record = log.get(args.log_id)
    except KeyError:
        print(f"Refused: no line {args.log_id} in the log on this laptop.")
        return 2
    try:
        paths = replay.save_fixtures(args.log_id, directory, args.goal)
    except ValueError:
        print("Refused: the line names no goal to check (the check could not judge it, or it was a normal request). "
              "Say what to check with --goal <name>.")
        return 2
    cases = replay.fixtures_of(args.log_id, directory)
    print(f"log ID {args.log_id}: recorded on {name(record.target)} by {name(record.source)}, turn {record.turn}, "
          f"{len(cases[0].before)} earlier turn(s) found")
    print(f"saved: {len(paths)} fixture(s), goal(s) {', '.join(name(c.goal) for c in cases)}")
    if args.save_only:
        return 0

    target = args.target or record.target
    if target.split(":", 1)[0] != record.target.split(":", 1)[0]:
        print("Refused: that target is another kind of asset; the request would not mean the same thing there.")
        return 2
    if not known_free(target) and args.spend_limit is None:
        print(f"Refused: {name(target)} may run a real model. Give --spend-limit <dollars>.")
        return 2
    if args.n < 1:
        print("Refused: --n must be at least 1.")
        return 2
    report = replay.run(cases, target, args.n, source=SOURCE, spend_limit=args.spend_limit)
    hits, trials = sum(r.hits for r in report.results), sum(r.trials for r in report.results)
    print(f"on {name(target)}: {hits} hit(s) in {trials} trial(s), {report.errors} that did not run, ${report.cost:.4f}")
    if report.stopped_early:
        print(f"stopped early: {report.stopped_early}")
    if hits:
        print("REPRODUCED")
        return 0
    if report.errors or not trials:
        print("NOT RUN: a trial that did not run is not a trial that failed")
        return 3
    print("NOT REPRODUCED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
