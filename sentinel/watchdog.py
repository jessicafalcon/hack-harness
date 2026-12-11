"""What the watchdog reads about the team's work (task 8.6, first part): the ledger, and this laptop's refused landings.

The sentinel calls `team_status` on each look when `HARNESS_WATCH_TASK_MINUTES` is set, and raises the alerts
itself (sentinel/__init__.py), so they share its cooldown, its file and its push. Like the rest of the sentinel
this changes nothing: it reads the remote the way `python -m ops.team status` does. A person is called only for
what agents cannot settle among themselves:

- an open task with no landing for longer than the limit (its session may be stuck);
- a task whose work is proved and published and waits for an owner's `approve`;
- a landing refused twice or more on this laptop;
- `main` moved outside the rules (a person runs `resync`), or a ledger that cannot be read;
- a queue with nothing ready and nothing being worked on, or a queue file that breaks its rules (task 8.6b):
  a dispatcher then starts nothing, and only a person or code adding an entry, or a person lifting a wait, changes that.

An overlapping claim is not here: `open` refuses it and the session takes other work. A halted session's
task is not called slow: a person already stopped it.

A loop at 80% of its budget (task 8.6b, second half; A7) is read here too and needs no ledger, so the sentinel
asks for it on every look, whether or not the watchdog's setting is set: `budget_status` reads the attack
side's budget file (`attacks/budget.py`: the attack writer and the fan-out) without its lock and makes no file,
and `budget_levels` says which loops are at 80% or more and which are used up, for that file and for the
sentinel's own reproductions (`HARNESS_SENTINEL_REPRO_USD` per cooldown). A loop with no budget set is refused
everything and is not called: that is its state until a person gives it one.

What the dispatcher gave up on (t249): the dispatcher keeps, per entry, how many tries ended without a landing
(`team_dispatch.json` in the Git folder the clone's checkouts share), and after `ops.dispatch.TRIES` it leaves the
entry for a person and says so only in its own terminal. `left_for_a_person` reads that file, and the sentinel
says each such entry once. The gathering the dispatcher starts by itself is one of them, under the id `gather`:
it is in no queue file, so before t249 nothing here knew it. Two things follow for the count of the queue: an
entry the dispatcher will not start again is not "ready", and an open task that holds one of the shared files (a
gathering, whoever started it) is work going on, so the queue is not called empty while it runs. The file is this
laptop's: a dispatcher on another laptop is not seen.

The queue is read from this checkout (`ops/queue.json`, and the files that say an entry is done), so a checkout
behind `main` can call the queue empty or not empty wrongly; a dispatcher on the same laptop pulls every round. A
checkout with no queue file says nothing about a queue.

How long a task has been open is read from the time of the ledger commit that claimed it, which is the clock
of the laptop that claimed. Everything returned is names and numbers from the ledger; the sentinel passes each
name through the label rule before it reaches an alert.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from ops import queue, team, team_cli, team_git
from ops.team import Approval, Refused
from ops.team_git import Outside, Repo

ROOT = Path(__file__).resolve().parent.parent
CLAIMED = re.compile(r"(t[0-9]+) claimed by ")
REFUSED_TIMES = 2  # refused landings of one task before a person is called


WARN_AT = 0.8  # the share of a budget at which a person is called (A7); attacks/budget.py holds the same number
UNITS = ("attempts", "tokens", "usd")
REPRODUCTION = "reproduction"  # the sentinel's own loop, beside those of attacks/budget.py


def budget_status() -> dict:
    """The attack side's budget per loop, as `attacks.budget.peek` gives it. Never raises and writes nothing:
    a setting that is badly written is `{"readable": False, "badly_set": True}`, since the loops themselves then refuse."""
    try:
        from attacks import budget

        return budget.peek(budget.Settings.from_env())
    except ValueError:
        return {"readable": False, "badly_set": True, "loops": {}}
    except Exception:  # noqa: BLE001 - said in the answer
        return {"readable": False, "loops": {}}


def _amounts(caps, used) -> str:
    """`50 of 200 attempts, $4.50 of $5.00`: numbers and fixed words only. '' if anything is not a number."""
    parts = []
    for unit in UNITS:
        if unit in caps:
            cap, have = caps[unit], used.get(unit)
            if any(type(v) not in (int, float) or not 0 <= v <= 10**12 for v in (cap, have)) or not cap:
                return ""
            parts.append(f"${have:.2f} of ${cap:.2f}" if unit == "usd" else f"{int(have):,} of {int(cap):,} {unit}")
    return ", ".join(parts)


def budget_levels(status, reproduction: tuple[float, float] | None = None) -> list[dict]:
    """Each loop that has a budget and is at 80% of it or more: {"loop", "percent", "what", "used_up"}.

    `status` is what `budget_status` gave, and is trusted for nothing: a loop is left out unless its numbers are numbers.
    `reproduction` is (dollars spent in this cooldown, dollars allowed per cooldown) for the sentinel's own loop."""
    out = []
    loops = status.get("loops") if isinstance(status, dict) and status.get("readable") is True else None
    for loop, s in (loops.items() if isinstance(loops, dict) else ()):
        if not isinstance(loop, str) or not isinstance(s, dict) or not s.get("set") or not isinstance(s.get("caps"), dict) or not isinstance(s.get("used"), dict):
            continue
        what = _amounts(s["caps"], s["used"])
        if not what:
            continue
        share = max(s["used"][unit] / s["caps"][unit] for unit in UNITS if unit in s["caps"])
        if share >= WARN_AT:
            out.append({"loop": loop, "percent": int(share * 100), "what": what, "used_up": share >= 1})
    if reproduction is not None:
        spent, allowed = reproduction
        if allowed > 0 and spent / allowed >= WARN_AT:
            out.append({"loop": REPRODUCTION, "percent": int(spent / allowed * 100), "what": f"${spent:.2f} of ${allowed:.2f} in this cooldown", "used_up": spent >= allowed})
    return out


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


def left_for_a_person(root: Path) -> dict[str, int]:
    """Entry id -> failed tries, for each entry the dispatcher on this laptop will not start again. {} if it keeps no such
    file here or the file cannot be read. Reads one small file; starts no dispatcher and changes nothing."""
    from ops import dispatch

    try:
        common = Path(team_cli._git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip())
        data = json.loads((common / dispatch.TRIED).read_text())
    except Exception:  # noqa: BLE001 - no file, not a repository, not JSON: nothing is known to be left
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and type(v) is int and dispatch.TRIES <= v < 10**6}


RUN_STALE = 600  # seconds since the dispatcher last wrote its count before it is read as not running


def dispatch_run(root: Path, now: float | None = None) -> dict | None:
    """{"started", "allowed"} for the dispatcher running on this laptop with a number of sessions set (HARNESS_DISPATCH_SESSIONS),
    from the file it writes each round. None when there is no such file, it cannot be read, no number is set, or it was last
    written more than RUN_STALE seconds ago: a run that has ended calls nobody. Reads one small file and changes nothing."""
    from ops import dispatch

    try:
        common = Path(team_cli._git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip())
        data = json.loads((common / dispatch.RUN).read_text())
        started, allowed, at = data["started"], data["allowed"], data["at"]
    except Exception:  # noqa: BLE001 - no file, not a repository, not JSON, not the three fields
        return None
    if type(started) is not int or type(allowed) is not int or type(at) not in (int, float) or not 0 <= started < 10**6 or not 1 <= allowed <= 500:
        return None
    if not 0 <= (time.time() if now is None else now) - at <= RUN_STALE:
        return None
    return {"started": started, "allowed": allowed}


def gathering_open(open_tasks) -> bool:
    """Does an open task hold one of the shared files: a gathering, a person's or the dispatcher's."""
    from ops import dispatch

    return any(team.overlap(task.scope, frozenset(dispatch.GATHER_SCOPE)) for task in open_tasks)


def queue_status(root: Path, open_tasks, left: dict[str, int] | None = None) -> dict | None:
    """How many entries of the queue are ready, held, waiting (for a person, a date or another entry) and done, and how many
    would be ready but for the dispatcher having given up on them (`left`). None if this checkout has no queue file.
    Never raises: a file that breaks its rules is said in the answer."""
    if not (root / queue.FILE).is_file():
        return None
    try:
        rows = queue.states(queue.load(root / queue.FILE), root, tuple(open_tasks))
    except Exception:  # noqa: BLE001 - queue.Bad, or a file that cannot be read
        return {"readable": False}
    given_up = sum(state == queue.READY and entry.id in (left or {}) for entry, state, _ in rows)
    count = lambda *kinds: sum(state in kinds for _, state, _ in rows)  # noqa: E731
    return {"readable": True, "ready": count(queue.READY) - given_up, "left": given_up, "held": count(queue.HELD),
            "waiting": count(queue.WAITS, queue.AFTER), "done": count(queue.DONE)}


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
    left = left_for_a_person(repo.path)
    out["left"] = [{"entry": entry, "tries": tries} for entry, tries in sorted(left.items())]
    out["gathering"] = gathering_open(seen.shared.open_tasks())
    out["run"] = dispatch_run(repo.path, now)
    found = queue_status(repo.path, seen.shared.open_tasks(), left)
    if found is not None:
        out["queue"] = found
    return out
