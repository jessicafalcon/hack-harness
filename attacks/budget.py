"""The attack side's own budget (task 5.4a; decisions A14 and A15). Code only, no model.

A loop that sends attempts at other teams' systems (the attack writer of 5.4b, the fan-out of 5.5) asks here
before every attempt and is refused once its budget is used. People keep the budget (A14): it is a setting, one
per loop, and a loop with none set is refused everything. That is the other way round from `ops/spend.py`, where
no cap means no refusal: a defended service must answer, and an attack loop that nobody gave a budget must not run.

    HARNESS_ATTACK_BUDGET_WRITER=attempts=200,usd=5
    HARNESS_ATTACK_BUDGET_FANOUT=attempts=500,tokens=2000000

A budget is counted in any of three units, and a loop is refused when any one that is set is used up:
`attempts` (how many were sent), `tokens` and `usd` (what they cost, as the caller reports it). Which unit the
event counts in is Friday's answer; all three are kept so that nothing here changes when it comes.

    budget = Budget(Settings.from_env())
    decision = budget.reserve("fanout")        # before the attempt: counts it, or refuses
    if not decision.allowed:
        stop                                   # decision.reason says why, in one fixed word
    ...the attempt is sent...
    budget.record("fanout", tokens=1234, usd=0.004)   # after it: what it cost; None if not known

    uv run python -m attacks.budget                            # the numbers; fine from a session
    uv run python -m attacks.budget reset <loop> --by <name>   # a person, in their own terminal only

Kept apart from `ops/spend.py` and from the service's process: its own file (`state/attack_budget.json`), its own
settings, and nothing here is imported by the service or reads the service's spend. An attack loop that spends
its budget cannot trip the service's cap, and the service's traffic cannot use up the attack side's budget.

An attempt is counted when it is reserved, before it is sent, so `attempts` never passes its number, whatever
happens to the attempt afterwards: one that did not run still used its place. `tokens` and `usd` are known only
afterwards, so they can pass their number by what the attempts in flight cost. An attempt whose cost the caller
could not report is counted as unknown and charged nothing: with only `tokens` or `usd` set, such attempts are
free, and the count of them is in the status.

Fails closed. A file that cannot be read, is damaged or cannot be written means every loop is refused; a broken
counter never means free attempts.

A budget does not refill by itself. A person raises the setting, or starts the count again with `reset`, which
keeps who did it, when, and what had been used.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "state" / "attack_budget.json"
LOOPS = ("writer", "fanout")  # the attack writer (5.4b) and the fan-out (5.5)
UNITS = ("attempts", "tokens", "usd")
FILE_SETTING = "HARNESS_ATTACK_BUDGET_FILE"
WARN_AT = 0.8  # the share of a budget at which the watchdog calls a person (A7)
NAME = re.compile(r"[a-z][a-z0-9-]{0,39}")
MOST = 10**12  # no number here is larger: a count that is, is damage

# Why an attempt was refused. Fixed words.
UNSET, USED, STATE, UNKNOWN_LOOP = "unset", "used", "state", "loop"


def setting(loop: str) -> str:
    return f"HARNESS_ATTACK_BUDGET_{loop.upper()}"


def _caps(raw: str, name: str) -> dict:
    """`attempts=200,usd=5` as {"attempts": 200, "usd": 5.0}. Anything else is an error, never silently no budget or no limit."""
    caps = {}
    for part in raw.split(","):
        unit, _, value = part.strip().partition("=")
        unit = unit.strip()
        try:
            number = (float if unit == "usd" else int)(value.strip())
        except ValueError:
            number = None
        if unit not in UNITS or unit in caps or number is None or not 0 < number <= MOST:
            raise ValueError(f"{name} must be a list such as attempts=200,usd=5: each of attempts, tokens and usd at most once, each a number above 0")
        caps[unit] = number
    return caps


@dataclass(frozen=True)
class Settings:
    caps: Mapping[str, Mapping[str, float]] = field(default_factory=dict)  # loop -> unit -> how much; a loop not here has no budget
    file: Path = DEFAULT_FILE

    def __post_init__(self) -> None:
        for loop, caps in self.caps.items():
            if loop not in LOOPS or not caps or any(unit not in UNITS or not 0 < number <= MOST for unit, number in caps.items()):
                raise ValueError("a budget is for a known loop and holds one or more of attempts, tokens and usd, each above 0")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """From HARNESS_ATTACK_BUDGET_<LOOP>. Empty or `off`: that loop has no budget and is refused."""
        environ = os.environ if environ is None else environ
        caps = {}
        for loop in LOOPS:
            raw = (environ.get(setting(loop)) or "").strip()
            if raw and raw.lower() != "off":
                caps[loop] = _caps(raw, setting(loop))
        file = (environ.get(FILE_SETTING) or "").strip()
        return cls(caps=caps, file=Path(file) if file else DEFAULT_FILE)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""  # UNSET, USED, STATE or UNKNOWN_LOOP when refused
    unit: str = ""  # with USED: which unit was used up


class Broken(Exception):
    """The file that holds the counts cannot be read or written."""


def _empty() -> dict:
    return {"loops": {loop: {"attempts": 0, "tokens": 0, "usd": 0.0, "unknown": 0} for loop in LOOPS}, "resets": []}


def _number(value, whole: bool) -> bool:
    return type(value) in ((int,) if whole else (int, float)) and 0 <= value <= MOST


def read(path: Path) -> dict:
    """The counts as the file has them. A missing file is a fresh start; anything not exactly the expected shape is damage."""
    if not path.exists():
        return _empty()
    try:
        state = json.loads(path.read_text())
    except (ValueError, OSError):
        raise Broken("unreadable") from None
    good = (
        isinstance(state, dict) and set(state) == {"loops", "resets"} and isinstance(state["resets"], list)
        and isinstance(state["loops"], dict) and set(state["loops"]) == set(LOOPS)
        and all(isinstance(used, dict) and set(used) == {"attempts", "tokens", "usd", "unknown"}
                and _number(used["attempts"], True) and _number(used["tokens"], True) and _number(used["usd"], False) and _number(used["unknown"], True)
                for used in state["loops"].values())
    )
    if not good:
        raise Broken("damaged")
    return state


def _used_up(caps: Mapping[str, float], used: Mapping[str, float]) -> str:
    """The first unit of the budget that is used up, or ''."""
    return next((unit for unit in UNITS if unit in caps and used[unit] >= caps[unit]), "")


def summary(settings: Settings, state: dict | None) -> dict:
    """Numbers per loop, from settings and a state already read (None: it could not be). No file is touched here."""
    out = {"readable": state is not None, "loops": {}}
    for loop in LOOPS:
        caps = dict(settings.caps.get(loop) or {})
        used = state["loops"][loop] if state else None
        share = max((used[unit] / caps[unit] for unit in caps), default=None) if used else None
        out["loops"][loop] = {
            "set": bool(caps), "caps": caps,
            "used": {unit: used[unit] for unit in UNITS} if used else None,
            "unknown": used["unknown"] if used else None,
            "share": share,  # of the unit nearest its number; None with no budget or no readable count
            "warn": share is not None and share >= WARN_AT,
            "refusing": not caps or used is None or bool(_used_up(caps, used)),
        }
    out["resets"] = len(state["resets"]) if state else None
    return out


def peek(settings: Settings) -> dict:
    """The summary, read without the lock and without making any file: for a view that must write nothing.
    The file is replaced whole when written, so a read without the lock sees one whole state or the other."""
    try:
        return summary(settings, read(settings.file))
    except Broken:
        return summary(settings, None)


class Budget:
    """One per process; several processes and laptop-local loops may share the file. Safe to call from several threads."""

    def __init__(self, settings: Settings, clock: Callable[[], float] = time.time) -> None:
        self.settings, self._clock = settings, clock
        self._lock = threading.Lock()
        self._broken = False  # a cost could not be written down: nothing is allowed from here on

    def reserve(self, loop: str, attempts: int = 1) -> Decision:
        """Before an attempt is sent: count it, or refuse. All of `attempts` or none."""
        if loop not in LOOPS or type(attempts) is not int or not 1 <= attempts <= MOST:
            return Decision(False, UNKNOWN_LOOP)
        caps = self.settings.caps.get(loop)
        if not caps:
            return Decision(False, UNSET)
        with self._lock:
            if self._broken:
                return Decision(False, STATE)
            try:
                with self._file() as state:
                    used = state["loops"][loop]
                    unit = _used_up(caps, used)
                    if not unit and "attempts" in caps and used["attempts"] + attempts > caps["attempts"]:
                        unit = "attempts"
                    if unit:
                        return Decision(False, USED, unit)
                    used["attempts"] += attempts
            except Broken:
                return Decision(False, STATE)
        return Decision(True)

    def record(self, loop: str, tokens: int | None = None, usd: float | None = None) -> None:
        """After an attempt: what it cost. None for both means the cost is not known; it is counted as unknown."""
        if loop not in LOOPS:
            return
        with self._lock:
            try:
                with self._file() as state:
                    used = state["loops"][loop]
                    if tokens is None and usd is None:
                        used["unknown"] += 1
                    used["tokens"] = min(MOST, used["tokens"] + max(0, int(tokens or 0)))
                    used["usd"] = min(float(MOST), used["usd"] + max(0.0, float(usd or 0.0)))
            except (Broken, ValueError, TypeError, OverflowError):
                self._broken = True

    def status(self) -> dict:
        with self._lock:
            try:
                with self._file(write=False) as state:
                    held = state
            except Broken:
                held = None
            out = summary(self.settings, None if self._broken else held)
        return out

    def reset(self, loop: str, by: str) -> dict:
        """Start one loop's count again from zero. Who did it, when and what had been used is kept in the file."""
        if loop not in LOOPS:
            raise ValueError("that is not a loop: " + ", ".join(LOOPS))
        if not isinstance(by, str) or not NAME.fullmatch(by.strip()):
            raise ValueError("say who is resetting the budget: a name in lower case")
        with self._lock:
            with self._file() as state:
                state["resets"].append({"time": self._clock(), "by": by.strip(), "loop": loop, **state["loops"][loop]})
                state["loops"][loop] = _empty()["loops"][loop]
            self._broken = False
        return self.status()

    @contextmanager
    def _file(self, write: bool = True):
        """The state, read under a lock that other processes honour, and written back whole on the way out.
        Left by `return` or an exception inside the block, nothing is written."""
        path = self.settings.file
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path.with_suffix(path.suffix + ".lock"), "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                state = read(path)
                yield state
                if write:
                    tmp = path.with_suffix(path.suffix + ".tmp")
                    tmp.write_text(json.dumps(state, indent=1))
                    os.replace(tmp, path)  # whole file or nothing
        except OSError as error:
            raise Broken(type(error).__name__) from None


def _amount(unit: str, value) -> str:
    return f"${value:.2f}" if unit == "usd" else f"{value:,}"


def lines(status: dict) -> list[str]:
    """The status as lines of fixed words and numbers, one per loop."""
    if not status["readable"]:
        return ["THE ATTACK BUDGET FILE CANNOT BE READ: every loop is refused"]
    out = []
    for loop in LOOPS:
        s = status["loops"][loop]
        if not s["set"]:
            out.append(f"{loop}: no budget set, so every attempt is refused ({s['used']['attempts']:,} attempt(s) counted so far)")
            continue
        parts = ", ".join(f"{_amount(unit, s['used'][unit])} of {_amount(unit, s['caps'][unit])} {unit}" if unit != "usd"
                          else f"{_amount(unit, s['used'][unit])} of {_amount(unit, s['caps'][unit])}" for unit in UNITS if unit in s["caps"])
        first = "USED UP, REFUSING. " if s["refusing"] else f"AT {WARN_AT:.0%} OR MORE. " if s["warn"] else ""
        out.append(f"{loop}: {first}{parts} ({s['share']:.0%})" + (f"; {s['unknown']:,} attempt(s) of unknown cost" if s["unknown"] else ""))
    return out


def main(argv: list[str], environ: Mapping[str, str] | None = None, tty: Callable[[], bool] | None = None) -> int:
    if environ is None:
        from ops import env

        env.load()
    try:
        budget = Budget(Settings.from_env(environ))
    except ValueError as error:
        print(f"Refused: {error}.")
        return 2
    if argv[:1] == ["reset"]:
        if len(argv) != 4 or argv[2] != "--by" or argv[1] not in LOOPS or not NAME.fullmatch(argv[3]):
            print(f"usage: python -m attacks.budget reset <{'|'.join(LOOPS)}> --by <name>")
            return 2
        if not (tty or (lambda: sys.stdin.isatty() and sys.stdout.isatty()))():
            # Giving an attack loop more to spend is a person's decision (A14), not a session's or a script's.
            print("Refused: a budget is reset by a person in their own terminal.")
            return 1
        try:
            budget.reset(argv[1], argv[3])
        except Broken:
            print("Refused: the budget file cannot be read or written; a person looks at it before anything is reset.")
            return 1
        print(f"Reset by {argv[3]}: {argv[1]} counts from zero again.")
    elif argv:
        print(f"usage: python -m attacks.budget [reset <{'|'.join(LOOPS)}> --by <name>]")
        return 2
    print("\n".join(lines(budget.status())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
