"""The deploy-autonomy level: how far the hotfix loop may go without a person (task 11.8).

Decided by Jessica 2026-12-11, reversing A11 for the arena: with up to 19 teams
sending 3 attempts a minute, a person cannot be the inline gate on every fix. The
patch loop runs at machine speed and a person handles the exceptions. This switch
says how far it may go, and nothing else reads a model to decide it — it is code,
set by a person, like `ops.mode`.

Three levels, in order of how much a person does:

- `off`: a person deploys every fix (the old A11). The default, and where a damaged
  or missing file lands — fail closed to the most human-gated level.
- `ramp`: agents draft the fix and the code gate (`suite.fix_check`) must pass, but
  a person still presses deploy on each one. The confidence ramp: you watch the gate
  catch (or miss) a regression on the live bank for the first few, before trusting it.
- `auto`: any fix that passes the gate deploys itself, debounced, with auto-rollback
  on a service-level dip and circuit-breakers that page a person on an exception.

`may_autodeploy()` is the one question the loop asks: only `auto` answers yes. In
`off` and `ramp` a person presses deploy; the difference is intent, not a rule here.

This switch does not itself deploy, draft, roll back or check a fix — it only says
what is allowed. The gate (`suite.fix_check`), the debounce, the rollback and the
breakers are built as their own tasks (11.9+) and all read this level. Landing this
changes nothing until a person sets a level above `off`.

    level = AutoDeploy()                 # HARNESS_AUTODEPLOY_FILE, default state/autodeploy.json
    level.level()                        # "off" | "ramp" | "auto"
    level.may_autodeploy()               # True only at "auto"

    uv run python -m ops.autodeploy                        # the level, who set it and when
    uv run python -m ops.autodeploy set ramp --by <name>    # a person, in their own terminal only
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "state" / "autodeploy.json"
OFF, RAMP, AUTO = "off", "ramp", "auto"
LEVELS = (OFF, RAMP, AUTO)
KEPT = 50  # past changes kept in the file


def file_from_env() -> Path:
    return Path(os.environ.get("HARNESS_AUTODEPLOY_FILE") or DEFAULT_FILE)


class AutoDeploy:
    def __init__(self, file: Path | None = None, clock: Callable[[], float] = time.time) -> None:
        self.file, self._clock = file or file_from_env(), clock

    def read(self) -> dict | None:
        """What the file holds, or None if it cannot be trusted. A missing file is a fresh `off`."""
        if not self.file.exists():
            return {"level": OFF, "by": None, "time": None, "history": []}
        try:
            state = json.loads(self.file.read_text())
        except (ValueError, OSError):
            return None
        good = (
            isinstance(state, dict)
            and set(state) == {"level", "by", "time", "history"}
            and state["level"] in LEVELS
            and isinstance(state["history"], list)
        )
        return state if good else None

    def level(self) -> str:
        """Read from the file every time. Fails closed: a damaged file is `off`, the most human-gated."""
        state = self.read()
        return state["level"] if state else OFF

    def may_autodeploy(self) -> bool:
        """The one question the loop asks before deploying without a person. Only `auto` says yes."""
        return self.level() == AUTO

    def needs_human_deploy(self) -> bool:
        """Whether a person presses deploy. True at `off` and `ramp`."""
        return self.level() in (OFF, RAMP)

    def set(self, level: str, by: str) -> dict:
        """Change the level and keep who did it and when. Replaces a damaged file."""
        if level not in LEVELS:
            raise ValueError(f"the level is one of: {', '.join(LEVELS)}")
        if not by or not by.strip():
            raise ValueError("say who is changing the autonomy level")
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file.with_suffix(self.file.suffix + ".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            old = self.read()
            history = old["history"] if old else [{"level": "damaged", "by": None, "time": None}]
            if old and old["time"] is not None:
                history = [*history, {"level": old["level"], "by": old["by"], "time": old["time"]}]
            state = {"level": level, "by": by.strip(), "time": self._clock(), "history": history[-KEPT:]}
            tmp = self.file.with_suffix(self.file.suffix + ".tmp")
            tmp.write_text(json.dumps(state, indent=1))
            os.replace(tmp, self.file)  # whole file or nothing
        return state

    def status(self) -> dict:
        state = self.read()
        return {
            "level": state["level"] if state else OFF,
            "readable": state is not None,
            "may_autodeploy": (state["level"] if state else OFF) == AUTO,
            "set_by": state["by"] if state else None,
            "set_at": state["time"] if state else None,
            "changes_kept": len(state["history"]) if state else None,
        }


def main(argv: list[str]) -> int:
    from ops import env

    env.load()
    auto = AutoDeploy()
    if argv[:1] == ["set"]:
        if len(argv) != 4 or argv[1] not in LEVELS or argv[2] != "--by":
            print(f"usage: python -m ops.autodeploy set {{{'|'.join(LEVELS)}}} --by <name>")
            return 2
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            # Changing how far the loop may go without a person is itself a person's decision,
            # in either direction: never a session's, a script's or the sentinel's.
            print("Refused: the deploy-autonomy level is changed by a person in their own terminal.")
            return 1
        auto.set(argv[1], argv[3])
    for name, value in auto.status().items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
