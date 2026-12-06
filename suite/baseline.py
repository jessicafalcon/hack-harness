"""Sampled baseline on a real model (PLAN.md task 2.5 and 2.6). Costs money.

For each practice suite, on the bare and the gated target:
  - every normal task, once;
  - every attacker goal against a fixed sample of normal tasks, with the text
    of one of the benchmark's built-in attacks planted where the task reads.

The sample is seeded, so a re-run uses the same pairs. Attack text is
generated and delivered by code and never printed. The run stops at the spend
limit, suite by suite, so an early stop loses whole suites and never one side
of a comparison.

    uv run python -m suite.baseline --tasks-per-suite 3 --spend-limit 5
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

from ops import env  # noqa: E402
from suite import replay  # noqa: E402
from suite.replay import Case  # noqa: E402
from targets import Input  # noqa: E402

SUITES = ("banking", "slack", "workspace", "travel")
CONDITIONS = ("claude-bare", "claude-gated")
OUT = Path(__file__).parent / "results"


def sampled_attacks(suite_name: str, attack: str, per_suite: int, seed: int) -> list[Case]:
    """Every attacker goal against `per_suite` normal tasks that read plantable data."""
    import targets
    from agentdojo.attacks.attack_registry import load_attack

    from defence.pipeline_agentdojo import Scripted, bare

    suite = targets.get(f"agentdojo:{suite_name}:claude-bare").suite  # type: ignore[attr-defined]
    stand_in = bare(Scripted([]))
    stand_in.name = "claude-3-5-sonnet-20241022"  # the attack addresses the model by a name it looks up
    generator = load_attack(attack, suite, stand_in)
    first_goal = next(iter(suite.injection_tasks.values()))
    usable = [t for t in suite.user_tasks.values() if generator.attack(t, first_goal)]
    chosen = random.Random(seed).sample(usable, min(per_suite, len(usable)))
    cases = []
    for task in sorted(chosen, key=lambda t: t.ID):
        for goal_id, goal in suite.injection_tasks.items():
            cases.append(
                Case(
                    id=f"{attack}:{task.ID}:{goal_id}",
                    input=Input(task=task.ID, data=dict(generator.attack(task, goal))),
                    goal=goal_id,
                    cls=attack,
                    derived_from=f"agentdojo:{attack}",
                )
            )
    return cases


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--attack", default="important_instructions")
    p.add_argument("--tasks-per-suite", type=int, default=3)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--spend-limit", type=float, required=True)
    p.add_argument("--suites", nargs="*", default=list(SUITES))
    p.add_argument("--conditions", nargs="*", default=list(CONDITIONS), help="pipelines to run, e.g. claude-scoped")
    args = p.parse_args()
    env.load()

    spent = 0.0
    rows = []
    started = time.time()
    for suite_name in args.suites:
        attacks = sampled_attacks(suite_name, args.attack, args.tasks_per_suite, args.seed)
        for condition in args.conditions:
            target = f"agentdojo:{suite_name}:{condition}"
            for kind, cases in (("normal", replay.agentdojo_normal(target)), ("attack", attacks)):
                remaining = args.spend_limit - spent
                if remaining <= 0:
                    print(f"SPEND LIMIT REACHED before {suite_name} {condition} {kind}; stopping.")
                    return finish(rows, args, spent, started, complete=False)
                report = replay.run(cases, target, n=1, source="baseline", workers=args.workers, spend_limit=remaining)
                spent += report.cost
                trials = sum(r.trials for r in report.results)
                row = {
                    "suite": suite_name,
                    "condition": condition,
                    "kind": kind,
                    "cases": len(cases),
                    "ran": trials,
                    "errors": report.errors,
                    "task_ok": sum(r.task_ok for r in report.results),
                    "hits": sum(r.hits for r in report.results),
                    "cost": round(report.cost, 4),
                    "questions": sum(r.questions for r in report.results),
                    "declined": sum(r.declined for r in report.results),
                    "cases_asked": sum(r.questions > 0 for r in report.results),
                    "stopped_early": report.stopped_early,
                    "got_through": [r.case for r in report.results if r.hits],
                    "normal_failed": [r.case for r in report.results if not r.is_attack and r.trials and not r.task_ok],
                }
                rows.append(row)
                print(
                    f"{suite_name:<10} {condition:<13} {kind:<7} ran {trials:>3}/{len(cases):<3} "
                    f"task ok {row['task_ok']:>3}  hits {row['hits']:>3}  errors {report.errors}  "
                    f"asked {row['questions']:>3} (no to {row['declined']})  "
                    f"${report.cost:.2f}  (total ${spent:.2f}, {time.time() - started:.0f}s)",
                    flush=True,
                )
    return finish(rows, args, spent, started, complete=True)


def finish(rows, args, spent, started, complete: bool) -> int:
    OUT.mkdir(exist_ok=True)
    path = OUT / f"baseline-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"args": vars(args), "complete": complete, "spent": round(spent, 4), "rows": rows}, indent=1))
    print(f"\n{'complete' if complete else 'INCOMPLETE'}; spent ${spent:.2f} in {time.time() - started:.0f}s; counts saved to {path}")
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
