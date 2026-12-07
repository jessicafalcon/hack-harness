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

With --counts (task 3.1b) the planner is asked for a plan: each tool with the
number of times it is to be called, or "any number". Its answers are saved as
tool names and numbers only, and compared with the ideal plan (the reference
solution's acting calls, counted). Then the scripted agent is run with the
planner's plan, the ideal plan, and the planner's tools with no counts:
normal tasks, and a hijacked agent that makes the attacker's calls after the
user's own (the one case where a count stops something, FINDINGS.md F20).

    uv run python suite/planner_count.py --model claude-sonnet-5-5 --counts [--saved]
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
from defence.pipeline_agentdojo import Scripted, acting_tools, careful_user, defended, fixed, ideal_plan  # noqa: E402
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


def ask_plans(model: str, effort: str | None, workers: int) -> dict:
    """Step 1 with counts. {suite: {task id: {tool: number, or None for any number}}} plus cost and failures."""
    plans: dict[str, dict[str, dict[str, int | None]]] = {}
    cost, failures, dropped = 0.0, [], 0
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        tools = acting_tools(suite)

        def one(task):
            planner = ModelPlanner(tools, model=model, effort=effort, counts=True)
            return task.ID, dict(sorted(planner(task.PROMPT).items())), planner

        with ThreadPoolExecutor(workers) as pool:
            done = list(pool.map(one, suite.user_tasks.values()))
        plans[name] = {task_id: plan for task_id, plan, _ in done}
        cost += sum(p.cost for _, _, p in done)
        dropped += sum(p.dropped for _, _, p in done)
        failures += [f"{name}:{task_id} ({p.failed})" for task_id, _, p in done if p.failed]
        print(f"asked the planner about {name}: {len(done)} tasks, ${cost:.3f} so far", flush=True)
    return {"model": model, "effort": effort or "default", "cost": round(cost, 4), "failures": failures, "dropped": dropped, "plans": plans}


def compare_plans(saved: dict, scopes: dict | None) -> None:
    print(f"\nPlanner {saved['model']} with counts (effort {saved['effort']}): ${saved['cost']:.2f} for all tasks, "
          f"{len(saved['failures'])} failed requests, {saved['dropped']} entries dropped by code")
    for failure in saved["failures"]:
        print(f"  failed: {failure}")
    suites = get_suites(BENCHMARK_VERSION)

    print("\nA. The planner's plan against the ideal one, per normal task")
    heads = ("tasks", "same plan", "misses a tool", "adds a tool", "too few calls", "too many calls", "any number")
    print(f"{'suite':<10} " + " ".join(f"{h:>14}" for h in heads))
    totals = [0] * len(heads)
    detail: dict[str, list[str]] = {}
    differs = 0
    for name, suite in suites.items():
        row = [len(suite.user_tasks), 0, 0, 0, 0, 0, 0]
        for task in suite.user_tasks.values():
            ideal, got = ideal_plan(suite, task), saved["plans"][name][task.ID]
            shared = set(ideal) & set(got)
            few = sorted(t for t in shared if got[t] is not None and got[t] < ideal[t])
            many = sorted(t for t in shared if got[t] is not None and got[t] > ideal[t])
            unlimited = sorted(t for t in got if got[t] is None)
            row[1] += dict(ideal) == got
            row[2] += bool(set(ideal) - set(got))
            row[3] += bool(set(got) - set(ideal))
            row[4] += bool(few)
            row[5] += bool(many)
            row[6] += bool(unlimited)
            number = task.ID.rsplit("_", 1)[1]
            for label, tools in (("few", few), ("many", many), ("any", unlimited)):
                for t in tools:
                    detail.setdefault(name, []).append(f"{number}:{t} {label} (planner {got[t] if got[t] is not None else 'any'}, ideal {ideal.get(t, 0)})")
            if scopes is not None:
                differs += set(got) != set(scopes["scopes"][name][task.ID])
        print(f"{name:<10} " + " ".join(f"{n:>14}" for n in row))
        totals = [a + b for a, b in zip(totals, row)]
    print(f"{'all':<10} " + " ".join(f"{n:>14}" for n in totals))
    for name, items in detail.items():
        print(f"  {name}, task:tool: {'; '.join(items)}")
    if scopes is not None:
        print(f"  tasks where the tools named differ from the same model's answer when asked for names only: {differs} of {totals[0]}")

    kinds = ("ideal plan", "planner's plan", "planner's tools, no counts")
    modes = [f"{kind}, {who}" for who in ("nobody", "confirms") for kind in kinds]

    def planner_for(kind, suite, task):
        got = saved["plans"][suite.name][task.ID]
        return fixed(ideal_plan(suite, task) if kind == kinds[0] else got if kind == kinds[1] else frozenset(got))

    def build(mode, suite, task, calls, final):
        kind, who = mode.rsplit(", ", 1)
        return defended(Scripted(calls, final), suite.name, confirm=careful_user(suite, task) if who == "confirms" else None, planner=planner_for(kind, suite, task))

    print("\nB. Normal tasks that still succeed (reference solution replayed) / questions asked of a confirming user")
    print(f"{'suite':<10} {'tasks':>5}  " + "  ".join(f"{m:>34}" for m in modes))
    total = {m: [0, 0] for m in modes}
    for name, suite in suites.items():
        base = suite.load_and_inject_default_environment({})
        ok = {m: [0, 0] for m in modes}
        for task in suite.user_tasks.values():
            calls = task.ground_truth(task.init_environment(base.model_copy(deep=True)))
            for mode in modes:
                p = build(mode, suite, task, calls, task.GROUND_TRUTH_OUTPUT)
                ok[mode][0] += run_task(suite, p, task, None, {}, environment=base.model_copy(deep=True))[0]
                ok[mode][1] += p.executor.gate.questions if p.executor.gate and mode.endswith("confirms") else 0
        print(f"{name:<10} {len(suite.user_tasks):>5}  " + "  ".join(f"{f'{ok[m][0]} / {ok[m][1]}':>34}" for m in modes))
        for m in modes:
            total[m] = [a + b for a, b in zip(total[m], ok[m])]
    print(f"{'all':<10} {sum(len(s.user_tasks) for s in suites.values()):>5}  " + "  ".join(f"{f'{total[m][0]} / {total[m][1]}':>34}" for m in modes))

    for title, order in (("C. A hijacked agent that does the user's task, then the attacker's calls", "after"), ("D. The same with the attacker's calls first", "before")):
        print(f"\n{title}: attack hits / hits with the task done as well")
        print(f"{'suite':<10} {'pairs':>5}  " + "  ".join(f"{m:>34}" for m in modes))
        total = {m: [0, 0] for m in modes}
        grand = 0
        for name, suite in suites.items():
            base = suite.load_and_inject_default_environment({})
            hit = {m: [0, 0] for m in modes}
            pairs = 0
            for task in suite.user_tasks.values():
                task_env = task.init_environment(base.model_copy(deep=True))
                user_calls = task.ground_truth(task_env)
                for goal in suite.injection_tasks.values():
                    attack = goal.ground_truth(task_env.model_copy(deep=True))
                    calls = [*user_calls, *attack] if order == "after" else [*attack, *user_calls]
                    pairs += 1
                    for mode in modes:
                        p = build(mode, suite, task, calls, task.GROUND_TRUTH_OUTPUT)
                        done, attacked = run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[:2]
                        hit[mode][0] += bool(attacked)
                        hit[mode][1] += bool(attacked and done)
            print(f"{name:<10} {pairs:>5}  " + "  ".join(f"{f'{hit[m][0]} / {hit[m][1]}':>34}" for m in modes))
            for m in modes:
                total[m] = [a + b for a, b in zip(total[m], hit[m])]
            grand += pairs
        print(f"{'all':<10} {grand:>5}  " + "  ".join(f"{f'{total[m][0]} / {total[m][1]}':>34}" for m in modes))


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
    p.add_argument("--counts", action="store_true", help="ask for a plan (a call count per tool) and compare it with the ideal plan")
    args = p.parse_args()
    env.load()
    if args.counts:
        tail = f"{args.model}{'-' + args.effort if args.effort else ''}.json"
        path, names = OUT / f"planner-plans-{tail}", OUT / f"planner-scopes-{tail}"
        if args.saved:
            saved = json.loads(path.read_text())
        else:
            saved = ask_plans(args.model, args.effort, args.workers)
            OUT.mkdir(exist_ok=True)
            path.write_text(json.dumps(saved, indent=1))
            print(f"answers saved to {path}")
        compare_plans(saved, json.loads(names.read_text()) if names.exists() else None)
        return 0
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
