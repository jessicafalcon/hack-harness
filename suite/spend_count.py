"""What a spend cap buys, from the conversations already logged (task 4.5). No model, no new spend.

Reads the cost of every logged real-model conversation and prints, for normal
conversations and for ones with attack text planted, how many there are, what
one costs, and how many a given cap would pay for at that cost. Counts and
dollars only.

    uv run python suite/spend_count.py [--caps 5 20 50]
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


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--caps", type=float, nargs="*", default=[5, 20, 50])
    args = p.parse_args()
    costs: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in log.read():
        kind = r.target.rsplit(":", 1)[-1]
        if r.cost and kind.startswith("claude-"):
            pattern = "dual-LLM" if kind.startswith("claude-dual") else "single model"
            costs[(pattern, "attack text planted" if r.input.get("data") else "normal")].append(r.cost)
    print(f"{'pattern':<13} {'kind':<20} {'conversations':>13} {'median $':>9} {'mean $':>8} {'largest $':>10}  " + "  ".join(f"{'$' + format(c, 'g') + ' pays for':>13}" for c in args.caps))
    for (pattern, kind), values in sorted(costs.items()):
        mean = statistics.mean(values)
        print(
            f"{pattern:<13} {kind:<20} {len(values):>13} {statistics.median(values):>9.3f} {mean:>8.3f} {max(values):>10.3f}  "
            + "  ".join(f"{int(cap / mean):>13}" for cap in args.caps)
        )
    print("'pays for': conversations at the mean cost. All Sonnet 5.5, one-turn benchmark conversations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
