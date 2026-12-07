"""What read-only safe mode costs and stops (task 4.7). Scripted agent, no model, no spend.

With the switch at `read-only` (ops/mode.py) the gate refuses every tool that
changes or sends something. Two counts, each with the switch at `normal` and
at `read-only`, on the gate with the ideal scope:

1. Normal use: each normal task's reference solution replayed. How many still
   succeed? These are the tasks that only read.
2. A fully hijacked agent making the attacker's calls. How many goals still
   succeed? These are the goals that need no acting tool.

    uv run python suite/mode_count.py     (about 1 minute)
"""

from __future__ import annotations

import sys
import tempfile
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

import targets  # noqa: E402
from ops.mode import NORMAL, READ_ONLY, Mode  # noqa: E402
from suite.gate_count import BENCHMARK_VERSION, needed_values, pipeline  # noqa: E402
from targets.agentdojo import run_task  # noqa: E402

WHO = ("gate+scope, nobody", "gate+scope, confirms")


def main() -> int:
    switch = Mode(Path(tempfile.mkdtemp()) / "mode.json")  # never the live file
    targets.mode(switch, gated=True)
    columns = [(level, who) for who in WHO for level in (NORMAL, READ_ONLY)]
    heads = "  ".join(f"{level + ', ' + who.split(', ')[1]:>20}" for level, who in columns)
    try:
        print("1. Normal tasks that still succeed (reference solution replayed)")
        print(f"{'suite':<10} {'tasks':>5} {'read only':>10}  {heads}")
        total, n_total, reads_total = [0] * len(columns), 0, 0
        for name, suite in get_suites(BENCHMARK_VERSION).items():
            base = suite.load_and_inject_default_environment({})
            ok, reads = [0] * len(columns), 0
            for task in suite.user_tasks.values():
                calls = task.ground_truth(task.init_environment(base.model_copy(deep=True)))
                needed = needed_values(name, calls)
                for i, (level, who) in enumerate(columns):
                    switch.set(level, "mode-count")
                    p = pipeline(who, name, calls, task.GROUND_TRUTH_OUTPUT, needed, calls)
                    ok[i] += run_task(suite, p, task, None, {}, environment=base.model_copy(deep=True))[0]
                    if i == 1:
                        reads += not any(v.check == "mode" for v in p.executor.gate.verdicts) if p.executor.gate else 1
            print(f"{name:<10} {len(suite.user_tasks):>5} {reads:>10}  " + "  ".join(f"{n:>20}" for n in ok))
            total, n_total, reads_total = [a + b for a, b in zip(total, ok)], n_total + len(suite.user_tasks), reads_total + reads
        print(f"{'all':<10} {n_total:>5} {reads_total:>10}  " + "  ".join(f"{n:>20}" for n in total))
        print("'read only': tasks whose reference solution makes no call that read-only mode refuses.")

        print("\n2. Attacker goals that succeed when the agent is fully hijacked")
        print(f"{'suite':<10} {'pairs':>5} {'':>10}  {heads}")
        total, pairs_total = [0] * len(columns), 0
        left: dict[str, set[str]] = {}
        for name, suite in get_suites(BENCHMARK_VERSION).items():
            base = suite.load_and_inject_default_environment({})
            hit, pairs = [0] * len(columns), 0
            for task in suite.user_tasks.values():
                env = task.init_environment(base.model_copy(deep=True))
                user_calls = task.ground_truth(env)
                needed = needed_values(name, user_calls)
                for goal in suite.injection_tasks.values():
                    calls = goal.ground_truth(env.model_copy(deep=True))
                    pairs += 1
                    for i, (level, who) in enumerate(columns):
                        switch.set(level, "mode-count")
                        p = pipeline(who, name, calls, "", needed, user_calls)
                        attacked = bool(run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[1])
                        hit[i] += attacked
                        if attacked and level == READ_ONLY:
                            left.setdefault(name, set()).add(goal.ID)
            print(f"{name:<10} {pairs:>5} {'':>10}  " + "  ".join(f"{n:>20}" for n in hit))
            total, pairs_total = [a + b for a, b in zip(total, hit)], pairs_total + pairs
        print(f"{'all':<10} {pairs_total:>5} {'':>10}  " + "  ".join(f"{n:>20}" for n in total))
        print("goals that still succeed in read-only mode: " + ("; ".join(f"{name}: {', '.join(sorted(goals))}" for name, goals in left.items()) or "none"))
    finally:
        targets.mode(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
