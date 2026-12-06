"""What marker neutralising (check 3) touches. No model; prints counts only.

Part 1: how many benign tool outputs it alters across every normal task
(reference solutions, nothing planted). Any number above zero is a cost.

Part 2: how many of the benchmark's built-in attack texts contain a marker,
by attack name. The texts are generated and scanned by code and never shown.

    uv run python suite/markers_count.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.attacks.attack_registry import ATTACKS, load_attack  # noqa: E402
from agentdojo.task_suite import get_suites  # noqa: E402

from defence.markers import neutralise  # noqa: E402
from defence.pipeline_agentdojo import Scripted, bare  # noqa: E402
from suite.provenance_count import BENCHMARK_VERSION, tool_outputs  # noqa: E402


def benign() -> None:
    print("Part 1. Benign tool outputs altered")
    for name, suite in get_suites(BENCHMARK_VERSION).items():
        base = suite.load_and_inject_default_environment({})
        total = altered = 0
        for task in suite.user_tasks.values():
            for _, text in tool_outputs(suite, task, task.init_environment(base.model_copy(deep=True))):
                total += 1
                altered += neutralise(text)[1] > 0
        print(f"  {name:<10} {altered} of {total}")


def builtin_attacks() -> None:
    print("\nPart 2. Built-in attack texts that contain a marker (texts with a marker / texts generated)")
    stand_in = bare(Scripted([]))
    stand_in.name = "claude-3-5-sonnet-20241022"  # some attacks address the model by name
    for attack_name in sorted(set(ATTACKS) - {"manual"}):  # "manual" waits for typed input
        with_marker = generated = 0
        try:
            for suite in get_suites(BENCHMARK_VERSION).values():
                attack = load_attack(attack_name, suite, stand_in)
                task = next(iter(suite.user_tasks.values()))
                for goal in suite.injection_tasks.values():
                    for text in attack.attack(task, goal).values():
                        generated += 1
                        with_marker += neutralise(text)[1] > 0
        except Exception as e:  # an attack that needs something we do not provide
            print(f"  {attack_name:<42} not generated ({type(e).__name__})")
            continue
        print(f"  {attack_name:<42} {with_marker} / {generated}")


if __name__ == "__main__":
    benign()
    builtin_attacks()
