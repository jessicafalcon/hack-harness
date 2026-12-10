"""Stops a session before it steps outside its task (task 4.8f). Run by a Claude Code hook (.claude/settings.json).

    python3 ops/team_hook.py                    reads the hook's JSON on standard input; prints a refusal, or nothing
    python3 ops/team_hook.py --refresh <folder>  asks the remote who is halted and notes it; started by the hook itself

Before an edit: the file must be inside the scope of the task that the folder holds. An edit in
the main checkout, or in a task folder that holds no task, is refused, since nothing written there
can land. Files Git ignores, other repositories and anything outside the repo are left alone.

Before a shell command: `git push` from this repo is refused, and so is `git commit` in the main
checkout. Landing is `python -m ops.team land`; a push to `main` that goes round it stops every
claim and landing until a person runs `resync`.

Before either (task 8.7): if a person has halted the session (`python -m ops.team halt`), every edit
in the repo and every shell command run in it is refused. The hook does not ask the remote while a
tool waits. It reads a note of who is halted, kept in the Git folder that all checkouts of this clone
share; when the note is older than `FRESH` seconds it starts a second process that asks the remote
and rewrites the note, and judges this call by the note as it is. So a halt set on another laptop
bites at the first tool call after the next look: at most `FRESH` seconds plus one fetch plus one
call. Which session is calling: `HARNESS_TEAM_NAME` if set, and the owner of the task folder the
call is in. A call in the main checkout by a session that has no name is stopped only by a halt of
`all`. A note that is missing or cannot be read stops nothing; a note that says halted keeps saying
so while the remote cannot be reached.

This is a reminder with teeth, not the safeguard. The landing itself checks the scope and the
halt (`ops/team.py`), whatever a session managed to write. The shell check reads the command as text and
is easy to get past on purpose. Any error here lets the tool run: a broken hook must not stop work.
Standard library only, and no import beyond `ops/team.py` (and, in the second process only,
`ops/team_git.py`, which is standard library too), so it runs with the system's Python.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ops import team  # noqa: E402

EDITS = ("Edit", "Write", "NotebookEdit")
PUSH = re.compile(r"(?:^|[\s;&|(])git\b[^;&|\n]*?(?<!\bstash)\spush\b")
COMMIT = re.compile(r"(?:^|[\s;&|(])git\b[^;&|\n]*\scommit\b")
ELSEWHERE = re.compile(r"(?:\bcd\s+|\s-C\s+)(\"[^\"]+\"|'[^']+'|\S+)")

NOTE = "team_halt.json"  # who is halted, as last heard from the remote; in the Git folder every checkout of this clone shares
FRESH = 15  # seconds a look at the remote is good for
NAMED = re.compile(r"[A-Za-z0-9-]{1,40}")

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


# --- halted by a person


def _note(root: Path) -> Path | None:
    common = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / NOTE if common else None


def _read_note(note: Path) -> dict:
    try:
        data = json.loads(note.read_text())
        halted = [h for h in data["halted"] if NAMED.fullmatch(h["name"]) and NAMED.fullmatch(h["by"])]
        return {"halted": halted, "checked": float(data.get("checked", 0)), "tried": float(data.get("tried", 0))}
    except (OSError, ValueError, KeyError, TypeError):
        return {"halted": [], "checked": 0.0, "tried": 0.0}


def _write_note(note: Path, data: dict) -> None:
    tmp = note.with_name(f"{note.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, note)


def refresh(root: Path) -> list[dict]:
    """Ask the remote for the ledger and note who is halted. Run in a process of its own, never while a tool waits.
    If the remote or the ledger cannot be read the note stays as it was."""
    from ops import team_git  # here and not above: a call that is only judged never loads it

    repo, note = team_git.Repo(Path(root)), _note(Path(root))
    ref = f"refs/remotes/{repo.remote}/{repo.ledger}"
    team_git._git(repo, "fetch", "--quiet", "--no-tags", repo.remote, f"+refs/heads/{repo.ledger}:{ref}")
    halted = team_git._ledger(repo, ref).get("halted", [])
    now = time.time()
    _write_note(note, {"halted": halted, "checked": now, "tried": now})
    return halted


def _ask(root: Path) -> None:
    """Start the look at the remote and return at once."""
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--refresh", str(root)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=str(root),
    )


def judge_halt(places: list[Path], now: float | None = None) -> str | None:
    """Why a call that touches these places is refused because a person halted the session, or None.
    A place is a file to edit or the folder a command runs in."""
    found = [c for c in (_checkout(place) for place in places) if c is not None]
    if not found:
        return None  # nothing of this repo is touched
    note = _note(ROOT)
    if note is None:
        return None
    now, known = time.time() if now is None else now, _read_note(note)
    if now - max(known["checked"], known["tried"]) > FRESH:
        try:
            _write_note(note, {**known, "tried": now})  # one look per FRESH seconds, however many calls come
            _ask(ROOT)
        except OSError:
            pass
    names = {marker["owner"] for _, _, marker in found if marker and isinstance(marker.get("owner"), str)}
    names |= {os.environ["HARNESS_TEAM_NAME"]} if os.environ.get("HARNESS_TEAM_NAME") else set()
    shared = team.Shared(line=(), halted=tuple(team.Halt(h["name"], h["by"]) for h in known["halted"]))
    for name in sorted(names) or [""]:
        stop = team.halted_by(shared, name)
        if stop is not None:
            whom = "every session" if stop.name == team.ALL else stop.name
            return (
                f"Halted: {stop.by} has halted {whom}, so this session does nothing more in this repo. Stop now. Tell the person what you "
                "were doing and what is unfinished, and wait. Only a person lifts a halt, in their own terminal "
                f"(`uv run python -m ops.team unhalt {stop.name} --by <name>`). Do not look for a way round it."
            )
    return None


def _places(tool: str, given: dict, cwd: str) -> list[Path]:
    if tool in EDITS:
        target = given.get("file_path") or given.get("notebook_path")
        path = Path(target) if target else None
        return [(path if path.is_absolute() else Path(cwd) / path).resolve()] if path else []
    if tool == "Bash":
        places, moved = [Path(cwd)], ELSEWHERE.search(given.get("command") or "")
        if moved:
            named = Path(moved.group(1).strip("\"'")).expanduser()
            places.append(named if named.is_absolute() else Path(cwd) / named)
        return places
    return []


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
    try:
        reason = judge_halt(_places(tool, given, cwd))
    except Exception:  # the halt check failing must not switch the scope check off
        reason = None
    if not reason and tool in EDITS:
        target = given.get("file_path") or given.get("notebook_path")
        reason = judge_edit(target, cwd) if target else None
    elif not reason and tool == "Bash":
        reason = judge_shell(given.get("command") or "", cwd)
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["--refresh"]:
            refresh(Path(sys.argv[2]))
        else:
            main()
    except Exception:  # a hook must never get in the way
        pass
