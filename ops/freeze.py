"""The landing freeze: while it is on, only hotfix-sized changes land (task 4.7b).

DESIGN.md, "Hotfix loop": from Saturday 14:00 no new structure and no
refactors; hotfixes are allowed. This makes that a check. A person switches
the freeze on; from then the proof fails if the repository differs from the
commit at which it was switched on in any file outside a short list (`ALLOWED`:
policy tables, the prompt text, fixtures, tests, settings, the written record).
Anything else needs an override that names a path, a person and a reason.

The freeze is a committed file, `ops/freeze.json`, so it reaches every clone
and every agent with the next pull, and so that switching it on, off, or
allowing a path is a change people can see in the history. No file means no
freeze. A file that cannot be read is treated as a freeze that nothing passes.

It is about what lands in the repository. What the running service does is
`ops/mode.py`.

    uv run python -m ops.freeze                                        # state, and what the check finds now
    uv run python -m ops.freeze on --by <name>                         # a person, in their own terminal only
    uv run python -m ops.freeze allow <path> --by <name> --reason "…"  # likewise
    uv run python -m ops.freeze off --by <name>                        # likewise

What it is not: a lock. The file can be edited by anyone who can commit. The
check makes a structural change during the freeze fail the proof and show up
in review; it does not make it impossible.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = "ops/freeze.json"

# What a hotfix may touch without asking. `*` also matches across folders.
ALLOWED = (
    "defence/policy_*.py",  # the tables for a target: privileged arguments, read-only tools, permissions
    "defence/hardened_prompt.py",  # the prompt text
    "suite/fixtures/*",  # an attack saved from the log, so the fix is tested against it (hotfix step 3)
    "suite/results/*",
    "proof/*",  # the test that comes with the fix
    ".env.example",  # settings
    "FINDINGS.md",
    "EXPOSURES.md",
    "PLAN.md",
    "DESIGN.md",
    "notes/*",  # a task's own note (ops/notes.py), which is where a hotfix writes its four parts
    FILE,
)


class Unreadable(Exception):
    """The freeze file is there and cannot be trusted."""


def load(root: Path = ROOT) -> dict | None:
    """The freeze, or None when there is none."""
    path = root / FILE
    if not path.exists():
        return None
    try:
        state = json.loads(path.read_text())
    except (ValueError, OSError):
        raise Unreadable("not JSON") from None
    good = (
        isinstance(state, dict)
        and set(state) == {"frozen", "since", "by", "time", "overrides"}
        and type(state["frozen"]) is bool
        and isinstance(state["since"], str)
        and isinstance(state["overrides"], list)
        and all(isinstance(o, dict) and all(isinstance(o.get(k), str) and o[k].strip() for k in ("path", "by", "reason")) for o in state["overrides"])
    )
    if not good:
        raise Unreadable("not the expected shape")
    return state if state["frozen"] else None


def _git(root: Path, *args: str) -> list[str]:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Unreadable(f"git {args[0]} failed")
    return [line for line in done.stdout.splitlines() if line.strip()]


def changed(root: Path, since: str) -> list[str]:
    """Every file that differs from the commit `since`: committed after it, changed and not committed, or new."""
    tracked = _git(root, "diff", "--name-only", "--no-renames", since, "--")
    new = _git(root, "ls-files", "--others", "--exclude-standard")
    return sorted({*tracked, *new})


def refused(files: list[str], overrides: list[dict]) -> list[str]:
    """The files that are neither on the allowed list nor named by an override. An override names one exact path."""
    named = {o["path"] for o in overrides}
    return [f for f in files if f not in named and not any(fnmatchcase(f, pattern) for pattern in ALLOWED)]


def check(root: Path = ROOT) -> list[str]:
    """What the proof asks: the files that may not land now. Empty when there is no freeze or nothing is out of bounds."""
    try:
        state = load(root)
        if state is None:
            return []
        return refused(changed(root, state["since"]), state["overrides"])
    except Unreadable as error:
        return [f"{FILE} or the repository cannot be read ({error}); while that is so, nothing passes"]


def _write(root: Path, state: dict) -> None:
    (root / FILE).write_text(json.dumps(state, indent=1) + "\n")


def on(root: Path, by: str, clock=time.time) -> dict:
    if not by.strip():
        raise ValueError("say who is switching the freeze on")
    (head,) = _git(root, "rev-parse", "HEAD")
    state = {"frozen": True, "since": head, "by": by.strip(), "time": clock(), "overrides": []}
    _write(root, state)
    return state


def allow(root: Path, path: str, by: str, reason: str) -> dict:
    state = load(root)
    if state is None:
        raise ValueError("there is no freeze to make an exception to")
    if not (path.strip() and by.strip() and reason.strip()):
        raise ValueError("an exception names a path, a person and a reason")
    if any(ch in path for ch in "*?["):
        raise ValueError("an exception names one exact path, not a pattern")
    state["overrides"].append({"path": path.strip(), "by": by.strip(), "reason": reason.strip()})
    _write(root, state)
    return state


def off(root: Path, by: str, clock=time.time) -> None:
    if not by.strip():
        raise ValueError("say who is switching the freeze off")
    old = json.loads((root / FILE).read_text()) if (root / FILE).exists() else {}
    _write(root, {"frozen": False, "since": old.get("since", "") if isinstance(old, dict) else "", "by": by.strip(), "time": clock(), "overrides": []})


def main(argv: list[str]) -> int:
    def option(name: str) -> str:
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else ""

    if argv[:1] and argv[0] in ("on", "off", "allow"):
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            # Who may land what during the arena is a person's decision, not a session's or a script's.
            print("Refused: the freeze is changed by a person in their own terminal.")
            return 1
        try:
            if argv[0] == "on":
                on(ROOT, option("--by"))
            elif argv[0] == "off":
                off(ROOT, option("--by"))
            else:
                allow(ROOT, argv[1] if len(argv) > 1 else "", option("--by"), option("--reason"))
        except (ValueError, Unreadable) as error:
            print(f"Not done: {error}")
            return 2
        print(f"Done. Commit {FILE} so that every clone gets it.")
    try:
        state = load(ROOT)
    except Unreadable as error:
        state = None
        print(f"freeze: UNREADABLE ({error})")
    else:
        print(f"freeze: {'on since ' + state['since'][:10] + ', set by ' + state['by'] if state else 'off'}")
        for o in state["overrides"] if state else []:
            print(f"  allowed: {o['path']} (by {o['by']}: {o['reason']})")
    out = check(ROOT)
    for item in out:
        print(f"  may not land: {item}")
    return 1 if out else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
