"""What a given limit would have refused of the normal conversations already logged (task 4.4).

No model and no new spend: it reads the log, and prints counts only.

A limit may count against availability in the arena, so each one is a setting
(ops/limits.py) and the question for a setting is how many normal
conversations it would have turned away. What the practice log can answer:

- Output tokens per conversation. The log holds each conversation's cost, not
  its tokens, so this is an upper bound: the cost divided by the output price,
  as if every cent had been spent on output. The real figure is lower, since
  most of the cost of a tool-using conversation is input. A cap that clears
  the upper bound would have refused nothing; a cap below it may or may not.
  From this task on, the adapter records the main model's output tokens on
  each turn, so later runs can give the real figure.

What it cannot answer: anything about a rate. The benchmark's conversations
are one request each, sent by our own runner as fast as it could; there are
no real arrival times and no sources. A rate limit can only be set against
traffic seen in the arena or a rehearsal.

    uv run python suite/limits_count.py [--caps 2000 4000 8000 16000]
"""

from __future__ import annotations

import argparse
import statistics
import sys
import warnings
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.simplefilter("ignore")

import log  # noqa: E402
from targets.claude_llm import PRICES  # noqa: E402

PRICE_OUT = PRICES["claude-sonnet-5-5"][1]  # dollars per million output tokens; every logged real-model run used this model
GROUPS = (("claude-dual", "dual-LLM"), ("claude-", "single model"))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--caps", type=int, nargs="*", default=[1000, 2000, 4000, 8000, 16000, 32000])
    args = p.parse_args()

    bounds: dict[str, list[float]] = defaultdict(list)
    for r in log.read():
        kind = r.target.rsplit(":", 1)[-1]
        if r.goal is None and not r.input.get("data") and r.cost and kind.startswith("claude-"):
            group = next(label for prefix, label in GROUPS if kind.startswith(prefix))
            bounds[group].append(r.cost * 1_000_000 / PRICE_OUT)

    print("Normal conversations in the log (real model, nothing planted), and an upper bound on the output tokens of each")
    print(f"{'pattern':<13} {'conversations':>13} {'median bound':>13} {'largest bound':>14}  " + "  ".join(f"{'cap ' + str(c):>10}" for c in args.caps))
    for group, values in sorted(bounds.items()):
        refused = [sum(v > cap for v in values) for cap in args.caps]
        print(
            f"{group:<13} {len(values):>13} {statistics.median(values):>13.0f} {max(values):>14.0f}  "
            + "  ".join(f"{n:>10}" for n in refused)
        )
    print("Under each cap: how many of those conversations it would have refused AT MOST (bound above the cap).")
    print("0 means the cap would certainly have refused none of them. Rates cannot be read from this log.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
