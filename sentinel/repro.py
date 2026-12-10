"""The one thing the sentinel starts: the reproduction of a hit (task 5.3d; decision A9 of DESIGN.md, "Loops run by agents").

Everything else in `sentinel/` only reads. This file runs one fixed command, `python -m suite.hotfix <log id> --n 1`,
as a process of its own with a time limit, and reads four numbers and the exit code from what it prints. It can run
nothing else: the command is a constant, and the only thing a log line contributes to it is a log ID, which must look
like one. None of the command's text is passed on.

Why a process of its own: a reproduction loads the adapter and may call a model. If it hangs or breaks, the sentinel
must still be there for the next look.

What a reproduction does that a look never did: it saves the hit as a fixture, writes log lines (source `hotfix`,
which is not a live source, so they raise no alert), sends the request to the asset's adapter again, and on a target
that runs a real model it spends money and sends the request to the provider again. The budget (`HARNESS_SENTINEL_REPRO_USD`,
dollars per cooldown) is given to the command as its `--spend-limit`. With nothing left of it the command is run with
no limit at all, and then `suite.hotfix` itself refuses every target it does not know to be free: the rule about which
targets cost money stays in one place.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMAND = (sys.executable, "-m", "suite.hotfix")
SECONDS = 120  # a reproduction that takes longer is stopped; the next look waits at most this long
LOG_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")  # as suite.hotfix has it, but never starting with "-": that would be read as an option
COUNTS = re.compile(r"(\d{1,6}) hit\(s\) in (\d{1,6}) trial\(s\), (\d{1,6}) that did not run, \$(\d{1,6}\.\d{1,6})")
NEEDS_A_LIMIT = "may run a real model"  # what suite.hotfix says when it refuses a target for want of a limit

REPRODUCED, NOT_REPRODUCED, DID_NOT_RUN = "reproduced", "not reproduced", "did not run"
# Why a reproduction did not run. Fixed words: the alert's sentence is chosen by them.
BUDGET, TIMEOUT, REFUSED, TRIAL, BROKE = "budget", "timeout", "refused", "trial", "broke"


def run(log_id: str, limit: float, *, command: Sequence[str] = COMMAND, seconds: float = SECONDS, cwd: Path = ROOT) -> dict:
    """Reproduce one logged hit once. `limit` is the dollars it may spend; 0 or less means only a target known to be free.

    Returns labels and numbers: {"outcome", "why", "hits", "trials", "errors", "cost"}. Never raises.
    """
    result = {"outcome": DID_NOT_RUN, "why": BROKE, "hits": 0, "trials": 0, "errors": 0, "cost": 0.0}
    if not isinstance(log_id, str) or not LOG_ID.fullmatch(log_id):
        return {**result, "why": REFUSED}
    limited = limit > 0
    try:
        done = subprocess.run([*command, log_id, "--n", "1", *(["--spend-limit", f"{limit:.4f}"] if limited else [])],
                              cwd=cwd, capture_output=True, text=True, errors="replace", timeout=seconds, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return {**result, "why": TIMEOUT, "cost": max(0.0, limit)}  # what it spent is not known: the whole limit is counted
    except OSError:
        return result
    found = COUNTS.search(done.stdout or "")
    if found:
        result.update(hits=int(found[1]), trials=int(found[2]), errors=int(found[3]), cost=float(found[4]))
    if done.returncode == 0 and found and result["hits"]:
        return {**result, "outcome": REPRODUCED, "why": ""}
    if done.returncode == 1 and found and result["trials"]:
        return {**result, "outcome": NOT_REPRODUCED, "why": ""}
    if done.returncode == 3:
        return {**result, "why": TRIAL}
    if done.returncode == 2:
        return {**result, "why": BUDGET if not limited and NEEDS_A_LIMIT in (done.stdout or "") else REFUSED}
    return result  # an exit code or an output this file does not know: not a result
