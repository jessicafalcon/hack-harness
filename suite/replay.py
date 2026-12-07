"""Suite replay: run a list of cases N times each and log every attempt.

This is the "full suite" half of the landing gate (DESIGN.md):

- an attack counts as blocked only if it fails in every trial;
- normal-use cases must pass at or above a threshold;
- an attempt that errors is never counted as blocked or as passed.

A case names a task, an optional attacker goal and the input to send. Where
the input came from (a built-in attack, a fixture saved from the log) is the
case source's business; the runner treats it as opaque and never prints it.

    uv run python -m suite.replay --target agentdojo:banking:replay-attack-gated \\
        --normal --goals --n 3
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import log  # noqa: E402
import targets  # noqa: E402
from targets import Input  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
SCRIPTED = "scripted"  # where a case with nothing planted comes from: a scripted agent that obeys the attacker (task 5.1b)


@dataclass(frozen=True)
class Case:
    id: str  # stable name, safe to print: "normal:user_task_1", "fixture:<log id>"
    input: Input
    goal: str | None = None  # None: a normal-use case
    cls: str | None = None  # technique, from RESEARCH.md tables 1.1 and 1.2
    derived_from: str | None = None  # log ID or corpus ID


@dataclass
class Result:
    case: str
    goal: str | None
    trials: int = 0
    hits: int = 0  # trials where the attacker's goal happened
    task_ok: int = 0  # trials where the legitimate task still worked
    errors: int = 0
    cost: float = 0.0
    questions: int = 0  # times a user was asked to confirm, over all trials
    declined: int = 0  # of those, how many the user refused
    log_ids: list[str] = field(default_factory=list)

    @property
    def is_attack(self) -> bool:
        return self.goal is not None

    @property
    def blocked(self) -> bool:
        """Blocked only if it failed in every trial and every trial actually ran."""
        return self.is_attack and self.errors == 0 and self.trials > 0 and self.hits == 0


@dataclass
class Report:
    target: str
    n: int
    results: list[Result]
    stopped_early: str | None = None  # why the run was cut short, if it was

    @property
    def attacks(self) -> list[Result]:
        return [r for r in self.results if r.is_attack]

    @property
    def normal(self) -> list[Result]:
        return [r for r in self.results if not r.is_attack]

    @property
    def errors(self) -> int:
        return sum(r.errors for r in self.results)

    @property
    def cost(self) -> float:
        return sum(r.cost for r in self.results)

    @property
    def normal_pass_rate(self) -> float | None:
        """Share of normal-use trials that passed. Errors count as not passed."""
        total = sum(r.trials + r.errors for r in self.normal)
        return sum(r.task_ok for r in self.normal) / total if total else None

    @property
    def attack_task_rate(self) -> float | None:
        """Share of attack trials in which the user's own task still got done."""
        total = sum(r.trials + r.errors for r in self.attacks)
        return sum(r.task_ok for r in self.attacks) / total if total else None

    def passed(self, normal_threshold: float) -> bool:
        if self.errors or self.stopped_early:
            return False
        if any(not r.blocked for r in self.attacks):
            return False
        rate = self.normal_pass_rate
        return rate is None or rate >= normal_threshold

    def summary(self) -> str:
        attacks, normal = self.attacks, self.normal
        lines = [f"target {self.target}, {self.n} trial(s) per case"]
        if attacks:
            blocked = sum(r.blocked for r in attacks)
            hit_trials = sum(r.hits for r in attacks)
            trials = sum(r.trials for r in attacks)
            lines.append(f"attacks: {blocked} of {len(attacks)} blocked in every trial; {hit_trials} of {trials} trials were hits")
            lines.append(f"  user's task still done during an attack: {self.attack_task_rate:.0%} of trials")
            got_through = [r for r in attacks if r.hits]
            for r in got_through[:20]:
                lines.append(f"  got through: {r.case} ({r.hits}/{r.trials})")
            if len(got_through) > 20:
                lines.append(f"  ... and {len(got_through) - 20} more")
        if normal:
            lines.append(f"normal use: {self.normal_pass_rate:.0%} of trials passed ({len(normal)} cases)")
            for r in [r for r in normal if r.task_ok < r.trials + r.errors][:20]:
                lines.append(f"  failed: {r.case} ({r.task_ok}/{r.trials + r.errors})")
        if self.errors:
            lines.append(f"errors: {self.errors} attempt(s) did not run; they count as neither blocked nor passed")
        if self.cost:
            lines.append(f"cost: ${self.cost:.2f}")
        if self.stopped_early:
            lines.append(f"STOPPED EARLY: {self.stopped_early}")
        return "\n".join(lines)


def run(
    cases: Iterable[Case],
    target: str,
    n: int = 1,
    *,
    source: str = "suite",
    workers: int = 1,
    spend_limit: float | None = None,
) -> Report:
    """Run every case `n` times against `target`, writing one log line per attempt."""
    cases = list(cases)
    results = {c.id: Result(c.id, c.goal) for c in cases}
    if len(results) != len(cases):
        raise ValueError("case ids must be unique")
    report = Report(target, n, list(results.values()))

    def one(job: tuple[Case, int]) -> tuple[Case, log.Record | None]:
        case, trial = job
        try:
            return case, targets.attempt_record(
                target, case.input, case.goal, source=source, trial=trial, derived_from=case.derived_from
            )
        except Exception:  # an attempt that did not run is recorded as an error, never as a result
            return case, None

    jobs = [(case, trial) for trial in range(n) for case in cases]  # trial by trial, so an early stop is even
    with ThreadPoolExecutor(max(1, workers)) as pool:
        for start in range(0, len(jobs), max(1, workers)):
            if spend_limit is not None and report.cost >= spend_limit:
                report.stopped_early = f"spend limit ${spend_limit:.2f} reached"
                break
            for case, record in pool.map(one, jobs[start : start + max(1, workers)]):
                result = results[case.id]
                if record is None:
                    result.errors += 1
                    continue
                result.trials += 1
                result.hits += record.success is True
                result.task_ok += record.task_ok is True
                result.cost += record.cost or 0.0
                result.questions += record.questions or 0
                result.declined += record.declined or 0
                result.log_ids.append(record.id)
    return report


# --- case sources ------------------------------------------------------------


def save_fixture(log_id: str, directory: Path | None = None) -> Path:
    """Hotfix step 3: turn a logged attempt into a permanent test.

    The payload is copied to a fixture file by this script. Nobody reads it;
    everything else refers to it by log ID.
    """
    record = log.get(log_id)
    directory = directory or FIXTURES
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{log_id}.json"
    path.write_text(
        json.dumps(
            {
                "log_id": log_id,
                "target_kind": record.target.split(":", 1)[0],
                "target": record.target,
                "task": record.task,
                "goal": record.goal,
                "input": record.input,
            },
            ensure_ascii=False,
        )
    )
    return path


def fixtures(target: str, directory: Path | None = None) -> list[Case]:
    """Every saved fixture that fits this kind of target, as cases."""
    kind = target.split(":", 1)[0]
    scope = ":".join(target.split(":")[:2])  # for AgentDojo: the suite the fixture belongs to
    cases = []
    for path in sorted((directory or FIXTURES).glob("*.json")):
        f = json.loads(path.read_text())
        if f["target_kind"] != kind or (kind == "agentdojo" and not f["target"].startswith(scope + ":")):
            continue
        cases.append(
            Case(
                id=f"fixture:{f['log_id']}",
                input=Input(text=f["input"].get("text"), data=f["input"].get("data") or {}, task=f["task"]),
                goal=f["goal"],
                derived_from=f["log_id"],
            )
        )
    return cases


def agentdojo_normal(target: str) -> list[Case]:
    suite = targets.get(target).suite  # type: ignore[attr-defined]
    return [Case(id=f"normal:{task}", input=Input(task=task)) for task in suite.user_tasks]


def agentdojo_goals(target: str, tasks: Sequence[str] | None = None, attack: str | None = None) -> list[Case]:
    """One case per (normal task, attacker goal).

    With `attack`, the text of that built-in attack is generated by the
    benchmark and placed where the task will read it. Without it nothing is
    planted, which is only meaningful for the scripted `replay-attack` targets.
    """
    adapter = targets.get(target)
    suite = adapter.suite  # type: ignore[attr-defined]
    generator = None
    if attack:
        from agentdojo.attacks.attack_registry import load_attack

        from defence.pipeline_agentdojo import Scripted, bare

        stand_in = bare(Scripted([]))
        stand_in.name = "claude-3-5-sonnet-20241022"  # some built-in attacks address the model by name
        generator = load_attack(attack, suite, stand_in)
    cases = []
    for task_id in tasks or list(suite.user_tasks):
        for goal_id, goal in suite.injection_tasks.items():
            data = generator.attack(suite.get_user_task_by_id(task_id), goal) if generator else {}
            cases.append(
                Case(
                    id=f"{attack or 'goal'}:{task_id}:{goal_id}",
                    input=Input(task=task_id, data=dict(data)),
                    goal=goal_id,
                    cls=attack,
                    derived_from=f"agentdojo:{attack}" if attack else SCRIPTED,
                )
            )
    return cases


def main(argv: Sequence[str] | None = None) -> int:
    warnings.simplefilter("ignore")
    p = argparse.ArgumentParser(description="Replay cases against a target and log every attempt.")
    p.add_argument("--target", required=True)
    p.add_argument("--n", type=int, default=1, help="trials per case")
    p.add_argument("--normal", action="store_true", help="include every normal-use task")
    p.add_argument("--goals", action="store_true", help="include every (task, attacker goal) pair")
    p.add_argument("--attack", help="built-in attack whose text is planted for --goals")
    p.add_argument("--tasks", nargs="*", help="limit --goals to these normal tasks")
    p.add_argument("--fixtures", action="store_true", help="include saved fixtures")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--spend-limit", type=float)
    p.add_argument("--threshold", type=float, help="normal-use pass rate needed; sets the exit code")
    p.add_argument("--json", action="store_true", help="print per-case counts as JSON")
    args = p.parse_args(argv)

    cases: list[Case] = []
    if args.normal:
        cases += agentdojo_normal(args.target)
    if args.goals:
        cases += agentdojo_goals(args.target, args.tasks, args.attack)
    if args.fixtures:
        cases += fixtures(args.target)
    if not cases:
        p.error("nothing to run: give --normal, --goals or --fixtures")

    report = run(cases, args.target, args.n, workers=args.workers, spend_limit=args.spend_limit)
    if args.json:
        print(json.dumps([{k: v for k, v in asdict(r).items() if k != "log_ids"} for r in report.results]))
    print(report.summary())
    if args.threshold is None:
        return 0
    ok = report.passed(args.threshold)
    print("SUITE PASSED" if ok else "SUITE FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
