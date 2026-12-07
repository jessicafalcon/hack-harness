"""Stops a session before it steps outside its task (task 4.8f). Run by a Claude Code hook (.claude/settings.json).

    python3 ops/team_hook.py        reads the hook's JSON on standard input; prints a refusal, or nothing

Before an edit: the file must be inside the scope of the task that the folder holds. An edit in
the main checkout, or in a task folder that holds no task, is refused, since nothing written there
can land. Files Git ignores, other repositories and anything outside the repo are left alone.

Before a shell command: `git push` from this repo is refused, and so is `git commit` in the main
checkout. Landing is `python -m ops.team land`; a push to `main` that goes round it stops every
claim and landing until a person runs `resync`.

This is a reminder with teeth, not the safeguard. The landing itself checks the scope
(`ops/team.py`), whatever a session managed to write. The shell check reads the command as text and
is easy to get past on purpose. Any error here lets the tool run: a broken hook must not stop work.
Standard library only, and no import beyond `ops/team.py`, so it runs with the system's Python.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ops import team  # noqa: E402

EDITS = ("Edit", "Write", "NotebookEdit")
PUSH = re.compile(r"(?:^|[\s;&|(])git\b[^;&|\n]*?(?<!\bstash)\spush\b")
COMMIT = re.compile(r"(?:^|[\s;&|(])git\b[^;&|\n]*\scommit\b")
ELSEWHERE = re.compile(r"(?:\bcd\s+|\s-C\s+)(\"[^\"]+\"|'[^']+'|\S+)")

HOW = "Open a task (uv run python -m ops.team open --as <session> --scope <paths>) and work in the folder it prints."
LAND = "Landing is `uv run python -m ops.team land -m \"...\"` in the task folder."


def _git(folder: Path, *args: str) -> str | None:
    out = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, timeout=5)
    return out.stdout.strip() if out.returncode == 0 else None


def _checkout(path: Path) -> tuple[Path, bool, dict | None] | None:
    """For a path: the top of its checkout, whether that is the main one, and the task it holds.
    None when the path is not in this repo or one of its task folders."""
    folder = path if path.is_dir() else path.parent
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    top, common = _git(folder, "rev-parse", "--show-toplevel"), _git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")
    ours = _git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not top or not common or not ours or Path(common).resolve() != Path(ours).resolve():
        return None
    is_main = Path(top).resolve() == Path(common).resolve().parent
    try:
        marker = json.loads((Path(_git(folder, "rev-parse", "--absolute-git-dir")) / "team.json").read_text())
    except (OSError, ValueError, TypeError):
        marker = None
    return Path(top).resolve(), is_main, marker if isinstance(marker, dict) and "task" in marker else None


def judge_edit(file_path: str, cwd: str) -> str | None:
    """Why this edit is refused, or None."""
    path = Path(file_path)
    path = (path if path.is_absolute() else Path(cwd) / path).resolve()
    found = _checkout(path)
    if found is None:
        return None
    top, is_main, marker = found
    relative = path.relative_to(top).as_posix()
    if _git(top, "check-ignore", "-q", "--", relative) is not None:
        return None
    if marker is None:
        where = "the main checkout" if is_main else "a task folder that holds no open task"
        return f"{relative} is in {where}, and nothing written there can land. {HOW}"
    scope = marker.get("scope")
    if not isinstance(scope, list):
        return f"The folder's note of its task is from an older version: run `uv run python -m ops.team resume --as {marker.get('owner', '<session>')}` once."
    if not team.within(frozenset(scope), relative):
        return (
            f"{relative} is outside the scope of {marker['task']} ({' '.join(sorted(scope))}). A landing with it would be refused. "
            "If the task needs it: release, and open again with the wider scope."
        )
    return None


def judge_shell(command: str, cwd: str) -> str | None:
    """Why this shell command is refused, or None."""
    pushes, commits = PUSH.search(command), COMMIT.search(command)
    if not pushes and not commits:
        return None
    place = Path(cwd)
    moved = ELSEWHERE.search(command)
    if moved:
        named = Path(moved.group(1).strip("\"'")).expanduser()
        place = named if named.is_absolute() else place / named
    found = _checkout(place)
    if found is None:
        return None
    top, is_main, marker = found
    if pushes:
        return f"A push from this repo goes round the team rules, and one to main stops every claim and landing until a person runs resync. {LAND}"
    if is_main:
        return f"A commit in the main checkout cannot land. {HOW} {LAND}"
    return None


def main() -> None:
    event = json.loads(sys.stdin.read() or "{}")
    tool, given, cwd = event.get("tool_name", ""), event.get("tool_input") or {}, event.get("cwd") or str(Path.cwd())
    reason = None
    if tool in EDITS:
        target = given.get("file_path") or given.get("notebook_path")
        reason = judge_edit(target, cwd) if target else None
    elif tool == "Bash":
        reason = judge_shell(given.get("command") or "", cwd)
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # a hook must never get in the way
        pass
