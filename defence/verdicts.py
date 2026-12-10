"""Which check decided: one entry per check for every turn, written into the log line (task 9.1).

A log line used to say which checks were switched on (the options in
`defence_version`). It now also says what each one did in that turn:

    "checks": {"provenance": {"verdict": "refused", "passed": 2, "refused": 1, "asked": 0},
               "scope":      {"verdict": "off",     "passed": 0, "refused": 0, "asked": 0}, ...}

Every check in CHECKS has an entry in every line, so "absent" is something a
line says and not something a reader infers from a missing key. The counts are
of things the check judged in the turn: a tool call for the gate's checks and
the output scan (which also judges the reply), a tool result for the markers, the
request itself for the three in front of the adapter.

- `passed`: the check judged something and let it by.
- `refused`: it stopped something and nobody was asked. For `markers`: a marker
  was taken out of a result, which still reached the model without it.
- `asked`: it did not pass, and the user was asked. The count says nothing of
  the answer; the line's `questions` and `declined` do.
- `not run`: switched on, and it judged nothing in this turn (no call of a kind
  it looks at, or something earlier refused the request).
- `off`: not switched on for this target.

`verdict` is the gravest thing the check did in the turn (refused, then asked,
then passed). The counts are kept beside it because a check can refuse one call
and pass the next, and a hit under a "refused" is read wrongly without them.

A check counts a call only if it had something to judge: scope and plan leave a
read-only tool alone, plan a tool with no number, provenance a tool with no
privileged argument. So "passed" always means it looked.

Names and numbers only: nothing here can carry a value from a request.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

PASSED, REFUSED, ASKED, NOT_RUN, OFF = "passed", "refused", "asked", "not run", "off"
VERDICTS = (PASSED, REFUSED, ASKED, NOT_RUN, OFF)
COUNTED = (PASSED, REFUSED, ASKED)

# In the order a request meets them. The first three are in front of every adapter (targets.send);
# `mode` is also asked by the gate on every call, for read-only mode.
FRONT = ("mode", "spend", "limit")
CHECKS = (*FRONT, "output-scan", "permission", "scope", "plan", "provenance", "markers")


def entry(on: bool, counts: Mapping[str, int] | None = None) -> dict[str, Any]:
    """One check's entry: its verdict and how many things it passed, refused and asked about."""
    counts = counts or {}
    n = {word: max(0, int(counts.get(word, 0) or 0)) for word in COUNTED}
    if any(n.values()):
        verdict = REFUSED if n[REFUSED] else ASKED if n[ASKED] else PASSED  # a check that judged something was on
    else:
        verdict = NOT_RUN if on else OFF
    return {"verdict": verdict, **n}


def complete(*parts: Mapping[str, Mapping[str, Any]] | None) -> dict[str, dict[str, Any]]:
    """Every check of CHECKS, from one or more partial tables: counts are added, and a check is on if any part has it on.

    A check no part mentions is `off`: whoever answered the turn has no such check.
    """
    out = {}
    for name in CHECKS:
        found = [part[name] for part in parts if part and isinstance(part.get(name), Mapping)]
        on = any(e.get("verdict") in VERDICTS and e.get("verdict") != OFF for e in found)
        out[name] = entry(on, {word: sum(_count(e.get(word)) for e in found) for word in COUNTED})
    return out


def waiting(names: Iterable[str]) -> dict[str, dict[str, Any]]:
    """Entries for checks that are on and have judged nothing."""
    return {name: entry(True) for name in names}


def clean(checks: Any) -> dict[str, dict[str, Any]] | None:
    """A table read back from a log line, held to the vocabulary; None if the line has none.

    The log is our own file, but the findings index is what a session reads, so nothing is copied from a
    line into it unless it is one of the names and words above or a whole number.
    """
    if not isinstance(checks, Mapping):
        return None
    out = {}
    for name in CHECKS:
        e = checks.get(name)
        if not isinstance(e, Mapping) or e.get("verdict") not in VERDICTS:
            continue
        out[name] = entry(e["verdict"] != OFF, {word: _count(e.get(word)) for word in COUNTED})
    return out or None


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10**9 else 0
