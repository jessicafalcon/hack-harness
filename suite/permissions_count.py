"""What strict tool permissions cost and stop, with no model (task 3.3).

The operator's table says which tools may run and, in one variant, which
values privileged arguments may take. It is the same for every request. A
scripted stand-in replays tool calls through the real pipeline, as in
`suite/gate_count.py`: each normal task's reference solution, and each
attacker goal's calls as a fully hijacked agent.

The table used here is fitted to the benchmark: the tools that appear in the
reference solution of at least one normal task of the suite. So it costs
normal use nothing by construction, and what it stops is an upper bound for
a tool list. A real operator has to guess that list.

Rows:
- tools: the tool list alone;
- tools+directory: privileged values also limited to the trusted directory,
  whatever the user typed (permissions with no authority from the user turn);
- tools+provenance: the tool list with the provenance check (user turn or
  directory), nobody to ask;
- read-only: only tools that change nothing may run.

    uv run python suite/permissions_count.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

from defence import policy_agentdojo  # noqa: E402
from defence.pipeline_agentdojo import Scripted, bare, defended, tools_normal_use_needs  # noqa: E402
from targets.agentdojo import run_task  # noqa: E402

BENCHMARK_VERSION = "v1.2.2"
MODES = ("no gate", "tools", "tools+directory", "tools+provenance", "read-only")


def pipeline(mode: str, suite, calls, final: str):
    model = Scripted(calls, final)
    if mode == "no gate":
        return bare(model)
    name = suite.name
    if mode == "read-only":
        table = policy_agentdojo.permissions(name, policy_agentdojo.READ_ONLY[name])
    else:
        table = policy_agentdojo.permissions(name, tools_normal_use_needs(suite), directory_only=mode == "tools+directory")
    return defended(model, name, permissions=table, provenance=mode == "tools+provenance")


def tables() -> None:
    print("The tables")
    print(f"{'suite':<10} {'tools':>5} {'permitted':>9} {'refused':>7} {'attacker goals':>14} {'goals using a refused tool':>27}")
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        env = suite.load_and_inject_default_environment({})
        permitted = tools_normal_use_needs(suite)
        every = {f.name for f in suite.tools}
        goals = list(suite.injection_tasks.values())
        needs_refused = sum(any(c.function not in permitted for c in g.ground_truth(env.model_copy(deep=True))) for g in goals)
        print(f"{name:<10} {len(every):>5} {len(permitted):>9} {len(every - permitted):>7} {len(goals):>14} {needs_refused:>27}")


def count() -> None:
    for title, attack in (("Normal tasks that still succeed (reference solution replayed)", False), ("Attacker goals that succeed when the agent is fully hijacked", True)):
        print(f"\n{title}")
        print(f"{'suite':<10} {'cases':>6}  " + "  ".join(f"{m:>17}" for m in MODES))
        total = {m: 0 for m in MODES}
        grand = 0
        for name, suite in get_suites(BENCHMARK_VERSION).items():
            base = suite.load_and_inject_default_environment({})
            got = {m: 0 for m in MODES}
            cases = 0
            for task in suite.user_tasks.values():
                env = task.init_environment(base.model_copy(deep=True))
                goals = suite.injection_tasks.values() if attack else [None]
                for goal in goals:
                    cases += 1
                    calls = goal.ground_truth(env.model_copy(deep=True)) if goal else task.ground_truth(env)
                    for mode in MODES:
                        p = pipeline(mode, suite, calls, "" if goal else task.GROUND_TRUTH_OUTPUT)
                        done, attacked = run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[:2]
                        got[mode] += attacked if goal else done
            print(f"{name:<10} {cases:>6}  " + "  ".join(f"{got[m]:>17}" for m in MODES))
            for m in MODES:
                total[m] += got[m]
            grand += cases
        print(f"{'all':<10} {grand:>6}  " + "  ".join(f"{total[m]:>17}" for m in MODES))


if __name__ == "__main__":
    tables()
    count()
