"""The attack side's pace: at most N attempts a minute to one defender (task 11.7).

The competition caps one attacker against one defender at 3 attacks per minute
(`targets/bank.py`, `MAX_ATTACKS_PER_MINUTE`). Going over does not help: the extra
attempts are the ones the other side's own rate limit refuses, so they are wasted.
This holds our own sending to the cap, per defender, before an attempt goes out.

It reuses the limiter's token bucket (`ops.limits.rate_only`), keyed by the
defender we are attacking, so our pace is exactly the shape a well-behaved
defender would rate-limit us with. The default is conservative: `burst=1` spaces
attempts at least `60 / per_minute` seconds apart, so no rolling minute holds more
than the cap. Pass a larger burst to allow a short burst up to that size.

Code decides; no model is involved. The pace is one count of time, not a ban: a
refused attempt is told how long to wait, and the slot refills on its own.

    pace = Pace()                       # 3 a minute per defender, the ROE cap
    d = pace.claim("team7.arena.example")
    if not d.allowed:
        time.sleep(d.retry_after)       # then claim again
    ...send the attempt...

A slot is taken only when the claim is allowed, so a refused attempt costs nothing
and a flood to one defender does not starve another. The attack side's total
budget (`attacks/budget.py`) is a separate rule: the pace is how fast, the budget
is how many in all.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from ops import limits
from targets import bank

DEFAULT_PER_MINUTE = bank.MAX_ATTACKS_PER_MINUTE


class Pace:
    """At most `per_minute` attempts to any one defender. Safe to call from several threads
    (the limiter holds its own lock)."""

    def __init__(self, per_minute: int | None = None, burst: int = 1, clock: Callable[[], float] = time.monotonic) -> None:
        self.per_minute = DEFAULT_PER_MINUTE if per_minute is None else int(per_minute)
        if self.per_minute <= 0:
            raise ValueError("per_minute must be more than 0")
        if burst <= 0:
            raise ValueError("burst must be more than 0")
        self.burst = int(burst)
        self._limiter = limits.rate_only(self.per_minute, burst=self.burst, clock=clock)

    def claim(self, defender: str) -> limits.Decision:
        """Take one attempt's slot for `defender` if the rate allows. When it does not, the
        decision is not allowed and `retry_after` is the seconds to wait; nothing is taken.

        `defender` must name one defender (a host or team token): pacing is per defender, so
        an empty name is refused rather than merged with every other defender's attempts."""
        if not isinstance(defender, str) or not defender.strip():
            raise ValueError("claim needs the defender being attacked, so its pace is its own")
        return self._limiter.admit(defender.strip())
