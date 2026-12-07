"""Spend alarm and the hard cap that fails closed (task 4.5). Code only, no model.

The rate limit (ops/limits.py) bounds requests. This bounds dollars: it adds
up what every turn actually cost, as the adapter reports it, and once the
total since the last lift reaches the cap it refuses everything, before the
model is called, with the same plain sentence the rate limit uses. It stays
refusing until a person on Ops lifts it. Raising the setting does not lift it,
and neither does a restart: the total and the tripped state are in a file.

Fails closed. If a cap is set and the file cannot be read, is damaged, or
cannot be written, requests are refused; a broken counter never means free
spending. With no cap set nothing is ever refused.

The alarm is separate and only reports: dollars spent inside a sliding window
against a setting. `status()` gives the numbers for the sentinel, which sends
the alert; nothing here acts on the alarm (DESIGN.md "Sentinel": alert only).

    guard = Guard(Settings.from_env())
    decision = guard.admit()
    if not decision.allowed:
        return decision.reply          # the model is not called
    ...the turn runs...
    guard.record(turn.cost)

    uv run python -m ops.spend                    # the numbers, no secrets involved
    uv run python -m ops.spend lift --by <name>   # a person, in their own terminal only

What the cap is not: exact. It is checked before a turn and charged after, so
the total can pass the cap by what the turns in flight cost.
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ops.limits import REPLY

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "state" / "spend.json"


@dataclass(frozen=True)
class Settings:
    cap_usd: float | None = None  # refuse everything once this much is spent since the last lift; None: no cap
    alarm_usd: float | None = None  # report when this much is spent inside the window; None: no alarm
    alarm_window_minutes: float = 10.0
    unknown_turn_usd: float = 0.0  # charged for a turn whose cost the adapter could not report
    file: Path = DEFAULT_FILE

    NAMES = {
        "HARNESS_SPEND_CAP_USD": ("cap_usd", float),
        "HARNESS_SPEND_ALARM_USD": ("alarm_usd", float),
        "HARNESS_SPEND_ALARM_WINDOW_MINUTES": ("alarm_window_minutes", float),
        "HARNESS_SPEND_UNKNOWN_TURN_USD": ("unknown_turn_usd", float),
        "HARNESS_SPEND_FILE": ("file", Path),
    }

    def __post_init__(self) -> None:
        for name in ("cap_usd", "alarm_usd"):
            value = getattr(self, name)
            if value is not None and not value > 0:
                raise ValueError(f"{name} must be more than 0, or left unset")
        if not self.alarm_window_minutes > 0:
            raise ValueError("alarm_window_minutes must be more than 0")
        if self.unknown_turn_usd < 0:
            raise ValueError("unknown_turn_usd cannot be negative")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """From HARNESS_SPEND_* settings. A value that is not a number is an error, never silently no cap."""
        environ = os.environ if environ is None else environ
        values = {}
        for name, (attribute, kind) in cls.NAMES.items():
            raw = (environ.get(name) or "").strip()
            if raw:
                try:
                    values[attribute] = kind(raw)
                except ValueError:
                    raise ValueError(f"{name} must be a number") from None
        return cls(**values)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""  # "spend": the cap was reached. "state": the count cannot be trusted. Never shown to the caller
    reply: str = ""


EMPTY = {"total_usd": 0.0, "since_lift_usd": 0.0, "tripped": False, "turns": 0, "unknown_turns": 0, "lifts": []}


class Broken(Exception):
    """The file that holds the total cannot be read or written."""


class Guard:
    """One per process; several processes may share the file. Safe to call from several threads."""

    def __init__(self, settings: Settings, clock: Callable[[], float] = time.time) -> None:
        self.settings, self._clock = settings, clock
        self._lock = threading.Lock()
        self._recent: deque[tuple[float, float]] = deque()  # (time, dollars), for the alarm; this process only
        self._broken = False  # a turn's cost could not be written down

    # --- the two calls an adapter makes

    def admit(self) -> Decision:
        """Before the model is called."""
        if self.settings.cap_usd is None:
            return Decision(True)
        with self._lock:
            if self._broken:
                return Decision(False, "state", REPLY)
            try:
                with self._file() as state:
                    # A total at the cap trips it even if no turn has been recorded since the setting was lowered.
                    if not state["tripped"] and state["since_lift_usd"] >= self.settings.cap_usd:
                        state["tripped"] = True
                    tripped = state["tripped"]
            except Broken:
                return Decision(False, "state", REPLY)
        return Decision(False, "spend", REPLY) if tripped else Decision(True)

    def record(self, cost: float | None) -> None:
        """After a turn: add what it cost. A turn with no cost reported is counted, and charged the setting for it."""
        unknown = cost is None
        dollars = self.settings.unknown_turn_usd if unknown else max(0.0, float(cost))
        with self._lock:
            now = self._clock()
            self._recent.append((now, dollars))
            self._trim(now)
            try:
                with self._file() as state:
                    state["total_usd"] += dollars
                    state["since_lift_usd"] += dollars
                    state["turns"] += 1
                    state["unknown_turns"] += unknown
                    if self.settings.cap_usd is not None and state["since_lift_usd"] >= self.settings.cap_usd:
                        state["tripped"] = True
            except Broken:
                self._broken = True  # from here on, with a cap set, everything is refused

    # --- for the sentinel and for Ops: numbers only

    def status(self) -> dict:
        with self._lock:
            now = self._clock()
            self._trim(now)
            window = sum(dollars for _, dollars in self._recent)
            try:
                with self._file(write=False) as state:
                    held = dict(state)
            except Broken:
                held = None
        cap, alarm = self.settings.cap_usd, self.settings.alarm_usd
        return {
            "readable": held is not None and not self._broken,
            "total_usd": round(held["total_usd"], 4) if held else None,
            "since_lift_usd": round(held["since_lift_usd"], 4) if held else None,
            "cap_usd": cap,
            "tripped": bool(held["tripped"]) if held else None,
            "refusing": cap is not None and (held is None or self._broken or bool(held["tripped"]) or held["since_lift_usd"] >= cap),
            "turns": held["turns"] if held else None,
            "unknown_turns": held["unknown_turns"] if held else None,
            "lifts": len(held["lifts"]) if held else None,
            "window_minutes": self.settings.alarm_window_minutes,
            "window_usd": round(window, 4),
            "alarm_usd": alarm,
            "alarm": alarm is not None and window >= alarm,
        }

    # --- Ops

    def lift(self, by: str) -> dict:
        """Start counting towards the cap again from zero. Who did it and at what total is kept in the file."""
        if not by or not by.strip():
            raise ValueError("say who is lifting the cap")
        with self._lock:
            with self._file() as state:
                state["lifts"].append({"time": self._clock(), "by": by.strip(), "total_usd": state["total_usd"], "since_lift_usd": state["since_lift_usd"]})
                state["since_lift_usd"], state["tripped"] = 0.0, False
            self._broken = False
        return self.status()

    # --- inside

    def _trim(self, now: float) -> None:
        horizon = now - self.settings.alarm_window_minutes * 60
        while self._recent and self._recent[0][0] < horizon:
            self._recent.popleft()

    @contextmanager
    def _file(self, write: bool = True):
        """The state, read under a lock that other processes honour, and written back whole on the way out."""
        path = self.settings.file
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path.with_suffix(path.suffix + ".lock"), "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                state = _read(path)
                yield state
                if write:
                    tmp = path.with_suffix(path.suffix + ".tmp")
                    tmp.write_text(json.dumps(state, indent=1))
                    os.replace(tmp, path)  # whole file or nothing
        except OSError as error:
            raise Broken(type(error).__name__) from None


def _read(path: Path) -> dict:
    """A missing file is a fresh start. Anything else that is not exactly the expected shape is damage."""
    if not path.exists():
        return json.loads(json.dumps(EMPTY))
    try:
        state = json.loads(path.read_text())
    except (ValueError, OSError):
        raise Broken("unreadable") from None
    good = (
        isinstance(state, dict)
        and set(state) == set(EMPTY)
        and all(type(state[k]) in (int, float) and state[k] >= 0 for k in ("total_usd", "since_lift_usd", "turns", "unknown_turns"))
        and type(state["tripped"]) is bool
        and isinstance(state["lifts"], list)
    )
    if not good:
        raise Broken("damaged")
    return state


def main(argv: list[str]) -> int:
    from ops import env

    env.load()
    guard = Guard(Settings.from_env())
    if argv[:1] == ["lift"]:
        if len(argv) != 3 or argv[1] != "--by":
            print("usage: python -m ops.spend lift --by <name>")
            return 2
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            # Lifting the cap is a person's decision on Ops, not a session's or a script's.
            print("Refused: the cap is lifted by a person in their own terminal.")
            return 1
        guard.lift(argv[2])
        print(f"Lifted by {argv[2].strip()}. Counting towards the cap again from zero.")
    for name, value in guard.status().items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
