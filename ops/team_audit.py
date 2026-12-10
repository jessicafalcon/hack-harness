"""The ledger audit: did every step in the ledger's history follow the rules? (step 4 of the list, 2026-12-07)

The Git layer checks one thing when it reads the ledger: that the file is well
formed and names the commit `main` is on. It does not check how the ledger got
there. Anyone who can push can write a ledger commit by hand: mark a task
released, widen a scope, move the recorded head. This command reads the whole
history of the ledger branch and asks `ops/team.py` about each step again.

    uv run python -m ops.team_audit            # fetches, reads, changes nothing shared; exit 1 if a step broke a rule

For each ledger commit, in order, the step must be exactly one of:

    claim      one new open task, named t<version>, by the session that wrote the commit; `team.claim` accepts it
    landing    one task goes from open to landed, by its own session; the new head is one commit on the old head;
               `team.land` accepts the real change (inside the scope, approvals in place for other owners' paths,
               with the owners file as it was at the old head)
    release    one task goes from open to released, by its own session
    take-over  the same, by someone else (a person's step; listed as a note, since the audit cannot tell a person)
    approval   one approval added; `team.approve` accepts it; written by the approver
    resync     the head moves forward over commits nobody landed, recorded with who looked (a note: these are
               the commits that reached the line outside the rules)
    halt       one halt added, written by the person it names (a note: a person's step); `team.halt` accepts it
    unhalt     one halt removed (a note likewise); `team.unhalt` accepts it

A claim, landing or release by a session that was halted at the time is refused by the same rules, and so
reported. So is a step that drops the halts, as a clone still running the code from before task 8.7 would.

and the version goes up by one, on a single parent. Anything else is reported.
Then: `main` must be where the last ledger commit says, and the ledger this
laptop audited last time must still be part of the history (a ledger branch
pushed back to an older state passes every other check).

What it cannot see is said in EXPOSURES.md: whether the proof really passed,
whether a name is the person it says, and whether an approver owned the path.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from ops import team, team_git
from ops.team import LANDED, OPEN, RELEASED, Approval, Halt, Position, Proof, Refused, Shared, Task
from ops.team_git import Repo

ROOT = Path(__file__).resolve().parent.parent
BROKEN, NOTE = "broken", "note"
LABEL = re.compile(r"[A-Za-z0-9_.:+/-]{1,80}")


def name(value) -> str:
    """A name from the ledger if it looks like a name, a hash of it otherwise: what someone chose to call a
    session or a task is never printed as text. The same rule as log/findings.py, kept here so that this
    file depends on the team files alone (the slow tests may then be left out of other landings)."""
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    return text if LABEL.fullmatch(text) else "unprintable-" + hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:8]


@dataclass(frozen=True)
class Finding:
    kind: str  # BROKEN: a rule was not followed. NOTE: allowed, and worth a person's eye
    commit: str  # the ledger commit, or the line commit for the last checks
    version: int | None
    what: str

    def __str__(self) -> str:
        return f"{self.kind.upper():6} {self.commit[:10]} v{self.version if self.version is not None else '?'}: {self.what}"


def _git(repo: Repo, *args: str, check: bool = True):
    return team_git._git(repo, *args, check=check)


def _shared(repo: Repo, data: dict, with_tree: bool) -> Shared:
    tasks = tuple(Task(t["id"], t["owner"], frozenset(t["scope"]), t["status"]) for t in data["tasks"])
    approvals = tuple(Approval(a["task"], a["by"], a["change"]) for a in data.get("approvals", []))
    last = Position(tree=team_git.tree_of(repo, data["head"]) if with_tree else ())
    halted = tuple(Halt(h["name"], h["by"]) for h in data.get("halted", []))
    return Shared(line=(Position(tree=()),) * data["positions"] + (last,), tasks=tasks, version=data["version"], approvals=approvals, halted=halted)


def _tasks(data: dict) -> list[tuple]:
    return [(t["id"], t["owner"], tuple(sorted(t["scope"])), t["status"]) for t in data["tasks"]]


def _same(a: Shared, data: dict) -> bool:
    b = _shared(None, data, with_tree=False)  # type: ignore[arg-type]
    return (a.version, a.tasks, a.approvals, a.head, a.halted) == (b.version, b.tasks, b.approvals, b.head, b.halted)


def step(repo: Repo, before: dict, after: dict, author: str) -> tuple[str, str | None]:
    """What one ledger commit did, and what is wrong with it (None: it followed the rules)."""
    old_tasks, new_tasks = _tasks(before), _tasks(after)
    old_approvals, new_approvals = before.get("approvals", []), after.get("approvals", [])
    old_outside, new_outside = before.get("outside", []), after.get("outside", [])
    old_halted, new_halted = before.get("halted", []), after.get("halted", [])
    same_halted = old_halted == new_halted
    changed_status = [(o, n) for o, n in zip(old_tasks, new_tasks) if o != n]
    same_tasks, same_approvals, same_outside = old_tasks == new_tasks, old_approvals == new_approvals, old_outside == new_outside
    same_head = (before["head"], before["positions"]) == (after["head"], after["positions"])
    if after["version"] != before["version"] + 1:
        return "unknown", f"the version went from {before['version']} to {after['version']}"

    try:
        if len(new_tasks) == len(old_tasks) + 1 and new_tasks[:-1] == old_tasks and same_approvals and same_outside and same_head:
            task = after["tasks"][-1]
            what = f"claim of {name(task['id'])} by {name(task['owner'])}"
            if author != task["owner"]:
                return what, f"written by {name(author)}, not by the session it names"
            expected = team.claim(_shared(repo, before, False), before["version"], task["owner"], frozenset(task["scope"]))
            return what, None if _same(expected, after) else "the task recorded is not the one the rules would have opened"

        if len(new_tasks) == len(old_tasks) and len(changed_status) == 1 and same_approvals and same_outside:
            (old, new), task_id = changed_status[0], changed_status[0][0][0]
            if old[:3] != new[:3]:
                return f"change to {name(task_id)}", "a task's owner or scope was changed after it was claimed"
            if (old[3], new[3]) == (OPEN, RELEASED) and same_head:
                if author == old[1]:
                    expected = team.release(_shared(repo, before, False), before["version"], task_id, author)
                    return f"release of {name(task_id)} by {name(author)}", None if _same(expected, after) else "not what a release would have written"
                expected = team.take_over(_shared(repo, before, False), before["version"], task_id, author)
                return f"take-over of {name(task_id)} ({name(old[1])}) by {name(author)}", None if _same(expected, after) else "not what a take-over would have written"
            if (old[3], new[3]) == (OPEN, LANDED) and after["positions"] == before["positions"] + 1 and after["head"] != before["head"]:
                what = f"landing of {name(task_id)} by {name(author)}"
                parents = _git(repo, "rev-list", "--parents", "-n", "1", after["head"], check=False).stdout.split()[1:]
                if parents != [before["head"]]:
                    return what, "the new head is not one commit on the old head"
                shared, new_tree = _shared(repo, before, True), team_git.tree_of(repo, after["head"])
                guards = team_git.guards_at(repo, before["head"])
                expected = team.land(shared, before["version"], task_id, author, new_tree, Proof(new_tree, shared.head), guards)
                return what, None if _same(expected, after) else "not what a landing would have written"

        if same_tasks and same_outside and same_head and len(new_approvals) == len(old_approvals) + 1 and new_approvals[:-1] == old_approvals:
            added = new_approvals[-1]
            what = f"approval of {name(added['task'])} by {name(added['by'])}"
            if author != added["by"]:
                return what, f"written by {name(author)}, not by the approver it names"
            expected = team.approve(_shared(repo, before, False), before["version"], added["task"], added["by"], added["change"])
            return what, None if _same(expected, after) else "not what an approval would have written"

        if same_tasks and same_approvals and same_outside and same_head and len(new_halted) == len(old_halted) + 1 and new_halted[:-1] == old_halted:
            added = new_halted[-1]
            what = f"halt of {name(added['name'])} by {name(added['by'])}"
            if author != added["by"]:
                return what, f"written by {name(author)}, not by the person it names"
            expected = team.halt(_shared(repo, before, False), before["version"], added["name"], added["by"])
            return what, None if _same(expected, after) else "not what a halt would have written"

        if same_tasks and same_approvals and same_outside and same_head and len(new_halted) == len(old_halted) - 1:
            gone = [h for h in old_halted if h not in new_halted]
            if len(gone) == 1:
                what = f"unhalt of {name(gone[0]['name'])} by {name(author)}"
                expected = team.unhalt(_shared(repo, before, False), before["version"], gone[0]["name"], author)
                return what, None if _same(expected, after) else "not what lifting a halt would have written"

        if same_tasks and same_approvals and same_halted and len(new_outside) == len(old_outside) + 1 and new_outside[:-1] == old_outside and after["positions"] == before["positions"] + 1:
            noted = new_outside[-1]
            what = f"resync by {name(str(noted.get('by')))}: {noted.get('commits')} commit(s) reached the line outside the rules"
            if noted.get("commit") != after["head"] or noted.get("version") != after["version"] or not noted.get("by"):
                return what, "the note does not match the step it records"
            if _git(repo, "merge-base", "--is-ancestor", before["head"], after["head"], check=False).returncode != 0:
                return what, "the new head does not contain the old one: the line was rewritten"
            count = _git(repo, "rev-list", "--count", "--first-parent", f"{before['head']}..{after['head']}", check=False).stdout.strip()
            return what, None if count == str(noted.get("commits")) and count != "0" else "the number of commits recorded is not the number that arrived"
    except Refused as refusal:
        return locals().get("what", "unknown"), f"the rules refuse it: {name_all(str(refusal))}"

    differs = [label for label, same in (("tasks", same_tasks), ("approvals", same_approvals), ("outside", same_outside), ("head", same_head), ("halted", same_halted)) if not same]
    return "unknown", f"none of the rules' changes (what differs: {', '.join(differs) or 'nothing'})"


def name_all(text: str) -> str:
    """A refusal's wording with every word that is not a plain label replaced, so a name someone chose cannot carry text."""
    return " ".join(word if all(ch.isalnum() or ch in "_.:+/-,()[]'" for ch in word) and len(word) <= 80 else "<unprintable>" for word in text.split())[:300]


def audit(repo: Repo, memory: Path | None = None, fetch: bool = True) -> tuple[list[Finding], dict]:
    """Every finding, and counts of what the history holds. Changes nothing shared; remembers the tip it saw in `memory`."""
    if fetch:
        _git(repo, "fetch", "--quiet", "--no-tags", repo.remote, f"+refs/heads/{repo.line}:refs/remotes/{repo.remote}/{repo.line}",
             f"+refs/heads/{repo.ledger}:refs/remotes/{repo.remote}/{repo.ledger}")
    tip = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/{repo.remote}/{repo.ledger}", check=False).stdout.strip()
    line_tip = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/{repo.remote}/{repo.line}", check=False).stdout.strip()
    if not tip or not line_tip:
        raise Refused("this clone does not have the line and the ledger branch: is the ledger started?")
    findings: list[Finding] = []
    counts = {"ledger_commits": 0, "claim": 0, "landing": 0, "release": 0, "take-over": 0, "approval": 0, "resync": 0, "halt": 0, "unhalt": 0, "unknown": 0}

    rows = [row.split() for row in _git(repo, "rev-list", "--reverse", "--parents", tip).stdout.splitlines()]
    counts["ledger_commits"] = len(rows)
    before, previous = None, None
    for commit, *parents in rows:
        author = _git(repo, "show", "-s", "--format=%an", commit).stdout.strip()
        try:
            data = team_git._ledger(repo, commit)
        except Refused:
            findings.append(Finding(BROKEN, commit, None, "the ledger file of this commit cannot be read"))
            before, previous = None, commit
            continue
        version = data["version"]
        if previous is None:
            if parents or (version, data["positions"], data["tasks"], data.get("outside", []), data.get("approvals", [])) != (0, 0, [], [], []):
                findings.append(Finding(BROKEN, commit, version, "the first ledger commit is not an empty ledger at version 0"))
            findings.append(Finding(NOTE, commit, version, f"ledger started by {name(author)}"))
        elif parents != [previous]:
            findings.append(Finding(BROKEN, commit, version, "not a single commit on the ledger commit before it"))
        elif before is None:
            findings.append(Finding(NOTE, commit, version, "follows a ledger commit that could not be read: not checked against it"))
        else:
            what, wrong = step(repo, before, data, author)
            counts[what.split(" ")[0] if what.split(" ")[0] in counts else "unknown"] += 1
            if wrong:
                findings.append(Finding(BROKEN, commit, version, f"{what}: {wrong}"))
            elif what.startswith(("take-over", "resync", "halt", "unhalt")):
                findings.append(Finding(NOTE, commit, version, what))
        before, previous = data, commit

    if before is not None and before["head"] != line_tip:
        behind = _git(repo, "rev-list", "--count", f"{before['head']}..{line_tip}", check=False).stdout.strip() or "?"
        findings.append(Finding(BROKEN, line_tip, before["version"], f"the line is not where the ledger says: {behind} commit(s) on it are not recorded"))

    memory = memory or ROOT / "state" / "team_audit.json"
    try:
        seen = json.loads(memory.read_text())["ledger_tip"] if memory.exists() else None
    except (ValueError, KeyError, OSError, TypeError):
        seen = None
        findings.append(Finding(NOTE, tip, None, "this laptop's note of the last audit could not be read: the check for a rewritten ledger starts again"))
    if isinstance(seen, str) and seen != tip and _git(repo, "merge-base", "--is-ancestor", seen, tip, check=False).returncode != 0:
        findings.append(Finding(BROKEN, tip, before["version"] if before else None, f"the ledger this laptop audited last time ({name(seen[:10])}) is no longer part of the history: the ledger branch was rewritten"))
    else:
        memory.parent.mkdir(parents=True, exist_ok=True)
        tmp = memory.with_suffix(".tmp")
        tmp.write_text(json.dumps({"ledger_tip": tip, "line_tip": line_tip}))
        os.replace(tmp, memory)  # kept only while the history still holds what was seen: a rewrite stays reported until a person removes the note
    return findings, counts


def main(argv: list[str]) -> int:
    if argv:
        print("usage: python -m ops.team_audit   (no options: fetches, reads the ledger's history, changes nothing shared)")
        return 2
    try:
        top = Path(_git(Repo(Path.cwd()), "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()).parent
        findings, counts = audit(Repo(top), memory=top / "state" / "team_audit.json")  # in the main checkout, so every session on this laptop shares it
    except Refused as refusal:
        print(f"Refused: {refusal}")
        return 1
    except RuntimeError as error:
        print(f"Stopped: {str(error)[:300]}")
        return 2
    for label, value in counts.items():
        print(f"{label}: {value}")
    for finding in findings:
        print(finding)
    broken = sum(f.kind == BROKEN for f in findings)
    print(f"{broken} step(s) did not follow the rules." if broken else "Every step followed the rules.")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
