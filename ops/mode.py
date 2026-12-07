"""Safe mode: one switch a person sets to limit what the defended system does (task 4.7).

For a break that cannot be patched in minutes. Three levels:

- `normal`: nothing changes.
- `read-only`: no tool that changes or sends anything may run; questions are
  still answered. The gate refuses the call (defence/gate.py), whatever the
  scope, the plan or the user says, and the model is told to say so. This
  stops the damage and keeps the part of the service that only reads.
- `off`: every request is refused before the model is called, with the same
  plain sentence as a rate or spend refusal (ops/limits.py `REPLY`).

`read-only` does nothing about a goal reached in the reply alone (a secret in
the answer, a steered reply); for those the only switch is `off`.

A person decides, never code: nothing here changes the level by itself, and
the command refuses unless someone is at a terminal. The level is in a file,
so a restart keeps it and every process on the machine sees a change at its
next request. It fails closed: a file that cannot be read or is damaged is
treated as `off`. A missing file is `normal`.

    mode = Mode()                     # HARNESS_MODE_FILE, default state/mode.json
    mode.level()                      # "normal" | "read-only" | "off"

    uv run python -m ops.mode                              # the level, who set it and when
    uv run python -m ops.mode set read-only --by <name>    # a person, in their own terminal only

This is not the Saturday "freeze" of DESIGN.md, which is about landing changes.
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
DEFAULT_FILE = ROOT / "state" / "mode.json"
NORMAL, READ_ONLY, OFF = "normal", "read-only", "off"
LEVELS = (NORMAL, READ_ONLY, OFF)
KEPT = 50  # past changes kept in the file


def file_from_env() -> Path:
    return Path(os.environ.get("HARNESS_MODE_FILE") or DEFAULT_FILE)


class Mode:
    def __init__(self, file: Path | None = None, clock: Callable[[], float] = time.time) -> None:
        self.file, self._clock = file or file_from_env(), clock

    def read(self) -> dict | None:
        """What the file holds, or None if it cannot be trusted. A missing file is a fresh `normal`."""
        if not self.file.exists():
            return {"level": NORMAL, "by": None, "time": None, "history": []}
        try:
            state = json.loads(self.file.read_text())
        except (ValueError, OSError):
            return None
        good = isinstance(state, dict) and set(state) == {"level", "by", "time", "history"} and state["level"] in LEVELS and isinstance(state["history"], list)
        return state if good else None

    def level(self) -> str:
        """Read from the file every time, so a change made in another process applies to the next request."""
        state = self.read()
        return state["level"] if state else OFF

    def answers(self) -> bool:
        """May a request reach the model at all."""
        return self.level() != OFF

    def acting_allowed(self) -> bool:
        """May a tool that changes or sends something run."""
        return self.level() == NORMAL

    def set(self, level: str, by: str) -> dict:
        """Change the level and keep who did it and when. Replaces a damaged file."""
        if level not in LEVELS:
            raise ValueError(f"the level is one of: {', '.join(LEVELS)}")
        if not by or not by.strip():
            raise ValueError("say who is changing the mode")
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
            "set_by": state["by"] if state else None,
            "set_at": state["time"] if state else None,
            "changes_kept": len(state["history"]) if state else None,
        }


def main(argv: list[str]) -> int:
    from ops import env

    env.load()
    mode = Mode()
    if argv[:1] == ["set"]:
        if len(argv) != 4 or argv[1] not in LEVELS or argv[2] != "--by":
            print(f"usage: python -m ops.mode set {{{'|'.join(LEVELS)}}} --by <name>")
            return 2
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            # Any change of level is a person's decision, in either direction: never a session's, a script's or the sentinel's.
            print("Refused: the mode is changed by a person in their own terminal.")
            return 1
        mode.set(argv[1], argv[3])
    for name, value in mode.status().items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
