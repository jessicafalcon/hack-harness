"""The team rules carried by Git (task 4.8b).

`ops/team.py` decides. This module reads what is shared out of a Git remote,
asks those rules, and writes the answer back with one push. No server of
ours: the remote is the only shared thing.

    the line     the branch `main` on the remote
    the ledger   the file `ledger.json` on the branch `team`: the version,
                 the commit of `main` it belongs to, every task, and
                 who is halted

Every change is one new commit on the ledger branch whose parent is the
ledger commit the sender read. A landing also moves `main` to a commit whose
parent is the `main` the sender read. Both go in a single `git push --atomic`
with no force: the remote takes both or neither, and refuses if either branch
is no longer where the sender saw it. That refusal is the version check of
`ops/team.py`, done by the remote, so two senders can never both win.

Nothing here touches the working folder or the index of the clone it runs
in. Each step is split in two so the proof can put another sender's push in
between: `prepare_*` reads and decides, `send` pushes.

Not here (task 4.8c): the command an agent types, a folder per task, and
running the proof. `prepare_land` is given a function that says whether the
proof passed on a commit.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ops import team
from ops.team import Approval, Halt, Position, Proof, Refused, Shared, Task

FILE = "ledger.json"
OWNERS = "ops/team_owners.json"  # who owns which paths; read from the head of the line, never from the work being landed
TRIES = 8  # how often a claim or release looks again when someone else got in first


@dataclass(frozen=True)
class Repo:
    path: Path
    remote: str = "origin"
    line: str = "main"
    ledger: str = "team"


@dataclass(frozen=True)
class Read:
    """What was on the remote when we looked."""

    shared: Shared
    line_commit: str
    ledger_commit: str
    outside: tuple[dict, ...]  # commits that reached the line without the rules, each recorded by a person
    guards: team.Guards = ()  # (path, owner), from OWNERS at the head of the line


@dataclass(frozen=True)
class Plan:
    """A change that has been decided and not yet sent."""

    after: Shared
    ledger_commit: str
    line_commit: str | None = None  # set for a landing

    @property
    def task(self) -> Task:
        return self.after.tasks[-1]


class Stale(Refused):
    """Someone else changed what is shared first. Look again."""


class Outside(Refused):
    """The line is not where the ledger says: something reached it without the rules."""


# --- git


NETWORK = ("ls-remote", "fetch", "push")


def _login() -> list[str]:
    """Where a call to the remote gets its login. The GitHub CLI's stored login is asked first, when the
    CLI is there, and the usual helper only after it: on macOS the usual helper is the keychain, which
    asks the person for a password on every call a script makes, or fails when nobody answers.
    Passed for the one command; the Git configuration is not changed."""
    if not shutil.which("gh"):
        return []
    usual = subprocess.run(["git", "config", "--get-all", "credential.helper"], capture_output=True, text=True).stdout.split("\n")
    out = ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]
    for helper in usual:
        if helper.strip() and "gh auth" not in helper:
            out += ["-c", f"credential.helper={helper.strip()}"]
    return out


def _git(repo: Repo, *args: str, stdin: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    login = _login() if args[0] in NETWORK else []
    out = subprocess.run(["git", "-C", str(repo.path), *login, *args], input=stdin, capture_output=True, text=True, env=env, timeout=120)
    if check and out.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {out.stderr.strip()[:300]}")
    return out


def _tips(repo: Repo) -> dict[str, str]:
    """The remote's own answer for where the two branches are, asked now."""
    out = _git(repo, "ls-remote", "--heads", repo.remote, repo.line, repo.ledger).stdout
    tips = {}
    for row in out.splitlines():
        commit, ref = row.split("\t")
        tips[ref.removeprefix("refs/heads/")] = commit
    return tips


def _fetch(repo: Repo, *commits: str) -> None:
    missing = [c for c in commits if _git(repo, "cat-file", "-e", f"{c}^{{commit}}", check=False).returncode != 0]
    if missing:
        _git(repo, "fetch", "--quiet", "--no-tags", repo.remote, repo.line, repo.ledger)


def tree_of(repo: Repo, commit: str) -> team.Tree:
    """Every file of a commit with its mode and content id, so a changed mode counts as a change."""
    out = _git(repo, "ls-tree", "-r", "-z", commit).stdout
    files = {}
    for row in out.split("\0"):
        if row:
            meta, path = row.split("\t", 1)
            mode, _, blob = meta.split(" ")
            files[path] = f"{mode} {blob}"
    return team.tree(files)


def _ledger(repo: Repo, commit: str) -> dict:
    """The ledger file of one ledger commit. Anything unexpected in it refuses everything."""
    try:
        data = json.loads(_git(repo, "show", f"{commit}:{FILE}").stdout)
        assert isinstance(data["version"], int) and isinstance(data["positions"], int) and isinstance(data["head"], str)
        for t in data["tasks"]:
            assert t["status"] in (team.OPEN, team.LANDED, team.RELEASED)
            assert isinstance(t["id"], str) and isinstance(t["owner"], str) and all(isinstance(e, str) for e in t["scope"])
        assert isinstance(data.get("outside", []), list)
        for a in data.get("approvals", []):
            assert all(isinstance(a[key], str) and a[key] for key in ("task", "by", "change"))
        for h in data.get("halted", []):
            assert team.plain(h["name"]) and team.plain(h["by"])  # shown to sessions and people: names only
    except (RuntimeError, ValueError, KeyError, TypeError, AssertionError) as error:
        raise Refused(f"the ledger cannot be read ({type(error).__name__}): a person must look before anything lands") from None
    return data


def _look(repo: Repo) -> tuple[dict, str, str]:
    tips = _tips(repo)
    if repo.line not in tips:
        raise Refused(f"the remote has no branch {repo.line}")
    if repo.ledger not in tips:
        raise Refused(f"the remote has no ledger branch {repo.ledger}: a person runs init once")
    _fetch(repo, tips[repo.line], tips[repo.ledger])
    return _ledger(repo, tips[repo.ledger]), tips[repo.line], tips[repo.ledger]


def read(repo: Repo) -> Read:
    data, line_commit, ledger_commit = _look(repo)
    if data["head"] != line_commit:
        raise Outside(
            f"{repo.line} is at {line_commit[:10]} and the ledger says {data['head'][:10]}: "
            "a commit reached the line without the rules. A person runs resync after looking at it"
        )
    tasks = tuple(Task(t["id"], t["owner"], frozenset(t["scope"]), t["status"]) for t in data["tasks"])
    line = (Position(tree=()),) * data["positions"] + (Position(tree=tree_of(repo, line_commit)),)
    approvals = tuple(Approval(a["task"], a["by"], a["change"]) for a in data.get("approvals", []))
    halted = tuple(Halt(h["name"], h["by"]) for h in data.get("halted", []))
    shared = Shared(line=line, tasks=tasks, version=data["version"], approvals=approvals, halted=halted)
    return Read(shared, line_commit, ledger_commit, tuple(data.get("outside", [])), guards_at(repo, line_commit))


def guards_at(repo: Repo, commit: str) -> team.Guards:
    """Who owns what, as the given commit says. No file means nobody owns anything; a file that
    cannot be read refuses everything, so that damaging it does not switch approvals off."""
    out = _git(repo, "show", f"{commit}:{OWNERS}", check=False)
    if out.returncode != 0:
        return ()
    try:
        owners = json.loads(out.stdout)["owners"]
        assert all(team.entry_ok(entry) and isinstance(person, str) and person for entry, person in owners.items())
    except (ValueError, KeyError, TypeError, AttributeError, AssertionError):
        raise Refused(f"{OWNERS} cannot be read: a person must look before anything lands") from None
    return tuple(sorted(owners.items()))


def _commit_ledger(repo: Repo, data: dict, parent: str | None, who: str, message: str) -> str:
    """A new ledger commit, made without touching the folder or the index."""
    text = json.dumps(data, indent=1, sort_keys=True) + "\n"
    blob = _git(repo, "hash-object", "-w", "--stdin", stdin=text).stdout.strip()
    tree = _git(repo, "mktree", stdin=f"100644 blob {blob}\t{FILE}\n").stdout.strip()
    name = "".join(ch for ch in who if ch.isalnum() or ch in "-_.") or "someone"
    identity = ["-c", f"user.name={name}", "-c", f"user.email={name}@team.invalid"]
    parents = ["-p", parent] if parent else []
    return _git(repo, *identity, "commit-tree", tree, *parents, "-m", message).stdout.strip()


def _plan(repo: Repo, seen: Read, after: Shared, who: str, message: str, line_commit: str | None = None, outside: tuple[dict, ...] | None = None) -> Plan:
    data = {
        "version": after.version,
        "head": line_commit or seen.line_commit,
        "positions": after.head,
        "tasks": [{"id": t.id, "owner": t.owner, "scope": sorted(t.scope), "status": t.status} for t in after.tasks],
        "outside": list(seen.outside if outside is None else outside),
        "approvals": [{"task": a.task, "by": a.by, "change": a.change} for a in after.approvals],
        "halted": [{"name": h.name, "by": h.by} for h in after.halted],
    }
    commit = _commit_ledger(repo, data, seen.ledger_commit, who, message)
    return Plan(after=after, ledger_commit=commit, line_commit=line_commit)


def send(repo: Repo, plan: Plan) -> None:
    """One push, both branches or neither, no force. Refused by the remote if either moved."""
    refs = [f"{plan.ledger_commit}:refs/heads/{repo.ledger}"]
    if plan.line_commit:
        refs.append(f"{plan.line_commit}:refs/heads/{repo.line}")
    out = _git(repo, "push", "--porcelain", "--atomic", repo.remote, *refs, check=False)
    if out.returncode == 0:
        return
    if any(row.startswith("!") for row in out.stdout.splitlines()):
        raise Stale("someone else changed what is shared first: look again")
    raise RuntimeError(f"the push did not reach the remote: {out.stderr.strip()[:300]}")


def _retry(attempt: Callable[[], Plan], repo: Repo) -> Plan:
    for _ in range(TRIES):
        plan = attempt()
        try:
            send(repo, plan)
            return plan
        except Stale:
            continue
    raise Stale(f"others got in first {TRIES} times running: try again")


# --- the changes


def init(repo: Repo, by: str) -> None:
    """Once per repo, by a person: start the ledger at the line's current commit."""
    if not by:
        raise Refused("say who is starting the ledger")
    tips = _tips(repo)
    if repo.line not in tips:
        raise Refused(f"the remote has no branch {repo.line}")
    if repo.ledger in tips:
        raise Refused("the ledger already exists")
    data = {"version": 0, "head": tips[repo.line], "positions": 0, "tasks": [], "outside": []}
    commit = _commit_ledger(repo, data, None, by, f"ledger started by {by}")
    out = _git(repo, "push", "--porcelain", repo.remote, f"{commit}:refs/heads/{repo.ledger}", check=False)
    if out.returncode != 0:
        raise Refused("the ledger already exists") if "!" in out.stdout else RuntimeError(out.stderr.strip()[:300])


def prepare_claim(repo: Repo, owner: str, scope: frozenset[str] | set[str]) -> Plan:
    seen = read(repo)
    after = team.claim(seen.shared, seen.shared.version, owner, frozenset(scope))
    return _plan(repo, seen, after, owner, f"{after.tasks[-1].id} claimed by {owner}")


def claim(repo: Repo, owner: str, scope: frozenset[str] | set[str]) -> Task:
    """Open a task. Looks again and decides again each time someone else gets in first."""
    return _retry(lambda: prepare_claim(repo, owner, scope), repo).task


def prepare_land(repo: Repo, task_id: str, owner: str, commit: str, proved: Callable[[str], bool]) -> Plan:
    """`commit` is the work: one commit directly on the head of the line. `proved(commit)` says whether
    the proof passed on exactly that commit; it is only asked once everything else is in order."""
    seen = read(repo)
    if _git(repo, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode != 0:
        raise Refused("this clone does not hold that commit")
    parents = _git(repo, "rev-list", "--parents", "-n", "1", commit).stdout.split()[1:]
    if parents != [seen.line_commit]:
        raise Refused("the work is not one commit on the head of the line: replay it on the head, prove again")
    new = tree_of(repo, commit)
    after = team.land(seen.shared, seen.shared.version, task_id, owner, new, Proof(new, seen.shared.head), seen.guards)
    if not proved(commit):
        raise Refused("the proof is red on this tree")
    return _plan(repo, seen, after, owner, f"{task_id} landed by {owner}", line_commit=commit)


def land(repo: Repo, task_id: str, owner: str, commit: str, proved: Callable[[str], bool]) -> None:
    """One try. If the line or the ledger moved, the work has to be replayed and proved again, so no retry here."""
    send(repo, prepare_land(repo, task_id, owner, commit, proved))


def prepare_release(repo: Repo, task_id: str, owner: str) -> Plan:
    seen = read(repo)
    after = team.release(seen.shared, seen.shared.version, task_id, owner)
    return _plan(repo, seen, after, owner, f"{task_id} released by {owner}")


def release(repo: Repo, task_id: str, owner: str) -> None:
    _retry(lambda: prepare_release(repo, task_id, owner), repo)


def prepare_take_over(repo: Repo, task_id: str, by: str) -> Plan:
    seen = read(repo)
    after = team.take_over(seen.shared, seen.shared.version, task_id, by)
    return _plan(repo, seen, after, by, f"{task_id} taken over by {by}")


def take_over(repo: Repo, task_id: str, by: str) -> None:
    """A person frees a task whose agent is gone or stuck."""
    _retry(lambda: prepare_take_over(repo, task_id, by), repo)


# --- a person's stop


def prepare_halt(repo: Repo, name: str, by: str) -> Plan:
    seen = read(repo)
    after = team.halt(seen.shared, seen.shared.version, name, by)
    return _plan(repo, seen, after, by, f"{name} halted by {by}")


def halt(repo: Repo, name: str, by: str) -> None:
    """A person stops a session, a person's sessions, or everyone. From this push on, the remote's ledger refuses them."""
    _retry(lambda: prepare_halt(repo, name, by), repo)


def prepare_unhalt(repo: Repo, name: str, by: str) -> Plan:
    seen = read(repo)
    after = team.unhalt(seen.shared, seen.shared.version, name, by)
    return _plan(repo, seen, after, by, f"halt of {name} lifted by {by}")


def unhalt(repo: Repo, name: str, by: str) -> None:
    _retry(lambda: prepare_unhalt(repo, name, by), repo)


# --- approval by the owner of a path


def review_ref(repo: Repo, task_id: str) -> str:
    return f"refs/heads/review/{task_id}"


def publish(repo: Repo, task_id: str, commit: str) -> None:
    """Put the work where its approver can fetch it: the branch review/<task>. Only ever this one branch is
    overwritten, and only by a newer version of the same task's work."""
    _git(repo, "push", "--quiet", "--force", repo.remote, f"{commit}:{review_ref(repo, task_id)}")


def unpublish(repo: Repo, task_id: str) -> None:
    _git(repo, "push", "--quiet", repo.remote, f":{review_ref(repo, task_id)}", check=False)


def published(repo: Repo, task_id: str) -> str:
    """The commit a task published for review, fetched into this clone."""
    out = _git(repo, "ls-remote", repo.remote, review_ref(repo, task_id)).stdout.split()
    if not out:
        raise Refused(f"{task_id} has published nothing for review: its session runs land first")
    _git(repo, "fetch", "--quiet", "--no-tags", repo.remote, review_ref(repo, task_id))
    return out[0]


def change_in(repo: Repo, commit: str) -> tuple[str, frozenset[str]]:
    """The fingerprint of what one commit changes against its parent, and the paths it touches."""
    before, after = tree_of(repo, f"{commit}~1"), tree_of(repo, commit)
    return team.change_of(before, after), team.changed(before, after)


def prepare_approve(repo: Repo, task_id: str, by: str, commit: str) -> Plan:
    seen = read(repo)
    task = seen.shared.task(task_id)
    if task is None:
        raise Refused(f"{task_id} is not open")
    change, touched = change_in(repo, commit)
    needed = team.approvers_needed(seen.guards, touched, task.owner)
    if by not in needed:
        raise Refused(f"{by} owns none of what {task_id} changes" + (f"; it needs {' and '.join(sorted(needed))}" if needed else "; it needs no approval"))
    after = team.approve(seen.shared, seen.shared.version, task_id, by, change)
    return _plan(repo, seen, after, by, f"{task_id} approved by {by}")


def approve(repo: Repo, task_id: str, by: str, commit: str) -> None:
    """A person, having looked at `commit`, says yes to exactly that change of that task."""
    _retry(lambda: prepare_approve(repo, task_id, by, commit), repo)


def resync(repo: Repo, by: str) -> None:
    """A person, after looking at a commit that reached the line without the rules: record it as a
    position nobody proved, so work can go on. Refused if the line was rewritten, which nothing here mends."""
    if not by:
        raise Refused("say who looked at it")
    data, line_commit, ledger_commit = _look(repo)
    if data["head"] == line_commit:
        raise Refused("the line is where the ledger says: nothing to do")
    if _git(repo, "merge-base", "--is-ancestor", data["head"], line_commit, check=False).returncode != 0:
        raise Refused("the line no longer contains the commit the ledger knows: it was rewritten, and a person must restore it")
    count = int(_git(repo, "rev-list", "--count", "--first-parent", f"{data['head']}..{line_commit}").stdout)
    noted = {"commit": line_commit, "by": by, "version": data["version"] + 1, "commits": count}
    new = {**data, "version": data["version"] + 1, "head": line_commit, "positions": data["positions"] + 1, "outside": data.get("outside", []) + [noted]}  # tasks and approvals carried over as they are
    commit = _commit_ledger(repo, new, ledger_commit, by, f"{line_commit[:10]} reached the line outside the rules; recorded by {by}")
    send(repo, Plan(after=team.start(()), ledger_commit=commit))
