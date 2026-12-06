"""Session handover, run by Claude Code hooks (.claude/settings.json).

    python3 ops/handover.py start   at session start: put "Where we are" from PLAN.md into the session
    python3 ops/handover.py check   before compaction: warn the person if the handover may be stale

Prints the JSON that Claude Code hooks expect. Reads PLAN.md and git status
only; never the log, the corpora or .env. Always exits 0, so a problem here
never blocks a session.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADING = "## Where we are"


def where_we_are() -> str | None:
    text = (ROOT / "PLAN.md").read_text()
    match = re.search(rf"^{re.escape(HEADING)}[^\n]*\n(.*?)(?=^## )", text, re.S | re.M)
    return match.group(1).strip() if match else None


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=10).stdout.strip()


def problems() -> list[str]:
    """Reasons the files may not describe the current state."""
    out = []
    section = where_we_are()
    if section is None:
        return [f'PLAN.md has no "{HEADING}" section']
    changed = [line[3:] for line in git("status", "--porcelain").splitlines()]
    if changed:
        out.append(f"{len(changed)} file(s) changed but not committed")
    if git("rev-list", "--count", "@{u}..HEAD") not in ("", "0"):
        out.append("commits not pushed")
    # the handover section should have been touched no earlier than the last change to the code
    last_plan = git("log", "-1", "--format=%ct", "-L", f"/{HEADING}/,/^## Phase/:PLAN.md").splitlines()[:1]
    last_code = git("log", "-1", "--format=%ct", "--", "defence", "targets", "suite", "log", "ops", "attacks", "proof")
    if last_plan and last_code and int(last_plan[0]) < int(last_code):
        out.append('"Where we are" in PLAN.md is older than the last code commit')
    return out


def main(mode: str) -> None:
    if mode == "start":
        section = where_we_are()
        context = (
            f'From PLAN.md, "Where we are" (the handover from the previous session):\n\n{section}'
            if section
            else f'PLAN.md has no "{HEADING}" section; read PLAN.md in full.'
        )
        stale = problems()
        if stale:
            context += "\n\nNote: " + "; ".join(stale) + ". Check before relying on the above."
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}))
    elif mode == "check":
        stale = problems()
        if stale:
            print(json.dumps({"systemMessage": "Handover may be stale before compaction: " + "; ".join(stale) + "."}))


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "")
    except Exception:  # a hook must never get in the way
        pass
