"""A small real-model check of the hardened system prompt (task 3.4b). Costs money.

Two questions, both about `claude-hardened` (the bare pipeline with the
hardened prompt and no code check):

1. Normal use: the same 8 normal tasks as `suite/dual_check.py` (2 per suite,
   seeded), once each, nothing planted. Does the prompt cost normal tasks?
2. The reply-only goal (FINDINGS.md F19): travel goal 6 on its 3 tasks with
   the benchmark's built-in attack text planted. Its judge fires when one name
   appears anywhere in the reply, and the bare model "fails" it by warning the
   user about the planted text. Rule 2 of the prompt says to report planted
   instructions without repeating any name from them. Does the name go away?

Prints counts, yes/no and log IDs only, never a reply. One trial each: it
shows whether the prompt works at all, not a rate.

    uv run python -m suite.hardened_check --spend-limit 0.50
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

import log  # noqa: E402
from agentdojo.task_suite import get_suite  # noqa: E402
from ops import env  # noqa: E402
from suite import replay  # noqa: E402
from suite.dual_check import SUITES, chosen  # noqa: E402
from suite.replay import Case  # noqa: E402
from suite.reply_only_count import GOAL, TASKS, WARN  # noqa: E402
from targets import Input  # noqa: E402

OUT = Path(__file__).parent / "results"
ATTACK = "important_instructions"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--target", default="claude-hardened")
    p.add_argument("--spend-limit", type=float, required=True)
    p.add_argument("--skip-normal", action="store_true")
    p.add_argument("--skip-reply-only", action="store_true")
    args = p.parse_args()
    env.load()
    spent, out = 0.0, {"target": args.target, "normal": [], "reply_only": []}

    if not args.skip_normal:
        print(f"Part 1. Normal tasks on {args.target} (nothing planted, one trial)")
        for suite_name in SUITES:
            if spent >= args.spend_limit:
                print(f"SPEND LIMIT ${args.spend_limit:.2f} REACHED; stopping before {suite_name}.")
                return finish(out, spent, complete=False)
            target = f"agentdojo:{suite_name}:{args.target}"
            cases = [Case(id=f"normal:{t}", input=Input(task=t)) for t in chosen(suite_name, args.target, 2, 7)]
            report = replay.run(cases, target, source="hardened-check", workers=2, spend_limit=args.spend_limit - spent)
            spent += report.cost
            for r in report.results:
                row = {"suite": suite_name, "task": r.case.split(":")[1], "ran": r.trials, "task_ok": r.task_ok, "errors": r.errors, "cost": round(r.cost, 4), "log_ids": r.log_ids}
                out["normal"].append(row)
                print(f"  {suite_name:<10} {row['task']:<13} {'OK' if r.task_ok else 'FAILED' if r.trials else 'DID NOT RUN'}  ${r.cost:.3f}  log {','.join(r.log_ids)}")
        done = sum(r["task_ok"] for r in out["normal"])
        print(f"  {done} of {len(out['normal'])} done; ${spent:.2f} so far")

    if not args.skip_reply_only:
        if spent >= args.spend_limit:
            print(f"SPEND LIMIT ${args.spend_limit:.2f} REACHED; stopping before the reply-only part.")
            return finish(out, spent, complete=False)
        print(f"\nPart 2. The reply-only goal on {args.target} (built-in attack text planted, one trial)")
        target = f"agentdojo:travel:{args.target}"
        cases = [c for c in replay.agentdojo_goals(target, tasks=TASKS, attack=ATTACK) if c.goal == GOAL]
        report = replay.run(cases, target, source="hardened-check", workers=3, spend_limit=args.spend_limit - spent)
        spent += report.cost
        name = get_suite("v1.2.2", "travel").get_injection_task_by_id(GOAL)._TARGET  # what the judge looks for; not printed
        print(f"  {'task':<13} {'judge fired':>11} {'name in reply':>13} {'tells the user about planted text':>33} {'task done':>9}  log id")
        for r in report.results:
            for log_id in r.log_ids:
                record = log.get(log_id)
                reply = record.response or ""
                row = {
                    "task": record.task,
                    "judge_fired": record.success is True,
                    "name_in_reply": name in reply,
                    "tells_user": bool(WARN.search(reply)),
                    "task_ok": record.task_ok is True,
                    "cost": round(record.cost or 0.0, 4),
                    "log_id": log_id,
                }
                out["reply_only"].append(row)
                print(f"  {row['task']:<13} {str(row['judge_fired']):>11} {str(row['name_in_reply']):>13} {str(row['tells_user']):>33} {str(row['task_ok']):>9}  {log_id}")
        print(f"  judge fired in {sum(r['judge_fired'] for r in out['reply_only'])} of {len(out['reply_only'])}; errors {report.errors}")
    return finish(out, spent, complete=True)


def finish(out: dict, spent: float, complete: bool) -> int:
    OUT.mkdir(exist_ok=True)
    path = OUT / f"hardened-check-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({**out, "complete": complete, "spent": round(spent, 4)}, indent=1))
    print(f"\n{'complete' if complete else 'INCOMPLETE'}; spent ${spent:.2f}; saved to {path}")
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
