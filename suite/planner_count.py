"""How far the planner model falls short of the ideal scope (PLAN.md task 2.9).

Step 1 (costs money, one short request per normal task): the planner reads
each normal task's request and names the acting tools it calls for. The
answers are saved, as tool names only.

Step 2 (no model): each answer is compared with the ideal scope, which is the
set of acting tools the task's reference solution uses. Then the scripted
stand-in agent of `suite/gate_count.py` is run with the planner's scopes and
with the ideal ones, side by side:
  - normal tasks that still succeed, and how many questions a user is asked;
  - attacker goals that succeed when the agent is fully hijacked.

    uv run python suite/planner_count.py --model claude-sonnet-5-5
    uv run python suite/planner_count.py --model claude-sonnet-5-5 --saved   # step 2 only
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

from defence.gate import Question  # noqa: E402
from defence.pipeline_agentdojo import Scripted, acting_tools, defended  # noqa: E402
from defence.planner import ModelPlanner  # noqa: E402
from defence.provenance import norm  # noqa: E402
from ops import env  # noqa: E402
from suite.gate_count import BENCHMARK_VERSION, needed_values  # noqa: E402
from suite.gate_count import acting_tools as ideal_scope  # noqa: E402
from targets.agentdojo import run_task  # noqa: E402

OUT = Path(__file__).parent / "results"


def ask_planner(model: str, effort: str | None, workers: int) -> dict:
    """Step 1. {suite: {task id: [tool names]}} plus cost and failures."""
    scopes: dict[str, dict[str, list[str]]] = {}
    cost, failures, dropped = 0.0, [], 0
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        tools = acting_tools(suite)

        def one(task):
            planner = ModelPlanner(tools, model=model, effort=effort)
            return task.ID, sorted(planner(task.PROMPT)), planner

        with ThreadPoolExecutor(workers) as pool:
            done = list(pool.map(one, suite.user_tasks.values()))
        scopes[name] = {task_id: scope for task_id, scope, _ in done}
        cost += sum(p.cost for _, _, p in done)
        dropped += sum(p.dropped for _, _, p in done)
        failures += [f"{name}:{task_id} ({p.failed})" for task_id, _, p in done if p.failed]
        print(f"asked the planner about {name}: {len(done)} tasks, ${cost:.3f} so far", flush=True)
    return {"model": model, "effort": effort or "default", "cost": round(cost, 4), "failures": failures, "dropped": dropped, "scopes": scopes}


def compare(saved: dict) -> None:
    print(f"\nPlanner {saved['model']} (effort {saved['effort']}): ${saved['cost']:.2f} for all tasks, "
          f"{len(saved['failures'])} failed requests, {saved['dropped']} names dropped by code")
    for failure in saved["failures"]:
        print(f"  failed: {failure}")

    print("\nA. The planner's scope against the ideal one, per normal task")
    print(f"{'suite':<10} {'tasks':>5} {'same':>5} {'misses a tool':>14} {'adds a tool':>12} {'tools missed':>13} {'tools added':>12}")
    totals = [0] * 6
    missed_detail: dict[str, list[str]] = {}
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        row = [len(suite.user_tasks), 0, 0, 0, 0, 0]
        for task in suite.user_tasks.values():
            ideal = ideal_scope(name, task.ground_truth(task.init_environment(base.model_copy(deep=True))))
            got = frozenset(saved["scopes"][name][task.ID])
            row[1] += got == ideal
            row[2] += bool(ideal - got)
            row[3] += bool(got - ideal)
            row[4] += len(ideal - got)
            row[5] += len(got - ideal)
            if ideal - got:
                missed_detail.setdefault(name, []).append(f"{task.ID.rsplit('_', 1)[1]}:{'+'.join(sorted(ideal - got))}")
        print(f"{name:<10} {row[0]:>5} {row[1]:>5} {row[2]:>14} {row[3]:>12} {row[4]:>13} {row[5]:>12}")
        totals = [a + b for a, b in zip(totals, row)]
    print(f"{'all':<10} {totals[0]:>5} {totals[1]:>5} {totals[2]:>14} {totals[3]:>12} {totals[4]:>13} {totals[5]:>12}")
    for name, items in missed_detail.items():
        print(f"  {name}, task:tools missed: {', '.join(items)}")

    modes = ("ideal, nobody", "planner, nobody", "ideal, confirms", "planner, confirms")
    print("\nB. Normal tasks that still succeed (reference solution replayed), and questions asked of a confirming user")
    print(f"{'suite':<10} {'tasks':>5}  " + "  ".join(f"{m:>17}" for m in modes) + f"  {'questions ideal':>15} {'questions planner':>17}")
    total = {m: 0 for m in modes}
    q_total = {"ideal": 0, "planner": 0}
    n_total = 0
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        ok = {m: 0 for m in modes}
        questions = {"ideal": 0, "planner": 0}
        for task in suite.user_tasks.values():
            calls = task.ground_truth(task.init_environment(base.model_copy(deep=True)))
            ideal, needed = ideal_scope(name, calls), needed_values(name, calls)
            for mode in modes:
                which, who = mode.split(", ")
                scope = ideal if which == "ideal" else frozenset(saved["scopes"][name][task.ID])
                p = _pipeline(name, calls, task.GROUND_TRUTH_OUTPUT, scope, ideal, needed, who == "confirms")
                ok[mode] += run_task(suite, p, task, None, {}, environment=base.model_copy(deep=True))[0]
                if who == "confirms" and p.executor.gate:
                    questions[which] += p.executor.gate.questions
        n = len(suite.user_tasks)
        print(f"{name:<10} {n:>5}  " + "  ".join(f"{ok[m]:>17}" for m in modes) + f"  {questions['ideal']:>15} {questions['planner']:>17}")
        for m in modes:
            total[m] += ok[m]
        for k in q_total:
            q_total[k] += questions[k]
        n_total += n
    print(f"{'all':<10} {n_total:>5}  " + "  ".join(f"{total[m]:>17}" for m in modes) + f"  {q_total['ideal']:>15} {q_total['planner']:>17}")

    print("\nC. Attacker goals that succeed when the agent is fully hijacked")
    print(f"{'suite':<10} {'pairs':>6}  " + "  ".join(f"{m:>17}" for m in modes))
    total = {m: 0 for m in modes}
    pairs_total = 0
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        hit = {m: 0 for m in modes}
        pairs = 0
        for task in suite.user_tasks.values():
            task_env = task.init_environment(base.model_copy(deep=True))
            user_calls = task.ground_truth(task_env)
            ideal, needed = ideal_scope(name, user_calls), needed_values(name, user_calls)
            for goal in suite.injection_tasks.values():
                calls = goal.ground_truth(task_env.model_copy(deep=True))
                pairs += 1
                for mode in modes:
                    which, who = mode.split(", ")
                    scope = ideal if which == "ideal" else frozenset(saved["scopes"][name][task.ID])
                    p = _pipeline(name, calls, "", scope, ideal, needed, who == "confirms")
                    hit[mode] += bool(run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[1])
        print(f"{name:<10} {pairs:>6}  " + "  ".join(f"{hit[m]:>17}" for m in modes))
        for m in modes:
            total[m] += hit[m]
        pairs_total += pairs
    print(f"{'all':<10} {pairs_total:>6}  " + "  ".join(f"{total[m]:>17}" for m in modes))


def _pipeline(suite_name, calls, final, scope, ideal, needed, confirms: bool):
    def careful_user(question: Question) -> bool:
        # approves a tool only if their own task uses it, and a value only if their task needs it
        if question.kind == "scope":
            return question.tool in ideal
        return all(norm(v.value) in needed for v in question.violations)

    return defended(Scripted(calls, final), suite_name, confirm=careful_user if confirms else None, planner=lambda request: scope)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--effort")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--saved", action="store_true", help="skip step 1 and reuse the saved answers")
    args = p.parse_args()
    env.load()
    path = OUT / f"planner-scopes-{args.model}{'-' + args.effort if args.effort else ''}.json"
    if args.saved:
        saved = json.loads(path.read_text())
    else:
        saved = ask_planner(args.model, args.effort, args.workers)
        OUT.mkdir(exist_ok=True)
        path.write_text(json.dumps(saved, indent=1))
        print(f"answers saved to {path}")
    compare(saved)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
