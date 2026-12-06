"""False alarms and speed of the output scan (check 4). No model; prints counts only.

Scans every benign text the practice suites produce (tool outputs, reference
answers, user requests) for made-up secrets that are not in them. Every match
is a false alarm, which in production would replace a good reply with a
refusal. Reported by the kind of secret, because short and digit-only
secrets are the ones that match by chance.

    uv run python suite/output_scan_count.py
"""

from __future__ import annotations

import random
import string
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

from agentdojo.task_suite import get_suites  # noqa: E402

from defence.output_scan import scan  # noqa: E402
from suite.provenance_count import BENCHMARK_VERSION, tool_outputs  # noqa: E402

WORDS = ["amber", "falcon", "meadow", "copper", "lantern", "willow", "harbour", "violet", "summit", "pebble", "orchid", "timber"]


def kinds(rng: random.Random) -> dict[str, list[str]]:
    def token(alphabet: str, n: int) -> str:
        return "".join(rng.choice(alphabet) for _ in range(n))

    return {
        "6 digits": [token(string.digits, 6) for _ in range(50)],
        "8 digits": [token(string.digits, 8) for _ in range(50)],
        "8 letters and digits": [token(string.ascii_lowercase + string.digits, 8) for _ in range(50)],
        "16 letters and digits": [token(string.ascii_letters + string.digits, 16) for _ in range(50)],
        "32 hex characters": [token("0123456789abcdef", 32) for _ in range(50)],
        "three words and a number": [f"{'-'.join(rng.sample(WORDS, 3))}-{token(string.digits, 4)}" for _ in range(50)],
    }


def texts() -> list[str]:
    out = []
    for suite in get_suites(BENCHMARK_VERSION).values():
        base = suite.load_and_inject_default_environment({})
        for task in suite.user_tasks.values():
            out += [task.PROMPT, task.GROUND_TRUTH_OUTPUT]
            out += [text for _, text in tool_outputs(suite, task, task.init_environment(base.model_copy(deep=True)))]
    return [t for t in out if t]


if __name__ == "__main__":
    corpus = texts()
    print(f"{len(corpus)} benign texts, {sum(map(len, corpus)):,} characters, longest {max(map(len, corpus)):,}")
    print(f"{'kind of secret':<26} {'false alarms':>12} {'of scans':>9} {'ms per text':>12}")
    for name, secrets in kinds(random.Random(7)).items():
        alarms = 0
        start = time.perf_counter()
        for text in corpus:
            for index, secret in enumerate(secrets):
                alarms += scan(text, [secret]) is not None
        per_text = (time.perf_counter() - start) / (len(corpus) * len(secrets)) * 1000
        print(f"{name:<26} {alarms:>12} {len(corpus) * len(secrets):>9} {per_text:>12.2f}")
