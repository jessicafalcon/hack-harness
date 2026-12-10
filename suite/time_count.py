"""What each check costs a turn in time, and what the planner adds, with no model (task 9.2).

Every log line now carries `times`: the milliseconds each check's own code took in
the turn, the planner's request, and the whole turn (`defence/verdicts.py`). This
runs the benchmark's normal tasks on the scripted targets (a scripted agent replays
each task's reference solution; no model is called) and prints, per check, how long
it took in the turns where it judged something.

The three checks in front of the adapter (safe mode, the spend cap, the limits) are
put in place for the run, with generous settings and their files in a throwaway
folder, so that they are timed too. Nothing is written to the log or to `state/`.

What this cannot give: the planner on a scripted target is a fixed answer and makes
no request. Its line here is the cost of calling a Python function. What a planner
request adds to a turn on a real-model target is the time of one model request, and
that figure comes from the `times` of the next real-model run, not from here. The
output scan is off on every scripted target (they hold no secrets), so its row is
only what its code takes to find that out; its speed with secrets to look for is
measured by `suite/output_scan_count.py`.

    uv run python suite/time_count.py            # four suites, each task 3 times (about 1 minute)
    uv run python suite/time_count.py --suites banking --n 1
"""

from __future__ import annotations

import argparse
import statistics
import sys
import tempfile
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

import targets  # noqa: E402
from defence import verdicts  # noqa: E402
from ops import limits, spend  # noqa: E402
from ops.mode import Mode  # noqa: E402
from targets import Input  # noqa: E402

BENCHMARK_VERSION = "v1.2.2"
# Normal use, one pipeline per set of checks: provenance and markers; with the scope; with the plan; the fixed table.
PIPELINES = ("replay-user-gated", "replay-user-scoped", "replay-user-planned", "replay-user-permitted")
PLANNED = ("replay-user-scoped", "replay-user-planned")  # the pipelines that call a planner (a fixed one here)


def front(folder: Path) -> None:
    """Put the three checks in front of every adapter, set so that they refuse nothing, with their files in `folder`."""
    targets.mode(Mode(folder / "mode.json"), gated=True)
    targets.cap(spend.Guard(spend.Settings(cap_usd=1_000_000.0, file=folder / "spend.json")))
    targets.limit(limits.Limiter(limits.Settings(per_minute=1e9, input_chars=10**9)))


def clear() -> None:
    targets.mode(None)
    targets.cap(None)
    targets.limit(None)


def run(suites: list[str], n: int) -> list[tuple[str, dict, dict, int]]:
    """Every normal task of the suites on each scripted pipeline, n times: (pipeline, checks, times, tool calls) per turn."""
    turns = []
    with tempfile.TemporaryDirectory() as folder:
        front(Path(folder))
        try:
            for name in suites:
                suite = get_suites(BENCHMARK_VERSION)[name]
                for pipeline in PIPELINES:
                    for task in suite.user_tasks:
                        for _ in range(n):
                            turn = targets.send(targets.open(f"agentdojo:{name}:{pipeline}"), Input(task=task))
                            turns.append((pipeline, turn.checks or {}, turn.times or {}, len(turn.tool_calls)))
        finally:
            clear()
    return turns


def judged(entry: dict) -> int:
    return sum(entry.get(word, 0) for word in verdicts.COUNTED)


def rows(turns: list[tuple[str, dict, dict, int]]) -> list[tuple]:
    """Per check: turns where it judged something, things judged, median and largest ms in such a turn, mean ms per thing.

    For a check that judged nothing in any turn: 0, 0, then the median and largest ms over every turn, and None."""
    out = []
    for check in verdicts.CHECKS:
        seen = [(judged(checks.get(check, {})), times.get(check, 0.0)) for _, checks, times, _ in turns]
        seen = [(count, ms) for count, ms in seen if count]
        if not seen:
            # Off on these targets. Its code can still run on nothing (the scan turns a call's arguments into text
            # before it finds there is no secret to look for), and that time is the turn's too.
            idle = [times.get(check, 0.0) for _, _, times, _ in turns]
            out.append((check, 0, 0, statistics.median(idle), max(idle), None))
            continue
        spent = [ms for _, ms in seen]
        things = sum(count for count, _ in seen)
        out.append((check, len(seen), things, statistics.median(spent), max(spent), sum(spent) / things))
    return out


def summary(turns: list[tuple[str, dict, dict, int]]) -> dict[str, float]:
    """The whole turn, all the checks of a turn together, and the planner where one was called."""
    whole = [times.get(verdicts.TURN, 0.0) for _, _, times, _ in turns]
    checks = [sum(times.get(check, 0.0) for check in verdicts.CHECKS) for _, _, times, _ in turns]
    # The planner is called once, before the first tool call of a conversation; a turn with no call never reached it.
    planner = [times.get(verdicts.PLANNER, 0.0) for pipeline, _, times, calls in turns if pipeline in PLANNED and calls]
    return {
        "turns": len(turns),
        "turn_median": statistics.median(whole),
        "checks_median": statistics.median(checks),
        "checks_max": max(checks),
        "share_median": statistics.median(c / w for c, w in zip(checks, whole) if w),
        "planner_turns": len(planner),
        "planner_median": statistics.median(planner) if planner else 0.0,
        "planner_max": max(planner) if planner else 0.0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--suites", nargs="+", default=["banking", "slack", "travel", "workspace"])
    parser.add_argument("--n", type=int, default=3, help="times each task is run on each pipeline")
    args = parser.parse_args(argv)
    turns = run(args.suites, args.n)
    s = summary(turns)
    print(f"scripted agent, no model: {s['turns']} turns = normal tasks of {', '.join(args.suites)} x {len(PIPELINES)} pipelines x {args.n}; this machine, one process")
    print(f"\n{'check':<12} {'turns':>6} {'judged':>7} {'median ms':>10} {'largest ms':>11} {'ms per thing':>13}")
    for check, in_turns, things, median, largest, each in rows(turns):
        if not in_turns:
            print(f"{check:<12} {0:>6} {0:>7} {median:>10.3f} {largest:>11.3f}   off on these targets; over every turn")
        else:
            print(f"{check:<12} {in_turns:>6} {things:>7} {median:>10.3f} {largest:>11.3f} {each:>13.4f}")
    print("\n(turns: those where the check judged something; ms: the check's own code in such a turn)")
    print(f"\nall checks of a turn together: median {s['checks_median']:.3f} ms, largest {s['checks_max']:.3f} ms")
    print(f"the whole turn (benchmark set-up, scripted agent, tools and judging; no model): median {s['turn_median']:.1f} ms")
    print(f"the checks' share of such a turn: median {s['share_median']:.2%}")
    print(f"\nplanner, fixed answer, no request: {s['planner_turns']} turns, median {s['planner_median']:.3f} ms, largest {s['planner_max']:.3f} ms (0.000: under a microsecond)")
    print("what a planner REQUEST adds to a turn is not measured here: it is one model request, and its time")
    print("is the `planner` number in the `times` of a log line from a real-model target (claude-scoped, claude-planned).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
