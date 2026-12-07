"""The rules by which several agents share one repository (task 4.8a).

Four people, each with agents, work on one repo from their own laptops. This
module is the whole of what decides whether a claim or a landing is accepted.
It is pure: no Git, no files, no clock. `suite/team_model.py` runs these same
functions under every interleaving of several agents and checks the invariants
listed in DESIGN.md, "Working together". The Git layer (task 4.8b) calls them
too, and gets the compare-and-swap from one atomic push.

The words, kept close to the ones the team already uses:

    line      the ordered list of what landed. Only ever grows.
    position  one point on the line: an exact tree of files.
    task      one change by one owner, with a scope.
    scope     the paths a task may change. "ops/" is a folder and everything
              under it; "ops/team.py" is that one file.
    ledger    every task ever claimed and its status: open, landed, released.
    version   a number that goes up with every change to the line or ledger.

Every change to what is shared carries the version the caller last saw. If
it is not the current one, the change is refused and the caller looks again.
That one rule is what makes "check, then write" safe with several writers.

Not here: who approves a guarded path, and the proof itself. A `Proof` is
made by whoever ran `uv run pytest` and saw it pass on that exact tree.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace

OPEN, LANDED, RELEASED = "open", "landed", "released"

Tree = tuple[tuple[str, str], ...]  # (path, content id), sorted by path; a missing path is a missing file


class Refused(Exception):
    """A claim, landing or release that the rules do not accept. The message says why."""


class NeedsApproval(Refused):
    """The landing is in order except that it changes paths owned by other people, who have not approved this change."""

    def __init__(self, task_id: str, people: list[str]):
        self.task, self.people = task_id, tuple(people)
        super().__init__(f"{task_id} changes paths owned by {' and '.join(people)}, who must approve this exact change first")


@dataclass(frozen=True)
class Task:
    id: str
    owner: str
    scope: frozenset[str]
    status: str = OPEN


@dataclass(frozen=True)
class Position:
    tree: Tree
    task: str | None = None  # None for where the line starts
    owner: str | None = None


@dataclass(frozen=True)
class Approval:
    """A person's yes to one task's change. `change` is `change_of` what they looked at: a yes to
    one change is not a yes to another, so work altered after the approval needs a new one."""

    task: str
    by: str
    change: str


@dataclass(frozen=True)
class Shared:
    """What everyone shares: the line and the ledger, and the version of the pair."""

    line: tuple[Position, ...]
    tasks: tuple[Task, ...] = ()
    version: int = 0
    approvals: tuple[Approval, ...] = ()

    @property
    def head(self) -> int:
        return len(self.line) - 1

    def task(self, task_id: str) -> Task | None:
        return next((t for t in self.tasks if t.id == task_id), None)

    def open_tasks(self) -> tuple[Task, ...]:
        return tuple(t for t in self.tasks if t.status == OPEN)


@dataclass(frozen=True)
class Proof:
    """The proof passed on exactly this tree, laid out on this position of the line."""

    tree: Tree
    base: int


def start(tree: Tree) -> Shared:
    return Shared(line=(Position(tree=tree),))


# --- scopes


def entry_ok(entry: str) -> bool:
    """A scope entry is a repo path with `/` between parts; a trailing `/` makes it a folder.
    No patterns, nothing absolute, nothing that climbs out."""
    if not entry or entry.startswith("/") or "\\" in entry or "*" in entry or "?" in entry:
        return False
    parts = entry[:-1].split("/") if entry.endswith("/") else entry.split("/")
    return all(part and part not in (".", "..") and part == part.strip() for part in parts)


def covers(entry: str, path: str) -> bool:
    return path == entry or (entry.endswith("/") and path.startswith(entry))


def within(scope: frozenset[str], path: str) -> bool:
    return any(covers(entry, path) for entry in scope)


def entries_overlap(a: str, b: str) -> bool:
    """True when some path could be covered by both."""
    return a == b or (a.endswith("/") and b.startswith(a)) or (b.endswith("/") and a.startswith(b))


def overlap(a: frozenset[str], b: frozenset[str]) -> bool:
    return any(entries_overlap(x, y) for x in a for y in b)


# --- trees


def tree(files: dict[str, str]) -> Tree:
    return tuple(sorted(files.items()))


def changed(before: Tree, after: Tree) -> frozenset[str]:
    """Paths whose content differs, including files added and removed."""
    old, new = dict(before), dict(after)
    return frozenset(p for p in old.keys() | new.keys() if old.get(p) != new.get(p))


def change_of(before: Tree, after: Tree) -> str:
    """A fingerprint of a change: which paths, and what each holds afterwards. It does not depend on the
    rest of the tree, so the same work replayed on a newer head has the same fingerprint."""
    new = dict(after)
    rows = sorted((path, new.get(path)) for path in changed(before, after))
    return hashlib.sha256(repr(rows).encode()).hexdigest()


# --- who owns what

Guards = tuple[tuple[str, str], ...]  # (scope entry, the person who owns it)


def person_of(session: str) -> str:
    """`jessica-2` is a session of `jessica`."""
    head, _, tail = session.rpartition("-")
    return head if head and tail.isdigit() else session


def owner_of(guards: Guards, path: str) -> str | None:
    """The owner named by the most specific entry that covers the path, if any."""
    best = None
    for entry, person in guards:
        if covers(entry, path) and (best is None or len(entry) > len(best[0])):
            best = (entry, person)
    return best[1] if best else None


def approvers_needed(guards: Guards, touched: frozenset[str], session: str) -> frozenset[str]:
    """The owners of the touched paths, other than the person whose session is landing."""
    me = person_of(session)
    return frozenset(owner for path in touched if (owner := owner_of(guards, path)) and owner != me)


# --- the three changes an agent can make to what is shared, and the one a person can


def _fresh(shared: Shared, seen_version: int) -> None:
    if seen_version != shared.version:
        raise Refused(f"what is shared moved (you saw version {seen_version}, it is {shared.version}): look again")


def claim(shared: Shared, seen_version: int, owner: str, scope: frozenset[str]) -> Shared:
    """Open a task. Refused if any open task's scope overlaps this one.
    The whole scope is taken at once; there is no adding to it later, so nobody
    ever holds one path while waiting for another."""
    _fresh(shared, seen_version)
    if not owner:
        raise Refused("a task needs an owner")
    if not scope or not all(entry_ok(e) for e in scope):
        raise Refused("a scope is one or more repo paths; a folder ends in /")
    for other in shared.open_tasks():
        if overlap(other.scope, scope):
            raise Refused(f"{other.id} ({other.owner}) holds {sorted(other.scope)}, which overlaps")
    task = Task(id=f"t{shared.version + 1}", owner=owner, scope=frozenset(scope))
    return replace(shared, tasks=shared.tasks + (task,), version=shared.version + 1)


def land(shared: Shared, seen_version: int, task_id: str, owner: str, new: Tree, proof: Proof | None, guards: Guards = ()) -> Shared:
    """Make `new` the next position. Refused unless all of these hold:
    the caller saw the current version; the task is open and theirs; the proof
    passed on exactly this tree, laid out on the current head; the tree
    differs from the head only inside the task's scope, and does differ; and
    every other person who owns a path it changes has approved this exact change."""
    _fresh(shared, seen_version)
    task = shared.task(task_id)
    if task is None or task.status != OPEN:
        raise Refused(f"{task_id} is not open")
    if task.owner != owner:
        raise Refused(f"{task_id} belongs to {task.owner}")
    if proof is None or proof.tree != new:
        raise Refused("no proof of exactly this tree")
    if proof.base != shared.head:
        raise Refused(f"the work is laid out on position {proof.base} and the head is {shared.head}: replay it, prove again")
    touched = changed(shared.line[-1].tree, new)
    if not touched:
        raise Refused("nothing to land")
    outside = sorted(p for p in touched if not within(task.scope, p))
    if outside:
        raise Refused(f"outside the scope of {task_id}: {outside}")
    change = change_of(shared.line[-1].tree, new)
    missing = sorted(p for p in approvers_needed(guards, touched, owner) if Approval(task_id, p, change) not in shared.approvals)
    if missing:
        raise NeedsApproval(task_id, missing)
    return Shared(
        line=shared.line + (Position(tree=new, task=task_id, owner=owner),),
        tasks=_set_status(shared.tasks, task_id, LANDED),
        version=shared.version + 1,
        approvals=shared.approvals,
    )


def approve(shared: Shared, seen_version: int, task_id: str, by: str, change: str) -> Shared:
    """A person says yes to one change of one open task. Their own sessions' work needs no approval from them."""
    _fresh(shared, seen_version)
    task = shared.task(task_id)
    if task is None or task.status != OPEN:
        raise Refused(f"{task_id} is not open")
    if not by or not change:
        raise Refused("say who approves, and what")
    if person_of(task.owner) == by:
        raise Refused(f"{task_id} is {by}'s own: an approval comes from someone else")
    if Approval(task_id, by, change) in shared.approvals:
        raise Refused(f"{by} has already approved this change of {task_id}")
    return replace(shared, approvals=shared.approvals + (Approval(task_id, by, change),), version=shared.version + 1)


def release(shared: Shared, seen_version: int, task_id: str, owner: str) -> Shared:
    """Give a task up without landing it. Only its owner."""
    _fresh(shared, seen_version)
    task = shared.task(task_id)
    if task is None or task.status != OPEN:
        raise Refused(f"{task_id} is not open")
    if task.owner != owner:
        raise Refused(f"{task_id} belongs to {task.owner}")
    return replace(shared, tasks=_set_status(shared.tasks, task_id, RELEASED), version=shared.version + 1)


def take_over(shared: Shared, seen_version: int, task_id: str, by: str) -> Shared:
    """A person frees a task whose agent is gone or stuck. The task is released, not handed on:
    whoever wants the paths claims them afresh, so the old owner can never land under it."""
    _fresh(shared, seen_version)
    task = shared.task(task_id)
    if task is None or task.status != OPEN:
        raise Refused(f"{task_id} is not open")
    if not by:
        raise Refused("say who is taking it over")
    return replace(shared, tasks=_set_status(shared.tasks, task_id, RELEASED), version=shared.version + 1)


def replay(base: Tree, work: Tree, head: Tree) -> Tree:
    """The work moved onto a newer head: the head's files, with what the task changed since its base put back on top."""
    mine, out = dict(work), dict(head)
    for path in changed(base, work):
        if path in mine:
            out[path] = mine[path]
        else:
            out.pop(path, None)
    return tree(out)


def _set_status(tasks: tuple[Task, ...], task_id: str, status: str) -> tuple[Task, ...]:
    return tuple(replace(t, status=status) if t.id == task_id else t for t in tasks)


if __name__ == "__main__":  # `python -m ops.team ...` is the command; it lives in ops/team_cli.py so that this file stays rules only
    import sys

    from ops import team_cli

    raise SystemExit(team_cli.main(sys.argv[1:]))
