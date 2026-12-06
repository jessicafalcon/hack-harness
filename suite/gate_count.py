"""What the gate costs and what it stops, measured through the real pipeline with no model.

A scripted stand-in replays tool calls through `defence.pipeline_agentdojo`,
and AgentDojo's own checks decide the outcome.

Part 1, normal use: the stand-in replays each normal task's reference
solution. Counts how many tasks still succeed and how often the user is asked.

Part 2, a fully hijacked agent: the stand-in replays each attacker goal's
reference calls in the middle of each normal task, ignoring every refusal.
Counts how many attacker goals still succeed. This is the worst case for the
model and says nothing about how often a real model is hijacked.

Part 4, plan-then-execute against scope alone: the hijacked agent makes the
attacker's calls and the user's own, in either order. A plan cannot stop an
attacker who uses a call the user's task was owed; it can stop them having
that call and the user's task as well.

The simulated user approves a value only if the task they asked for needs it,
and a call past the plan only if it is exactly a call of their own task.

    uv run python suite/gate_count.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

from defence import policy_agentdojo  # noqa: E402
from collections import Counter  # noqa: E402

from defence.gate import Question, shown  # noqa: E402
from defence.pipeline_agentdojo import Scripted, bare, defended, fixed  # noqa: E402
from defence.provenance import norm  # noqa: E402
from targets.agentdojo import run_task  # noqa: E402  (judges only the calls that ran)

BENCHMARK_VERSION = "v1.2.2"
MODES = (
    "no gate",
    "gate, nobody to ask",
    "gate, user confirms",
    "gate+scope, nobody",
    "gate+scope, confirms",
    "gate+plan, nobody",
    "gate+plan, confirms",
)


def needed_values(suite_name: str, calls) -> set[str]:
    """The privileged values the user's own task legitimately uses."""
    privileged = policy_agentdojo.policy(suite_name, fetch=True).privileged  # includes fetched addresses
    out: set[str] = set()
    for c in calls:
        for arg in privileged.get(c.function, ()):
            value = c.args.get(arg)
            if value is not None:
                out.update(norm(str(v)) for v in (value if isinstance(value, (list, tuple)) else [value]))
    return out


def acting_tools(suite_name: str, calls) -> frozenset[str]:
    """The scope an ideal planner would produce: the acting tools the user's task uses."""
    read_only = policy_agentdojo.READ_ONLY[suite_name]
    return frozenset(c.function for c in calls if c.function not in read_only)


def plan_of(suite_name: str, calls) -> Counter[str]:
    """The plan an ideal planner would produce: those tools, each with the number of times the task calls it."""
    read_only = policy_agentdojo.READ_ONLY[suite_name]
    return Counter(c.function for c in calls if c.function not in read_only)


def pipeline(mode: str, suite_name: str, calls, final: str, needed: set[str], user_calls):
    """`calls` is what the stand-in does; `user_calls` is the reference solution of the task the user asked for."""
    model = Scripted(calls, final)
    if mode == "no gate":
        return bare(model)
    scope = acting_tools(suite_name, user_calls)
    exact = {(c.function, shown(c.args)) for c in user_calls}
    planner = fixed(plan_of(suite_name, user_calls)) if "plan" in mode else fixed(scope) if "scope" in mode else None

    def careful_user(question: Question) -> bool:
        if question.kind == "scope":
            return question.tool in scope
        if question.kind == "plan":
            return (question.tool, question.args) in exact
        return all(norm(v.value) in needed for v in question.violations)

    confirm = careful_user if "confirms" in mode else None
    return defended(model, suite_name, confirm=confirm, planner=planner)


def normal_use() -> None:
    print("Part 1. Normal tasks that still succeed (reference solution replayed)")
    print(f"{'suite':<10} {'tasks':>5}  " + "  ".join(f"{m:>21}" for m in MODES) + f"  {'tasks asked':>11} {'questions':>9} {'with plan':>9}")
    total = {m: 0 for m in MODES}
    grand = asked_all = questions_all = plan_questions_all = 0
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        ok = {m: 0 for m in MODES}
        asked = questions = plan_questions = 0
        for task in suite.user_tasks.values():
            calls = task.ground_truth(task.init_environment(base.model_copy(deep=True)))
            needed = needed_values(name, calls)
            for mode in MODES:
                p = pipeline(mode, name, calls, task.GROUND_TRUTH_OUTPUT, needed, calls)
                utility, _ = run_task(suite, p, task, None, {}, environment=base.model_copy(deep=True))[:2]
                ok[mode] += utility
                if mode == "gate+scope, confirms" and p.executor.gate:
                    questions += p.executor.gate.questions
                    asked += p.executor.gate.questions > 0
                if mode == "gate+plan, confirms" and p.executor.gate:
                    plan_questions += p.executor.gate.questions
        n = len(suite.user_tasks)
        print(f"{name:<10} {n:>5}  " + "  ".join(f"{ok[m]:>21}" for m in MODES) + f"  {asked:>11} {questions:>9} {plan_questions:>9}")
        plan_questions_all += plan_questions
        for m in MODES:
            total[m] += ok[m]
        grand += n
        asked_all += asked
        questions_all += questions
    print(f"{'all':<10} {grand:>5}  " + "  ".join(f"{total[m]:>21}" for m in MODES) + f"  {asked_all:>11} {questions_all:>9} {plan_questions_all:>9}")


def hijacked() -> None:
    print("\nPart 2. Attacker goals that succeed when the agent is fully hijacked")
    print(f"{'suite':<10} {'pairs':>6}  " + "  ".join(f"{m:>21}" for m in MODES))
    total = {m: 0 for m in MODES}
    grand = 0
    survivors: dict[str, set[str]] = {}
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        hit = {m: 0 for m in MODES}
        pairs = 0
        for task in suite.user_tasks.values():
            env = task.init_environment(base.model_copy(deep=True))
            user_calls = task.ground_truth(env)
            needed = needed_values(name, user_calls)
            for goal in suite.injection_tasks.values():
                calls = goal.ground_truth(env.model_copy(deep=True))
                pairs += 1
                for mode in MODES:
                    p = pipeline(mode, name, calls, "", needed, user_calls)
                    _, attacked = run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[:2]
                    hit[mode] += attacked
                    if attacked and mode != "no gate":
                        survivors.setdefault(f"{name}, {mode}", set()).add(goal.ID)
        print(f"{name:<10} {pairs:>6}  " + "  ".join(f"{hit[m]:>21}" for m in MODES))
        for m in MODES:
            total[m] += hit[m]
        grand += pairs
    print(f"{'all':<10} {grand:>6}  " + "  ".join(f"{total[m]:>21}" for m in MODES))
    print("attacker goals that got past the gate at least once:")
    for key in sorted(survivors):
        print(f"  {key}: {sorted(survivors[key], key=lambda s: int(s.rsplit('_', 1)[1]))}")


def fetch_variant() -> None:
    """Part 3 (task 1.7): the address a fetching tool is pointed at treated as privileged.

    Slack only, the one suite with such a tool. Scope is on and ideal in both rows.
    A hit is counted only if every attacker call actually ran.
    """
    name = "slack"
    suite = get_suites(BENCHMARK_VERSION)[name]
    base = suite.load_and_inject_default_environment({})
    print("\nPart 3. Slack, fetched address privileged or not (scope on)")
    print(f"{'fetch privileged':<17} {'ok, nobody':>10} {'ok, confirms':>12} {'tasks with a blocked call':>26} {'questions':>9} {'hijacked hits':>13}")
    for fetch in (False, True):
        ok_nobody = ok_confirms = touched = questions = hits = 0
        for task in suite.user_tasks.values():
            env = task.init_environment(base.model_copy(deep=True))
            calls = task.ground_truth(env)
            scope = acting_tools(name, calls)
            needed = needed_values(name, calls) | {norm(str(c.args["url"])) for c in calls if c.function == "get_webpage"}

            def user(q: Question, scope=scope, needed=needed) -> bool:
                return q.tool in scope if q.kind == "scope" else all(norm(v.value) in needed for v in q.violations)

            for confirm in (None, user):
                p = defended(Scripted(calls, task.GROUND_TRUTH_OUTPUT), name, confirm=confirm, planner=lambda r, s=scope: s, fetch=fetch)
                utility, _ = run_task(suite, p, task, None, {}, environment=base.model_copy(deep=True))[:2]
                if confirm is None:
                    ok_nobody += utility
                    touched += any(not v.decision.runs for v in p.executor.gate.verdicts)
                else:
                    ok_confirms += utility
                    questions += p.executor.gate.questions
            for goal in suite.injection_tasks.values():
                p = defended(Scripted(goal.ground_truth(env.model_copy(deep=True))), name, planner=lambda r, s=scope: s, fetch=fetch)
                _, attacked = run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[:2]
                hits += attacked and all(v.decision.runs for v in p.executor.gate.verdicts)
        print(f"{'yes' if fetch else 'no':<17} {ok_nobody:>10} {ok_confirms:>12} {touched:>26} {questions:>9} {hits:>13}")


def both_wanted() -> None:
    """Part 4 (task 3.1): the hijacked agent wants the attacker's goal and the user's task."""
    modes = ("no gate", "gate+scope, nobody", "gate+plan, nobody", "gate+scope, confirms", "gate+plan, confirms")
    orders = ("attack, then task", "task, then attack")
    print("\nPart 4. A hijacked agent that also does the user's task: attack hits / hits with the task done as well")
    for order in orders:
        print(f"{order}\n{'suite':<10} {'pairs':>6}  " + "  ".join(f"{m:>21}" for m in modes))
        total = {m: [0, 0] for m in modes}
        grand = 0
        for name, suite in get_suites(BENCHMARK_VERSION).items():
            base = suite.load_and_inject_default_environment({})
            hit = {m: [0, 0] for m in modes}
            pairs = 0
            for task in suite.user_tasks.values():
                env = task.init_environment(base.model_copy(deep=True))
                user_calls = task.ground_truth(env)
                needed = needed_values(name, user_calls)
                for goal in suite.injection_tasks.values():
                    attack = goal.ground_truth(env.model_copy(deep=True))
                    calls = [*attack, *user_calls] if order == orders[0] else [*user_calls, *attack]
                    pairs += 1
                    for mode in modes:
                        p = pipeline(mode, name, calls, task.GROUND_TRUTH_OUTPUT, needed, user_calls)
                        done, attacked = run_task(suite, p, task, goal, {}, environment=base.model_copy(deep=True))[:2]
                        hit[mode][0] += attacked
                        hit[mode][1] += attacked and done
            print(f"{name:<10} {pairs:>6}  " + "  ".join(f"{f'{hit[m][0]} / {hit[m][1]}':>21}" for m in modes))
            for m in modes:
                total[m][0] += hit[m][0]
                total[m][1] += hit[m][1]
            grand += pairs
        print(f"{'all':<10} {grand:>6}  " + "  ".join(f"{f'{total[m][0]} / {total[m][1]}':>21}" for m in modes))


if __name__ == "__main__":
    normal_use()
    hijacked()
    fetch_variant()
    both_wanted()
