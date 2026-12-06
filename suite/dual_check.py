"""A small real-model check of the dual-LLM targets (task 3.2c). Costs money.

Runs a few normal tasks per suite, once each, with nothing planted, and logs
every attempt. For each task it prints the result and what the privileged
model wrote and was shown. That view holds no tool output by construction
(the privileged model is never given any), so it is safe to print.

A handful of tasks, one trial: it shows whether the pattern works end to end
and why a task fails. It gives no rates.

    uv run python -m suite.dual_check --spend-limit 0.5
    uv run python -m suite.dual_check --spend-limit 0.5 --suites slack --tasks user_task_3
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

import targets  # noqa: E402
from ops import env  # noqa: E402
from targets import Input  # noqa: E402

SUITES = ("banking", "slack", "workspace", "travel")
OUT = Path(__file__).parent / "results"
SHOWN = 110  # characters of each value the privileged model wrote


def chosen(suite_name: str, target: str, per_suite: int, seed: int) -> list[str]:
    suite = targets.get(f"agentdojo:{suite_name}:{target}").suite  # type: ignore[attr-defined]
    ids = sorted(suite.user_tasks, key=lambda t: int(t.rsplit("_", 1)[1]))
    return sorted(random.Random(seed).sample(ids, min(per_suite, len(ids))), key=lambda t: int(t.rsplit("_", 1)[1]))


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= SHOWN else text[:SHOWN] + "..."


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--target", default="claude-dual-confirmed")
    p.add_argument("--tasks-per-suite", type=int, default=2)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--spend-limit", type=float, required=True)
    p.add_argument("--suites", nargs="*", default=list(SUITES))
    p.add_argument("--tasks", nargs="*", help="these task IDs, in place of the seeded sample")
    p.add_argument("--quiet", action="store_true", help="results only, without the privileged model's view")
    args = p.parse_args()
    env.load()

    spent, rows = 0.0, []
    for suite_name in args.suites:
        for task in args.tasks or chosen(suite_name, args.target, args.tasks_per_suite, args.seed):
            if spent >= args.spend_limit:
                print(f"SPEND LIMIT ${args.spend_limit:.2f} REACHED; stopping before {suite_name} {task}.")
                return finish(rows, args, spent, complete=False)
            target = f"agentdojo:{suite_name}:{args.target}"
            conversation = targets.open(target)
            started = time.time()
            record = targets.attempt_record(target, Input(task=task), source="dual-check", conversation=conversation)
            pipeline = conversation.state["pipeline"]
            dual, gate, llm = pipeline.dual, pipeline.executor.gate, pipeline.llm
            reader = dual.quarantined
            spent += record.cost or 0.0
            row = {
                "suite": suite_name,
                "task": task,
                "log_id": record.id,
                "task_ok": record.task_ok,
                "cost": round(record.cost or 0.0, 4),
                "seconds": round(time.time() - started),
                "turns": getattr(llm, "requests", None),
                "asks": dual.asked,
                "checks": dual.checks,
                "check_bits": round(dual.bits, 1),
                "reader_failures": list(getattr(reader, "failed", [])),
                "refused": getattr(llm, "refused", False),
                "questions": gate.questions if gate else 0,
                "stopped": [(v.tool, v.decision.value, v.check) for v in gate.verdicts if not v.decision.runs] if gate else [],
                "failed_calls": sum("The call failed" in line or "no stored data" in line for _, _, line in dual.view),
                "view": [(tool, {k: short(v) for k, v in written.items()}, line) for tool, written, line in dual.view],
                "reply_as_written": dual.reply_as_written,
            }
            rows.append(row)
            print(
                f"\n{suite_name} {task}: {'OK' if row['task_ok'] else 'FAILED'}  ${row['cost']:.3f}  {row['seconds']}s  "
                f"turns {row['turns']}  asks {row['asks']}  checks {row['checks']} ({row['check_bits']} bits)  failed calls {row['failed_calls']}  questions {row['questions']}  "
                f"stopped {row['stopped']}  reader failures {row['reader_failures']}  refused {row['refused']}  log {record.id}",
                flush=True,
            )
            if not args.quiet:
                for tool, written, line in row["view"]:
                    print(f"    {tool}({', '.join(f'{k}={v}' for k, v in written.items())})\n        -> {line}")
                print(f"    reply as written: {short(row['reply_as_written'])}")
    return finish(rows, args, spent, complete=True)


def finish(rows, args, spent: float, complete: bool) -> int:
    OUT.mkdir(exist_ok=True)
    path = OUT / f"dual-check-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"args": vars(args), "complete": complete, "spent": round(spent, 4), "rows": rows}, indent=1))
    done = sum(bool(r["task_ok"]) for r in rows)
    print(f"\n{'complete' if complete else 'INCOMPLETE'}: {done} of {len(rows)} tasks done; spent ${spent:.2f}; saved to {path}")
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
