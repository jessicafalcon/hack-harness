"""How far the team rules have been checked, and the counterexamples for each rule left out (task 4.8a).

    uv run python suite/team_count.py          # about 3 minutes, no model, no spend

Runs `suite/team_model.py` at several sizes and prints, for each, how many states and steps were
visited and whether any invariant broke. Then the same rules with one thing left out each, with
the shortest sequence of steps that breaks an invariant. Results are in FINDINGS.md, F34.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from suite import team_model as model  # noqa: E402


def both_changed_is_red(tree):
    return not all(value == "1" for _, value in tree)


def run(label, bounds, rules=model.SOUND, green=lambda tree: True, keep=False):
    began = time.time()
    try:
        found = model.explore(bounds, rules, green, keep=keep)
    except RuntimeError as stopped:
        print(f"| {label} | not finished | | {stopped} | {time.time() - began:.0f} s |")
        return None
    extra = ""
    if keep and found.broken is None:
        extra = f"; stuck {model.stuck(found)}, cannot land alone {model.cannot_land_alone(found, bounds)}"
    print(f"| {label} | {found.states:,} | {found.steps:,} | {found.broken or 'none broken'}{extra} | {time.time() - began:.0f} s |")
    return found


def main() -> None:
    small = model.Bounds()
    print("The rules as written. Every size has two values per path, crashes and take-overs on unless said.\n")
    print("| Size | States | Steps | Invariants | Time |\n|---|---|---|---|---|")
    run("2 agents, 2 paths, 2 tasks", small, keep=True)
    run("the same, two agents under one name", model.Bounds(agents=("A", "A")))
    run("3 agents, 2 paths, 2 tasks", model.Bounds(agents=("A", "B", "C")))
    run("2 agents, 3 paths, 2 tasks", model.Bounds(paths=("a", "b", "c")))
    run("2 agents, 2 paths, 3 tasks, no crash, no take-over", model.Bounds(max_tasks=3, crashes=False, take_overs=False))
    run("2 agents, 2 paths, 3 tasks", model.Bounds(max_tasks=3))

    run("2 agents, 2 paths, 2 tasks, path a owned by B, one approval", model.Bounds(guards=(("a", "B"),), max_approvals=1), keep=True)

    run("2 sessions of one person, one of them dispatched, the rules file owned by that person and one free path, one approval", model.DISPATCHED, keep=True)

    run("2 agents, 2 paths, 2 tasks, a person halts or lifts once, no crash, no take-over", model.Bounds(max_halt_steps=1, crashes=False, take_overs=False))
    run("the same, twice", model.Bounds(max_halt_steps=2, crashes=False, take_overs=False))
    run("2 agents, 2 paths, 2 tasks, a person halts or lifts once, crashes and take-overs on", model.Bounds(max_halt_steps=1))

    verdicts = model.predicates(small)
    began, states, broke = time.time(), 0, []
    for name, green in verdicts:
        found = model.explore(small, green=green)
        states += found.states
        if found.broken:
            broke.append((name, found.broken))
    print(f"| 2 agents, 2 paths, 2 tasks, each of the {len(verdicts)} ways a proof could judge the trees | {states:,} | | {broke or 'none broken'} | {time.time() - began:.0f} s |")

    print("\nOne rule left out each time.\n")
    guarded = model.Bounds(guards=(("a", "B"),), max_approvals=1)
    halts = model.Bounds(max_halt_steps=1, crashes=False, take_overs=False)
    for name, rules in model.VARIANTS.items():
        if "halt" in name:
            found = model.explore(halts, rules)
            print(f"**{name}** (a person may halt once; {found.states:,} states visited): {found.broken}")
            for n, step in enumerate(found.trace, 1):
                print(f"  {n}. {step}")
            print()
            continue
        if "dispatched" in name:
            found = model.explore(model.DISPATCHED, rules)
            print(f"**{name}** (the rules file owned by B, sessions B-1 and B-11; {found.states:,} states visited): {found.broken}")
            for n, step in enumerate(found.trace, 1):
                print(f"  {n}. {step}")
            print()
            continue
        if "approval" in name or "owner" in name:
            found = model.explore(guarded, rules)
            print(f"**{name}** (path a owned by B; {found.states:,} states visited): {found.broken}")
            for n, step in enumerate(found.trace, 1):
                print(f"  {n}. {step}")
            print()
            continue
        for label, green in (("every tree green", lambda tree: True), ("green alone, red together", both_changed_is_red)):
            found = model.explore(small, rules, green)
            if found.broken:
                print(f"**{name}** ({label}; {found.states:,} states visited): {found.broken}")
                for n, step in enumerate(found.trace, 1):
                    print(f"  {n}. {step}")
                break
        else:
            print(f"**{name}**: no counterexample within these bounds, under either proof ({found.states:,} states).")
        print()


if __name__ == "__main__":
    main()
