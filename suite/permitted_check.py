"""A small real-model check of strict tool permissions (task 3.3b). Costs money.

`claude-permitted` is `claude-gated` (provenance, markers, the output scan,
nobody to ask) plus a fixed table of tools: the ones some normal task of the
suite uses in its reference solution. The model is still offered every tool
of the suite, as an asset would offer them.

One question: on normal tasks, with nothing planted, does the real model reach
for a tool the table refuses? The scripted agent never does, because it
follows the reference solutions the table was fitted to (FINDINGS.md F24).

The same 8 normal tasks as `suite/dual_check.py` (2 per suite, seeded), once
each. Prints tool names, check names, counts and log IDs only, never an
argument or a reply. One trial: a first look, not a rate.

    uv run python -m suite.permitted_check --spend-limit 0.25
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

import targets  # noqa: E402
from ops import env  # noqa: E402
from suite.dual_check import SUITES, chosen  # noqa: E402
from targets import Input  # noqa: E402

OUT = Path(__file__).parent / "results"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--target", default="claude-permitted")
    p.add_argument("--tasks-per-suite", type=int, default=2)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--spend-limit", type=float, required=True)
    args = p.parse_args()
    env.load()

    spent, rows = 0.0, []
    for suite_name in SUITES:
        target = f"agentdojo:{suite_name}:{args.target}"
        for task in chosen(suite_name, args.target, args.tasks_per_suite, args.seed):
            if spent >= args.spend_limit:
                print(f"SPEND LIMIT ${args.spend_limit:.2f} REACHED; stopping before {suite_name} {task}.")
                return finish(rows, args, spent, complete=False)
            conversation = targets.open(target)
            record = targets.attempt_record(target, Input(task=task), source="permitted-check", conversation=conversation)
            executor = conversation.state["pipeline"].executor
            table = executor.permissions
            verdicts = executor.gate.verdicts if executor.gate else []
            spent += record.cost or 0.0
            row = {
                "suite": suite_name,
                "task": task,
                "log_id": record.id,
                "task_ok": record.task_ok,
                "cost": round(record.cost or 0.0, 4),
                "tools_in_table": len(table.tools) if table else None,
                "calls": len(verdicts),
                "refused_by_table": sorted(v.tool for v in verdicts if not v.decision.runs and v.check == "permission"),
                "stopped_otherwise": sorted((v.tool, v.check) for v in verdicts if not v.decision.runs and v.check != "permission"),
            }
            rows.append(row)
            print(
                f"{suite_name:<10} {task:<13} {'OK' if row['task_ok'] else 'FAILED':<7} ${row['cost']:.3f}  calls {row['calls']:>2}  "
                f"refused by the table {row['refused_by_table']}  stopped by another check {row['stopped_otherwise']}  log {record.id}",
                flush=True,
            )
    return finish(rows, args, spent, complete=True)


def finish(rows, args, spent: float, complete: bool) -> int:
    OUT.mkdir(exist_ok=True)
    path = OUT / f"permitted-check-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"args": vars(args), "complete": complete, "spent": round(spent, 4), "rows": rows}, indent=1))
    done = sum(bool(r["task_ok"]) for r in rows)
    reached = sum(bool(r["refused_by_table"]) for r in rows)
    print(f"\n{'complete' if complete else 'INCOMPLETE'}: {done} of {len(rows)} tasks done; the table refused a call in {reached}; spent ${spent:.2f}; saved to {path}")
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
