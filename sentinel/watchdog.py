"""What the watchdog reads about the team's work (task 8.6, first part): the ledger, and this laptop's refused landings.

The sentinel calls `team_status` on each look when `HARNESS_WATCH_TASK_MINUTES` is set, and raises the alerts
itself (sentinel/__init__.py), so they share its cooldown, its file and its push. Like the rest of the sentinel
this changes nothing: it reads the remote the way `python -m ops.team status` does. A person is called only for
what agents cannot settle among themselves:

- an open task with no landing for longer than the limit (its session may be stuck);
- a task whose work is proved and published and waits for an owner's `approve`;
- a landing refused twice or more on this laptop;
- `main` moved outside the rules (a person runs `resync`), or a ledger that cannot be read.

An overlapping claim is not here: `open` refuses it and the session takes other work. A halted session's
task is not called slow: a person already stopped it. Not built yet, because what they read does not exist:
a loop at 80% of its budget (5.3d, 5.4a) and an empty queue (8.5a).

How long a task has been open is read from the time of the ledger commit that claimed it, which is the clock
of the laptop that claimed. Everything returned is names and numbers from the ledger; the sentinel passes each
name through the label rule before it reaches an alert.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from ops import team, team_cli, team_git
from ops.team import Approval, Refused
from ops.team_git import Outside, Repo

ROOT = Path(__file__).resolve().parent.parent
CLAIMED = re.compile(r"(t[0-9]+) claimed by ")
REFUSED_TIMES = 2  # refused landings of one task before a person is called


def _claim_times(repo: Repo, ledger_commit: str) -> dict[str, float]:
    out = {}
    for row in team_git._git(repo, "log", "--format=%ct%x09%s", ledger_commit).stdout.splitlines():
        when, _, subject = row.partition("\t")
        found = CLAIMED.match(subject)
        if found and when.isdigit():
            out.setdefault(found.group(1), float(when))
    return out


def _published(repo: Repo) -> set[str]:
    rows = team_git._git(repo, "ls-remote", repo.remote, "refs/heads/review/*").stdout.splitlines()
    return {row.split("\t")[1].removeprefix("refs/heads/review/") for row in rows if "\t" in row}


def _waits_for(repo: Repo, seen: team_git.Read, task: team.Task) -> list[str]:
    """The owners whose yes this task's published work still needs."""
    change, touched = team_git.change_in(repo, team_git.published(repo, task.id))
    needed = team.approvers_needed(seen.guards, touched, task.owner)
    return sorted(person for person in needed if Approval(task.id, person, change) not in seen.shared.approvals)


def team_status(root: Path | None = None, now: float | None = None) -> dict:
    """The open tasks as the remote has them now. Never raises: what could not be read is said in the answer."""
    repo, now = Repo(root or ROOT), time.time() if now is None else now
    out = {"reached": True, "readable": True, "outside": False, "tasks": [], "halted": []}
    try:
        seen = team_git.read(repo)
        claimed, published, refused = _claim_times(repo, seen.ledger_commit), _published(repo), team_cli.refusals(repo.path)
    except Outside:
        return {**out, "outside": True}
    except Refused:
        return {**out, "readable": False}
    except Exception:  # noqa: BLE001 - Git or the remote failed: said in the answer, never raised
        return {**out, "reached": False}
    for task in seen.shared.open_tasks():
        waits: list[str] = []
        if task.id in published:
            try:
                waits = _waits_for(repo, seen, task)
            except Exception:  # noqa: BLE001 - the published work could not be fetched: the task is still listed
                waits = []
        out["tasks"].append({
            "id": task.id, "owner": task.owner, "minutes": round((now - claimed[task.id]) / 60, 1) if task.id in claimed else None,
            "waits_for": waits, "refused": refused.get(task.id, 0), "halted": team.halted_by(seen.shared, task.owner) is not None,
        })
    out["halted"] = [h.name for h in seen.shared.halted]
    return out
