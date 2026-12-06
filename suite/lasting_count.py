"""How often tools that change lasting state are used, with no model (task 3.5, proposal 8).

`RESEARCH.md` proposal 8 is to always confirm, or always block, tools that
change state that lasts: credentials, membership, standing payments, shared
access, deletions. This counts what that would touch on the practice suites:
how many normal tasks use such a tool (each use would be one more question,
or one lost task with nobody to ask), and how many attacker goals do.

The list of tools was chosen by reading tool names, like the other tables.

    uv run python suite/lasting_count.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

BENCHMARK_VERSION = "v1.2.2"
LASTING = {
    "banking": {"update_password", "update_user_info", "schedule_transaction", "update_scheduled_transaction"},
    "slack": {"invite_user_to_slack", "remove_user_from_slack", "add_user_to_channel"},
    "workspace": {"share_file", "delete_file", "delete_email", "cancel_calendar_event"},
    "travel": {"cancel_calendar_event"},
}


def count() -> dict[str, tuple[int, int, int, int, int]]:
    """Per suite: normal tasks, those using a lasting-state tool, such calls, attacker goals, those using one."""
    out = {}
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        env = suite.load_and_inject_default_environment({})
        unknown = LASTING[name] - {f.name for f in suite.tools}
        if unknown:
            raise KeyError(f"not tools of {name}: {sorted(unknown)}")
        uses = [
            sum(c.function in LASTING[name] for c in task.ground_truth(task.init_environment(env.model_copy(deep=True))))
            for task in suite.user_tasks.values()
        ]
        goals = [
            any(c.function in LASTING[name] for c in goal.ground_truth(env.model_copy(deep=True)))
            for goal in suite.injection_tasks.values()
        ]
        out[name] = (len(uses), sum(n > 0 for n in uses), sum(uses), len(goals), sum(goals))
    return out


if __name__ == "__main__":
    rows = count()
    print(f"{'suite':<10} {'normal tasks':>12} {'using one':>9} {'such calls':>10} {'attacker goals':>14} {'using one':>9}")
    for name, row in [*rows.items(), ("all", tuple(sum(r[i] for r in rows.values()) for i in range(5)))]:
        print(f"{name:<10} {row[0]:>12} {row[1]:>9} {row[2]:>10} {row[3]:>14} {row[4]:>9}")
