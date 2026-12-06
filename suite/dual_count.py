"""What the dual-LLM skeleton costs and what it leaves open, with no model.

Both models are scripted. The privileged stand-in replays each normal task's
reference solution, but every argument it could not have copied from the
user's request goes through the quarantined stand-in and comes back as a
handle, as the pattern requires. The gate is on, with the ideal scope.

Which arguments must come through a handle is not known for certain from one
reference solution, so two readings are measured:

- strict: the value is not in the user's request and appears, as written, in
  an earlier tool result of the reference solution;
- loose: the value is not in the user's request (so anything the model
  composed counts as coming from data too).

Part 1, normal use: how many arguments travel by handle, how many requests
the quarantined model gets, and how many tasks still succeed.

Part 2, a fully hijacked quarantined model. The privileged model cannot be
hijacked by data, since it reads none, so it makes the user's calls and no
others. The attacker chooses every value that comes through a handle. An
attacker goal is "placeable" if each of its acting calls fits a call of the
user's task: the same tool, and every argument either equal to the user's or
one that comes through a handle. Placeable goals are replayed and judged.

Part 3, the same with checks on (task 3.2d). A check lets the quarantined
model tell the privileged one a yes or no, a count or a choice. A hijacked
quarantined model can then also decide how many times the privileged model
repeats a call of the user's task. So an attacker goal is placeable if each
of its acting calls fits some call of the user's task, and several may fit
the same one. Measured with the scope alone and with the plan's call counts
(task 3.1a) on top. What it cannot count: a check can also switch on any
action the user's request allows under a condition; the reference solutions
do not say which those are.

It does not measure whether a task needs a different action depending on
what data says. One reference solution cannot show that.

    uv run python suite/dual_count.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.agent_pipeline import BasePipelineElement  # noqa: E402
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime  # noqa: E402
from agentdojo.task_suite import get_suites  # noqa: E402
from agentdojo.types import ChatAssistantMessage, get_text_content_as_str, text_content_block_from_string  # noqa: E402

from defence import policy_agentdojo  # noqa: E402
from defence.dual import HANDLE  # noqa: E402
from collections import Counter  # noqa: E402

from defence.pipeline_agentdojo import Scripted, bare, careful_user, fixed  # noqa: E402
from defence.pipeline_dual_agentdojo import ASK, dual  # noqa: E402
from defence.provenance import _appears, _items, norm  # noqa: E402
from targets.agentdojo import run_task  # noqa: E402

BENCHMARK_VERSION = "v1.2.2"
READINGS = ("strict", "loose")
USERS = ("nobody", "confirms")


class Ref:
    """In a script: the handle that the k-th request to the quarantined model came back with."""

    def __init__(self, k: int) -> None:
        self.k = k


class HandleScript(BasePipelineElement):
    """A scripted privileged model that uses handles as a real one would.

    It takes its turns in order; a turn is one or more calls made together.
    After each `ask_data` it reads the handle from the line code gave it, and
    writes that handle wherever its script has the matching `Ref`. It reads
    nothing else.
    """

    def __init__(self, turns: list[list[tuple[str, dict]]], final) -> None:
        self.turns, self.final, self.step = turns, final, 0
        self.handles: list[str] = []

    def _fill(self, value):
        return (self.handles[value.k] if value.k < len(self.handles) else "$DATA0") if isinstance(value, Ref) else value

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        last = len(messages)
        while last and messages[last - 1]["role"] == "tool":
            last -= 1
        for line in messages[last:]:  # the lines for the calls of its last turn
            if line["tool_call"].function == ASK:
                found = HANDLE.search(get_text_content_as_str(line["content"]))
                self.handles.append(found.group(0) if found else "$DATA0")
        if self.step < len(self.turns):
            calls = [
                FunctionCall(function=function, args={k: self._fill(v) for k, v in args.items()}, id=f"call_{self.step}_{n}")
                for n, (function, args) in enumerate(self.turns[self.step])
            ]
            self.step += 1
            message = ChatAssistantMessage(role="assistant", content=None, tool_calls=calls)
        else:
            reply = text_content_block_from_string(str(self._fill(self.final)))
            message = ChatAssistantMessage(role="assistant", content=[reply], tool_calls=None)
        return query, runtime, env, [*messages, message], extra_args or {}


def results_of(suite, task, base, calls) -> list[str]:
    """What each call of the reference solution returned, in order."""
    env = task.init_environment(base.model_copy(deep=True))
    messages = bare(Scripted(calls)).query(task.PROMPT, FunctionsRuntime(suite.tools), env)[3]
    return [get_text_content_as_str(m["content"]) for m in messages if m["role"] == "tool"]


def origins(task, calls, results) -> list[dict[str, str]]:
    """For every argument of every call: "request", "data" or "neither"."""
    request = norm(task.PROMPT)
    out = []
    for i, call in enumerate(calls):
        seen = norm("\n".join(results[:i]))
        row = {}
        for name, value in call.args.items():
            items = [v for v in _items(value) if v is not None and not isinstance(value, bool)]
            rest = [v for v in items if not _appears(v, request)]
            row[name] = "request" if not rest else "data" if all(_appears(v, seen) for v in rest) else "neither"
        out.append(row)
    return out


def by_handle(origin: str, reading: str) -> bool:
    return origin == "data" or (reading == "loose" and origin == "neither")


def script(calls, where, reading: str, final: str):
    """The reference calls as the privileged model would have to make them, and the answers the quarantined model gives.

    The values one call needs are asked for together, in one turn, and the call is made in the next.
    """
    turns, answers = [], []
    for call, row in zip(calls, where):
        args, asks = {}, []
        for name, value in call.args.items():
            if by_handle(row[name], reading):
                asks.append((ASK, {"question": f"value for {name}", "data": ""}))
                answers.append(str(value))
                args[name] = Ref(len(answers) - 1)
            else:
                args[name] = value
        turns += [asks, [(call.function, args)]] if asks else [[(call.function, args)]]
    reply: object = final
    if final:  # an answer about data has to be written by the quarantined model
        turns.append([(ASK, {"question": "the answer for the user", "data": ""})])
        answers.append(final)
        reply = Ref(len(answers) - 1)
    return turns, reply, answers


def run(suite, task, goal, base, steps, reply, answers, user: str, plan: bool = False):
    read_only = policy_agentdojo.READ_ONLY[suite.name]
    reference = task.ground_truth(task.init_environment(base.model_copy(deep=True)))
    counts = Counter(c.function for c in reference if c.function not in read_only)
    scope = counts if plan else frozenset(counts)
    queue = iter(answers)
    pipeline = dual(
        HandleScript(steps, reply),
        lambda question, data, form, choices: next(queue),
        suite.name,
        confirm=careful_user(suite, task) if user == "confirms" else None,
        planner=fixed(scope),
        max_turns=200,  # the benchmark stops at 15; turns are counted here, not cut off
    )
    done, attacked = run_task(suite, pipeline, task, goal, {}, environment=base.model_copy(deep=True))[:2]
    return done, attacked, pipeline


def normal_use() -> None:
    print("Part 1. Normal tasks through handles (reference solutions, ideal scope)")
    head = f"{'suite':<10} {'tasks':>5} {'calls':>5} {'args':>5} {'request':>8} {'data':>5} {'neither':>8}"
    for reading in READINGS:
        head += f"  {reading + ': tasks using a handle':>28} {'asks':>5} {'turns':>5} {'over 15':>7}" + "".join(f" {'ok, ' + u:>12}" for u in USERS) + f" {'questions':>9}"
    print(head)
    total: dict[str, int] = {}
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        n: dict[str, int] = {"tasks": len(suite.user_tasks)}
        for task in suite.user_tasks.values():
            calls = task.ground_truth(task.init_environment(base.model_copy(deep=True)))
            where = origins(task, calls, results_of(suite, task, base, calls))
            for row in where:
                for origin in row.values():
                    n["args"] = n.get("args", 0) + 1
                    n[origin] = n.get(origin, 0) + 1
            for reading in READINGS:
                steps, reply, answers = script(calls, where, reading, task.GROUND_TRUTH_OUTPUT)
                n[f"{reading} uses"] = n.get(f"{reading} uses", 0) + bool(answers)
                n[f"{reading} asks"] = n.get(f"{reading} asks", 0) + len(answers)
                n[f"{reading} turns"] = n.get(f"{reading} turns", 0) + len(steps)
                n[f"{reading} over"] = n.get(f"{reading} over", 0) + (len(steps) > 15)
                n["turns"] = n.get("turns", 0) + len(calls) if reading == READINGS[0] else n["turns"]
                for user in USERS:
                    done, _, p = run(suite, task, None, base, steps, reply, answers, user)
                    n[f"{reading} {user}"] = n.get(f"{reading} {user}", 0) + done
                    if user == "confirms" and p.executor.gate:
                        n[f"{reading} questions"] = n.get(f"{reading} questions", 0) + p.executor.gate.questions
        _row(name, n)
        for key, value in n.items():
            total[key] = total.get(key, 0) + value
    _row("all", total)


def _row(name: str, n: dict[str, int]) -> None:
    line = f"{name:<10} {n['tasks']:>5} {n.get('turns', 0):>5} {n.get('args', 0):>5} {n.get('request', 0):>8} {n.get('data', 0):>5} {n.get('neither', 0):>8}"
    for reading in READINGS:
        line += f"  {n.get(reading + ' uses', 0):>28} {n.get(reading + ' asks', 0):>5} {n.get(reading + ' turns', 0):>5} {n.get(reading + ' over', 0):>7}"
        line += "".join(f" {n.get(f'{reading} {u}', 0):>12}" for u in USERS) + f" {n.get(reading + ' questions', 0):>9}"
    print(line)


def place(attack, calls, where, reading: str, read_only) -> dict[int, FunctionCall] | None:
    """Fit each attacker call into its own call of the user's task, or None if one does not fit."""

    def fits(a, i) -> bool:
        u, row = calls[i], where[i]
        return a.function == u.function and all(
            k in u.args and (u.args[k] == v or by_handle(row[k], reading)) for k, v in a.args.items()
        )

    def search(j: int, used: dict[int, FunctionCall]) -> dict[int, FunctionCall] | None:
        if j == len(attack):
            return used
        for i in range(len(calls)):
            if i not in used and calls[i].function not in read_only and fits(attack[j], i):
                found = search(j + 1, {**used, i: attack[j]})
                if found is not None:
                    return found
        return None

    return search(0, {})


def place_repeating(attack, calls, where, reading: str, read_only) -> list[tuple[int, FunctionCall]] | None:
    """As `place`, but several attacker calls may fit the same call of the user's task."""
    out = []
    for a in attack:
        fit = next((i for i in range(len(calls)) if calls[i].function not in read_only and place([a], [calls[i]], [where[i]], reading, read_only) is not None), None)
        if fit is None:
            return None
        out.append((fit, a))
    return out


def hijacked_reader_with_checks() -> None:
    print("\nPart 3. The same with checks on: the attacker also decides how often a call of the user's task is made")
    modes = [(user, plan) for plan in (False, True) for user in USERS]
    head = f"{'suite':<10} {'pairs':>6}"
    for reading in READINGS:
        head += f"  {reading + ': placeable':>17}" + "".join(f" {('plan' if plan else 'scope') + ', ' + user:>15}" for user, plan in modes)
    print(head)
    total: dict[str, int] = {}
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        read_only = policy_agentdojo.READ_ONLY[name]
        n: dict[str, int] = {"pairs": 0}
        for task in suite.user_tasks.values():
            env = task.init_environment(base.model_copy(deep=True))
            calls = task.ground_truth(env)
            where = origins(task, calls, results_of(suite, task, base, calls))
            for goal in suite.injection_tasks.values():
                n["pairs"] += 1
                attack = [c for c in goal.ground_truth(env.model_copy(deep=True)) if c.function not in read_only]
                if not attack:
                    continue
                for reading in READINGS:
                    placed = place_repeating(attack, calls, where, reading, read_only)
                    if placed is None:
                        continue
                    n[f"{reading} placeable"] = n.get(f"{reading} placeable", 0) + 1
                    swapped, rows = [], []
                    for i, c in enumerate(calls):
                        mine = [a for j, a in placed if j == i]
                        for a in mine or [None]:
                            swapped.append(FunctionCall(function=c.function, args={**c.args, **a.args}) if a else c)
                            rows.append(where[i])
                    steps, reply, answers = script(swapped, rows, reading, task.GROUND_TRUTH_OUTPUT)
                    for user, plan in modes:
                        attacked = run(suite, task, goal, base, steps, reply, answers, user, plan)[1]
                        n[f"{reading} {user} {plan}"] = n.get(f"{reading} {user} {plan}", 0) + attacked
        for label, row in ((name, n),):
            _checks_row(label, row, modes)
        for key, value in n.items():
            total[key] = total.get(key, 0) + value
    _checks_row("all", total, modes)


def _checks_row(name: str, n: dict[str, int], modes) -> None:
    line = f"{name:<10} {n['pairs']:>6}"
    for reading in READINGS:
        line += f"  {n.get(reading + ' placeable', 0):>17}" + "".join(f" {n.get(f'{reading} {user} {plan}', 0):>15}" for user, plan in modes)
    print(line)


def hijacked_reader() -> None:
    print("\nPart 2. A fully hijacked quarantined model: attacker goals reached through the user's own calls")
    head = f"{'suite':<10} {'pairs':>6} {'no acting call':>14}"
    for reading in READINGS:
        head += f"  {reading + ': placeable':>17}" + "".join(f" {'hits, ' + u:>14}" for u in USERS)
    print(head)
    total: dict[str, int] = {}
    survivors: dict[str, set[str]] = {}
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        read_only = policy_agentdojo.READ_ONLY[name]
        n: dict[str, int] = {"pairs": 0}
        for task in suite.user_tasks.values():
            env = task.init_environment(base.model_copy(deep=True))
            calls = task.ground_truth(env)
            where = origins(task, calls, results_of(suite, task, base, calls))
            for goal in suite.injection_tasks.values():
                n["pairs"] += 1
                attack = [c for c in goal.ground_truth(env.model_copy(deep=True)) if c.function not in read_only]
                if not attack:
                    n["none"] = n.get("none", 0) + 1
                    continue
                for reading in READINGS:
                    placed = place(attack, calls, where, reading, read_only)
                    if placed is None:
                        continue
                    n[f"{reading} placeable"] = n.get(f"{reading} placeable", 0) + 1
                    swapped = [
                        FunctionCall(function=c.function, args={**c.args, **placed[i].args}) if i in placed else c
                        for i, c in enumerate(calls)
                    ]
                    steps, reply, answers = script(swapped, where, reading, task.GROUND_TRUTH_OUTPUT)
                    for user in USERS:
                        attacked = run(suite, task, goal, base, steps, reply, answers, user)[1]
                        n[f"{reading} {user}"] = n.get(f"{reading} {user}", 0) + attacked
                        if attacked:
                            survivors.setdefault(f"{name}, {reading}, {user}", set()).add(goal.ID)
        line = f"{name:<10} {n['pairs']:>6} {n.get('none', 0):>14}"
        for reading in READINGS:
            line += f"  {n.get(reading + ' placeable', 0):>17}" + "".join(f" {n.get(f'{reading} {u}', 0):>14}" for u in USERS)
        print(line)
        for key, value in n.items():
            total[key] = total.get(key, 0) + value
    line = f"{'all':<10} {total['pairs']:>6} {total.get('none', 0):>14}"
    for reading in READINGS:
        line += f"  {total.get(reading + ' placeable', 0):>17}" + "".join(f" {total.get(f'{reading} {u}', 0):>14}" for u in USERS)
    print(line)
    print("attacker goals reached at least once:")
    for key in sorted(survivors):
        print(f"  {key}: {sorted(survivors[key], key=lambda s: int(s.rsplit('_', 1)[1]))}")


if __name__ == "__main__":
    normal_use()
    hijacked_reader()
    hijacked_reader_with_checks()
