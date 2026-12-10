"""The queue: the tasks a dispatcher may start without a person, as code reads them (task 8.5a).

`PLAN.md` is the list people read. `ops/queue.json` holds the same tasks, cut to
one session each, with what code needs to pick one:

    id      the task's number in PLAN.md (`5.5a`)
    title   one line, for a person reading the table and for the session's brief
    scope   the paths the task will change, as `ops.team open --scope` takes them
            (the session's own notes folder is added when it is opened)
    after   ids that must be done first
    waits   empty, or one line saying which person, decision or fact it waits for
    done    repo paths; the entry is done when every one of them is on main

Nothing is marked done, taken or failed in the file. What an entry is now is
worked out each time, from the checkout and the team ledger:

    done    every path under `done` exists in this checkout (pull first)
    waits   its `waits` line is not empty
    after   an entry it comes after is not done
    held    an open task on the ledger holds a path that overlaps its scope:
            someone is on it, or on something in its way
    ready   none of the above: a dispatcher may open it

So two tasks never both write the queue to say what they did, which would make
every task take turns again (F53). An entry is added or changed by a landing
whose scope is the queue file, by a person or by code (A5, confirmed by Jessica
2026-12-10); a session only proposes one in its note.

    uv run python -m ops.queue             the table: each entry and what it is now (one read of the ledger)
    uv run python -m ops.queue --offline   the same without the ledger: `held` is not known
    uv run python -m ops.queue done <id>   exit 0 if that entry is done, 1 if not, 2 if there is no such entry

"Done" here means the files are on main, where nothing lands without the proof.
It does not mean the task did all that PLAN.md asks: the proof and the task's
note say that.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from ops import team

ROOT = Path(__file__).resolve().parent.parent
FILE = "ops/queue.json"
ID = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}[a-z]?")
DONE, WAITS, AFTER, HELD, READY = "done", "waits", "after", "held", "ready"
LINE = 200  # characters a title or a waits line may have


class Bad(ValueError):
    """The queue file does not follow the rules. The message says which entry and why."""


@dataclass(frozen=True)
class Entry:
    id: str
    title: str
    scope: tuple[str, ...]
    after: tuple[str, ...]
    waits: str
    done: tuple[str, ...]


def _line(value, what: str, where: str, empty_ok: bool = False) -> str:
    if not isinstance(value, str) or "\n" in value or len(value) > LINE or not value.isprintable() or (not value.strip() and not empty_ok):
        raise Bad(f"{where}: {what} must be one line of at most {LINE} characters" + ("" if empty_ok else ", not empty"))
    return value.strip()


def _paths(value, what: str, where: str, folders: bool) -> tuple[str, ...]:
    ok = isinstance(value, list) and value and all(isinstance(p, str) and team.entry_ok(p) and (folders or not p.endswith("/")) for p in value)
    if not ok:
        raise Bad(f"{where}: {what} must be one or more repo paths" + ("; a folder ends in /" if folders else ", each a file"))
    return tuple(value)


def load(path: Path | None = None) -> list[Entry]:
    """Every entry, in the file's order, or `Bad` with the first thing wrong."""
    path = path or ROOT / FILE
    try:
        rows = json.loads(path.read_text())["entries"]
        assert isinstance(rows, list)
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        raise Bad("the queue file cannot be read: it must be JSON with a list under \"entries\"") from None
    out: list[Entry] = []
    for n, row in enumerate(rows, 1):
        where = f"entry {n}"
        if not isinstance(row, dict) or set(row) != {"id", "title", "scope", "after", "waits", "done"}:
            raise Bad(f"{where}: an entry has exactly id, title, scope, after, waits and done")
        if not isinstance(row["id"], str) or not ID.fullmatch(row["id"]):
            raise Bad(f"{where}: the id is a task number of PLAN.md, such as 5.5a")
        where = f"entry {n} ({row['id']})"
        if any(e.id == row["id"] for e in out):
            raise Bad(f"{where}: this id is in the queue twice")
        after = row["after"]
        if not isinstance(after, list) or not all(isinstance(a, str) and ID.fullmatch(a) for a in after) or row["id"] in after:
            raise Bad(f"{where}: after is a list of other entries' ids")
        out.append(Entry(row["id"], _line(row["title"], "the title", where), _paths(row["scope"], "the scope", where, folders=True),
                         tuple(after), _line(row["waits"], "waits", where, empty_ok=True), _paths(row["done"], "done", where, folders=False)))
    ids = {e.id for e in out}
    for entry in out:
        missing = sorted(set(entry.after) - ids)
        if missing:
            raise Bad(f"entry {entry.id}: comes after {', '.join(missing)}, which is not in the queue")
        outside = [p for p in entry.done if not team.within(frozenset(entry.scope), p)]
        if outside:
            raise Bad(f"entry {entry.id}: {outside[0]} is under done and outside the entry's own scope, so its task could never make it")
    by_id = {e.id: e for e in out}

    def reaches(start: str, goal: str, seen: frozenset = frozenset()) -> bool:
        return any(a == goal or (a not in seen and reaches(a, goal, seen | {a})) for a in by_id[start].after)

    for entry in out:
        if reaches(entry.id, entry.id):
            raise Bad(f"entry {entry.id}: it comes after itself, by way of other entries")
    return out


def is_done(entry: Entry, root: Path | None = None) -> bool:
    root = root or ROOT
    return all((root / path).is_file() for path in entry.done)


def states(entries: list[Entry], root: Path | None = None, open_tasks: tuple[team.Task, ...] | None = None) -> list[tuple[Entry, str, str]]:
    """For each entry: what it is now, and the detail a person needs (who holds it, what it comes after).
    `open_tasks` is the ledger's open tasks; None means the ledger was not read and nothing is called held."""
    done = {e.id for e in entries if is_done(e, root)}
    out = []
    for entry in entries:
        if entry.id in done:
            out.append((entry, DONE, ""))
        elif entry.waits:
            out.append((entry, WAITS, entry.waits))
        elif not set(entry.after) <= done:
            out.append((entry, AFTER, ", ".join(a for a in entry.after if a not in done)))
        else:
            holder = next((t for t in open_tasks or () if team.overlap(t.scope, frozenset(entry.scope))), None)
            out.append((entry, HELD, f"{holder.id} {holder.owner}") if holder else (entry, READY, ""))
    return out


def ready(entries: list[Entry], root: Path | None = None, open_tasks: tuple[team.Task, ...] | None = None) -> list[Entry]:
    """What a dispatcher may open now, in the file's order."""
    return [entry for entry, state, _ in states(entries, root, open_tasks) if state == READY]


def table(rows: list[tuple[Entry, str, str]], ledger_read: bool) -> str:
    counts = {state: sum(s == state for _, s, _ in rows) for state in (READY, HELD, AFTER, WAITS, DONE)}
    out = [", ".join(f"{count} {state}" for state, count in counts.items()) + ("" if ledger_read else " (the ledger was not read: held is not known)")]
    for entry, state, detail in rows:
        out.append(f"{entry.id:<6} {state:<6} {entry.title[:90]}" + (f"  [{detail[:120]}]" if detail else ""))
    return "\n".join(out)


def main(argv: list[str], root: Path | None = None) -> int:
    root = root or ROOT
    try:
        entries = load(root / FILE)
    except Bad as bad:
        print(f"Refused: {bad}")
        return 2
    if argv[:1] == ["done"] and len(argv) == 2:
        entry = next((e for e in entries if e.id == argv[1]), None)
        if entry is None:
            print(f"no entry {argv[1][:20]!r} in the queue")
            return 2
        print(f"{entry.id} is {'done' if is_done(entry, root) else 'not done'}: " + ", ".join(f"{p} {'is' if (root / p).is_file() else 'is not'} there" for p in entry.done))
        return 0 if is_done(entry, root) else 1
    if argv not in ([], ["--offline"]):
        print("usage: python -m ops.queue [--offline | done <id>]")
        return 2
    open_tasks = None
    if not argv:
        from ops import team_git

        try:
            open_tasks = team_git.read(team_git.Repo(root)).shared.open_tasks()
        except (team.Refused, RuntimeError) as error:
            print(f"The ledger was not read ({type(error).__name__}).")
    print(table(states(entries, root, open_tasks), open_tasks is not None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
