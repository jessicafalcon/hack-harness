"""The command an agent uses to share the repo with the others (task 4.8c).

    uv run python -m ops.team status
    uv run python -m ops.team open --as <session> --scope ops/limits.py proof/test_limits.py
    uv run python -m ops.team land -m "what this change does"       # run inside the folder `open` printed
    uv run python -m ops.team release                               # likewise; gives the task up
    uv run python -m ops.team resume --as <session>                 # after a crash: the task and a folder again

    uv run python -m ops.team init --by <name>                      # a person, in their own terminal only, once
    uv run python -m ops.team take-over <task> --by <name>          # likewise: free a task whose agent is gone
    uv run python -m ops.team resync --by <name>                    # likewise: after a push that went round the rules
    uv run python -m ops.team approve <task> --by <name>            # likewise: yes to a change to paths you own
    uv run python -m ops.team halt <session|person|all> --by <name> # likewise: stop a session, a person's sessions, or everyone
    uv run python -m ops.team unhalt <the same name> --by <name>    # likewise: lift that halt

A session is one agent at work, with a name of its own (`jessica-1`, `jessica-2`): one name per
session, not per person (decided by Jessica 2026-12-07). A session holds one task at a time and
has one folder, a Git worktree beside the repo, so two sessions on one laptop never share files.

`land` does the whole landing: it gathers everything in the folder into one commit on the head
of the line, replaying it first if the line moved; runs the proof in that folder; checks that
the folder still holds exactly what was proved; and sends it. If someone else landed meanwhile
it starts again, three times at most. The rules that accept or refuse are `ops/team.py`; the
push is `ops/team_git.py`.

The proof it runs is `uv run pytest`. The tests marked `team` (every order of events, and Git
in throwaway repositories) take most of the time and can only change their answer when the team
files change, so they are left out unless the change touches one of `FULL_WHEN`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Iterable

from ops import team, team_git
from ops.team import OPEN, Refused
from ops.team_git import Repo, Stale

PERSON_ONLY = ("init", "take-over", "resync", "approve", "halt", "unhalt")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{1,30}")
TRIES = 3

# A change under any of these runs the whole proof; any other change leaves the tests marked `team` out.
FULL_WHEN = ("ops/team", "suite/team_", "proof/test_team", "proof/conftest.py", "pyproject.toml", "uv.lock")


RULES = "CLAUDE.md"  # loaded into every session as instructions
RULES_OPEN = "## Commands"  # the last section of it, and the only one a session the dispatcher started may change
DISPATCHED_FROM = 11  # the number of the dispatcher's first slot (`ops/dispatch.py`, FIRST_SLOT): jessica-11 and above


def dispatched(owner: str) -> bool:
    """Is this the name of a session the dispatcher starts: a person and a number from 11 up."""
    number = owner.rsplit("-", 1)[-1]
    return number.isdigit() and int(number) >= DISPATCHED_FROM


def rules_part(text: str | None) -> str | None:
    """What a dispatched session may not change of the rules file: everything up to its last section's heading.
    None when there is no file or no such heading on a line of its own."""
    if text is None:
        return None
    lines = text.split("\n")
    return "\n".join(lines[: lines.index(RULES_OPEN) + 1]) if RULES_OPEN in lines else None


def check_rules(folder: Path, owner: str, before: str, after: str, changed: list[str]) -> None:
    """Task 8.8's check (t207): a session nobody reads while it works does not change the rules every session reads.
    A gathering the dispatcher started holds the rules file in its scope for the command list alone."""
    if RULES not in changed or not dispatched(owner):
        return

    def held(commit: str) -> str | None:
        shown = _git(folder, "show", f"{commit}:{RULES}", ok=(0, 128))
        return rules_part(shown.stdout if shown.returncode == 0 else None)

    was, now = held(before), held(after)
    if was is None or now is None or was != now:
        raise Refused(
            f"{owner} is a session the dispatcher started, and its change alters {RULES} above \"{RULES_OPEN}\" (or removes or adds the file or that heading). "
            f"Such a session changes the lines under \"{RULES_OPEN}\" only. Put {RULES} back as it was above that heading; a rule is changed by a session a person started"
        )


def proof_command(changed: Iterable[str]) -> list[str]:
    full = any(path.startswith(FULL_WHEN) for path in changed)
    return ["uv", "run", "pytest", "-q"] + ([] if full else ["-m", "not team"])


def run_proof(folder: Path, changed: list[str]) -> bool:
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}  # the folder has an environment of its own
    out = subprocess.run(proof_command(changed), cwd=folder, capture_output=True, text=True, env=env)
    if out.returncode != 0:
        print("\n".join(out.stdout.splitlines()[-25:]))
    return out.returncode == 0


# --- git, in one folder


def _git(folder: Path, *args: str, stdin: str | None = None, ok: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    out = subprocess.run(["git", "-C", str(folder), *args], input=stdin, capture_output=True, text=True, timeout=120)
    if out.returncode not in ok:
        raise RuntimeError(f"git {args[0]} failed: {out.stderr.strip()[:300]}")
    return out


def _top(cwd: Path) -> Path:
    out = _git(cwd, "rev-parse", "--show-toplevel", ok=(0, 128))
    if out.returncode != 0:
        raise Refused("run this inside the repo or a task folder")
    return Path(out.stdout.strip())


def _main_checkout(cwd: Path) -> Path:
    """The checkout every task folder hangs off, whichever of them we are in."""
    return Path(_git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()).parent


def folder_of(cwd: Path, owner: str) -> Path:
    main = _main_checkout(cwd)
    base = Path(os.environ.get("HARNESS_TEAM_DIR") or f"{main}.tasks")
    return base / owner


def _marker(folder: Path) -> Path:
    return Path(_git(folder, "rev-parse", "--absolute-git-dir").stdout.strip()) / "team.json"


def _read_marker(folder: Path) -> dict | None:
    try:
        data = json.loads(_marker(folder).read_text())
        return data if {"task", "owner", "base"} <= data.keys() else None
    except (OSError, ValueError, RuntimeError):
        return None


def _clean(folder: Path) -> bool:
    return not _git(folder, "status", "--porcelain").stdout.strip()


def _lay_out(cwd: Path, owner: str, task: team.Task, commit: str) -> Path:
    """The session's folder at this commit, marked as holding this task."""
    folder = folder_of(cwd, owner)
    if folder.exists():
        _git(folder, "checkout", "--quiet", "--detach", commit)
    else:
        folder.parent.mkdir(parents=True, exist_ok=True)
        _git(cwd, "worktree", "prune")
        _git(cwd, "worktree", "add", "--quiet", "--detach", str(folder), commit)
    # The scope is kept beside the task so that the hook (ops/team_hook.py) can check an edit without asking the remote.
    _marker(folder).write_text(json.dumps({"task": task.id, "owner": owner, "base": commit, "scope": sorted(task.scope)}))
    return folder


def _check_folder_free(cwd: Path, owner: str) -> None:
    folder = folder_of(cwd, owner)
    if folder.exists() and not _clean(folder):
        raise Refused(f"{folder} holds changes that were never landed: keep or discard them yourself first")


def _name(owner: str) -> str:
    if not NAME.fullmatch(owner or ""):
        raise Refused("give the session's name with --as: lower-case letters, digits and -, such as jessica-1")
    if owner == team.ALL:
        raise Refused(f"{team.ALL} is the name that halts everyone, not a session's")
    return owner


def _held_by(shared: team.Shared, owner: str) -> list[team.Task]:
    return [t for t in shared.open_tasks() if t.owner == owner]


# --- landings that were refused, counted for the watchdog (task 8.6)

REFUSALS = "team_refusals.json"  # in the Git folder all checkouts of this clone share: this laptop's sessions only


def _refusals_file(cwd: Path) -> Path:
    return Path(_git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()) / REFUSALS


def refusals(cwd: Path) -> dict[str, int]:
    """How many times each task's landing has been refused on this laptop since it last landed."""
    try:
        data = json.loads(_refusals_file(cwd).read_text())
        return {task: count for task, count in data.items() if isinstance(task, str) and isinstance(count, int)}
    except (OSError, ValueError, RuntimeError, AttributeError):
        return {}


def _count_refusal(cwd: Path, task_id: str | None, refusal: Refused | None) -> None:
    """One more refused landing of this task, or none left once it has landed. A wait for an owner and a halt
    are not counted: a person already knows of both. Never stops a landing."""
    if not task_id or isinstance(refusal, team.Halted) or str(refusal or "").startswith("waiting for approval"):
        return
    try:
        counts = refusals(cwd)
        if refusal is None:
            counts.pop(task_id, None)
        else:
            counts[task_id] = counts.get(task_id, 0) + 1
        file = _refusals_file(cwd)
        tmp = file.with_name(f"{file.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(counts))
        os.replace(tmp, file)
    except (OSError, RuntimeError):
        pass


# --- what an agent does


def open_task(cwd: Path, owner: str, scope: list[str]) -> str:
    owner, repo = _name(owner), Repo(_top(cwd))
    held = _held_by(team_git.read(repo).shared, owner)
    if held:
        raise Refused(f"{owner} already holds {held[0].id}: land it, release it, or run resume. Two sessions need two names")
    _check_folder_free(cwd, owner)
    task = team_git.claim(repo, owner, frozenset(scope))
    folder = _lay_out(cwd, owner, task, team_git.read(repo).line_commit)
    return f"{task.id} is yours. You may change: {' '.join(sorted(task.scope))}\nWork in: {folder}"


def resume(cwd: Path, owner: str) -> str:
    owner, repo = _name(owner), Repo(_top(cwd))
    seen = team_git.read(repo)
    held = _held_by(seen.shared, owner)
    if not held:
        raise Refused(f"{owner} holds no open task")
    task, folder = held[0], folder_of(cwd, owner)
    marker = _read_marker(folder) if folder.exists() else None
    if marker and marker["task"] == task.id:
        _marker(folder).write_text(json.dumps({**marker, "scope": sorted(task.scope)}))
        return f"{task.id} is still yours, with its folder as you left it. You may change: {' '.join(sorted(task.scope))}\nWork in: {folder}"
    _check_folder_free(cwd, owner)
    folder = _lay_out(cwd, owner, task, seen.line_commit)
    return f"{task.id} is still yours; its work was lost. You may change: {' '.join(sorted(task.scope))}\nWork in a fresh folder: {folder}"


def _task_folder(cwd: Path) -> tuple[Path, dict]:
    folder = _top(cwd)
    marker = _read_marker(folder)
    if marker is None:
        raise Refused("this is not a folder with a task: run it inside the folder that open or resume printed")
    return folder, marker


def _one_commit(folder: Path, marker: dict, head: str, message: str) -> str:
    """Everything in the folder as one commit directly on `head`, replayed if the folder was laid out on an older one."""
    owner = marker["owner"]
    identity = ["-c", f"user.name={owner}", "-c", f"user.email={owner}@team.invalid"]
    _git(folder, "add", "-A")
    tree = _git(folder, "write-tree").stdout.strip()
    if marker["base"] != head:
        mine = _git(folder, *identity, "commit-tree", tree, "-p", marker["base"], "-m", message).stdout.strip()
        merged = _git(folder, "merge-tree", "--write-tree", "--name-only", f"--merge-base={marker['base']}", head, mine, ok=(0, 1))
        lines = merged.stdout.splitlines()
        if merged.returncode == 1:
            files = lines[1 : lines.index("")] if "" in lines else lines[1:]  # the names come first, then a blank line, then prose
            raise Refused(
                f"the line changed the same lines as this task in: {' '.join(sorted(set(files))[:10])}. "
                "That can only come from a commit that went round the rules; a person must look"
            )
        tree = lines[0]
    commit = _git(folder, *identity, "commit-tree", tree, "-p", head, "-m", message).stdout.strip()
    _git(folder, "reset", "--quiet", "--hard", commit)
    marker["base"] = head
    _marker(folder).write_text(json.dumps(marker))
    return commit


def land(cwd: Path, message: str, proof: Callable[[Path, list[str]], bool] = run_proof) -> str:
    folder, marker = _task_folder(cwd)
    if not message.strip():
        raise Refused('say what the change does: -m "..."')
    repo = Repo(folder)
    for _ in range(TRIES):
        seen = team_git.read(repo)
        commit = _one_commit(folder, marker, seen.line_commit, message.strip())
        changed = _git(folder, "diff", "--name-only", seen.line_commit, commit).stdout.split("\n")
        changed = [path for path in changed if path]
        check_rules(folder, marker["owner"], seen.line_commit, commit, changed)

        def proved(what: str) -> bool:
            if not proof(folder, changed):
                return False
            if _git(folder, "rev-parse", "HEAD").stdout.strip() != what or not _clean(folder):
                raise Refused("the folder changed while the proof ran: what was proved is not what is there now. Run land again")
            return True

        try:
            team_git.land(repo, marker["task"], marker["owner"], commit, proved)
        except Stale:
            continue
        except team.NeedsApproval as wait:
            # Everything else is in order. Prove it now, so that an owner is only asked to look at work that passes.
            if not proved(commit):
                raise Refused("the proof is red on this tree") from None
            team_git.publish(repo, marker["task"], commit)
            asks = " ".join(f"`uv run python -m ops.team approve {marker['task']} --by {person}`" for person in wait.people)
            raise Refused(
                f"waiting for approval. {wait}. The work passes the proof and is published as the branch review/{marker['task']}. "
                f"Each owner runs, in their own terminal: {asks}. Then run land again; changing the work after that needs a new approval"
            ) from None
        _marker(folder).unlink(missing_ok=True)
        team_git.unpublish(repo, marker["task"])
        return f"{marker['task']} landed as position {seen.shared.head + 1} ({commit[:10]}): {len(changed)} file(s)"
    raise Refused(f"others landed first {TRIES} times while this was being proved: run land again")


def release(cwd: Path, owner: str = "") -> str:
    if owner:
        owner, repo = _name(owner), Repo(_top(cwd))
        held = _held_by(team_git.read(repo).shared, owner)
        if not held:
            raise Refused(f"{owner} holds no open task")
        task_id, folder = held[0].id, folder_of(cwd, owner)
    else:
        folder, marker = _task_folder(cwd)
        repo, owner, task_id = Repo(folder), marker["owner"], marker["task"]
    team_git.release(repo, task_id, owner)
    if folder.exists():
        _marker(folder).unlink(missing_ok=True)
    return f"{task_id} released. Whatever was written in {folder} is still there and belongs to no task"


def approve(cwd: Path, task_id: str, by: str, yes: Callable[[str], bool]) -> str:
    """Show an owner what a task wants to change and record their yes to exactly that."""
    repo = Repo(_top(cwd))
    if not task_id or not by:
        raise Refused("say which task and who: approve <task> --by <name>")
    commit = team_git.published(repo, task_id)
    summary = _git(repo.path, "diff", "--stat", f"{commit}~1", commit).stdout.rstrip()
    look = f"git diff {commit[:12]}~1 {commit[:12]}"
    if not yes(f"{task_id} wants to land this change:\n\n{summary}\n\nTo read all of it: {look}"):
        raise Refused("not approved; nothing was recorded")
    team_git.approve(repo, task_id, by, commit)
    # Look again, so that "approved" is said only of what the ledger now holds (task 8.2b).
    if not any(a.task == task_id and a.by == by for a in team_git.read(repo).shared.approvals):
        raise RuntimeError(f"the approval of {task_id} was sent and the ledger does not show it")
    return f"{by} approved {task_id} as published ({commit[:10]}). The ledger shows it: status says (approved by {by}). Its session runs land again."


def halt(cwd: Path, name: str, by: str, lift: bool = False) -> str:
    """A person stops a session, a person's sessions or everyone, or lifts that stop. Says "halted" or "lifted"
    only of what the ledger holds when read again."""
    repo = Repo(_top(cwd))
    if not name or not by:
        raise Refused(f"say whom and who: {'unhalt' if lift else 'halt'} <session, person or all> --by <name>")
    (team_git.unhalt if lift else team_git.halt)(repo, name, by)
    shown = any(h.name == name for h in team_git.read(repo).shared.halted)
    if shown == lift:
        raise RuntimeError(f"the {'lifting' if lift else 'halt'} of {name} was sent and the ledger does not show it")
    try:
        from ops import team_hook

        team_hook.refresh(_main_checkout(cwd))  # this laptop's hook knows at once; the others within its next look
    except Exception:  # noqa: BLE001 - the ledger holds it either way
        pass
    if lift:
        return f"The halt of {name} is lifted. The ledger shows it."
    return (
        f"{name} is halted. The ledger shows it: from now on it refuses every claim, landing and release of "
        f"{'every session' if name == team.ALL else name}, and each laptop's hook refuses its edits and commands "
        f"once it has looked (see status). Its open tasks stay held; take-over frees one. To lift: unhalt {name} --by <name>"
    )


def at_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def typed_yes(text: str) -> bool:
    """Show the change and ask. Only the word yes is a yes; anything else is refused with what was typed (task 8.2b)."""
    print(text)
    typed = input("Type yes to approve exactly this: ")
    if typed.strip() == "yes":
        return True
    shown = typed.strip()[:20]
    said = f"You typed {shown!r}" if shown else "You typed nothing"
    raise Refused(f"not approved. {said}; the answer must be the word yes, in lower case, with nothing else")


def not_recorded(task_id: str) -> str:
    """The last line of an approve that recorded nothing, whatever the reason above it."""
    return f"NOTHING WAS RECORDED: {task_id or 'the task'} is NOT approved. Read the line above, then run the command again."


def status(cwd: Path) -> str:
    seen = team_git.read(Repo(_top(cwd)))
    rows = [f"version {seen.shared.version}, {seen.shared.head} position(s) landed, head {seen.line_commit[:10]}"]
    if seen.shared.halted:
        rows.append("HALTED: " + ", ".join(f"{h.name} (by {h.by})" for h in seen.shared.halted))
    tasks = seen.shared.open_tasks()
    rows.append("open tasks:" if tasks else "no open task")
    for t in tasks:
        approved = sorted({a.by for a in seen.shared.approvals if a.task == t.id})
        rows.append(f"  {t.id}  {t.owner}  {' '.join(sorted(t.scope))}" + (f"  (approved by {', '.join(approved)})" if approved else ""))
    if seen.outside:
        rows.append(f"{len(seen.outside)} commit(s) reached the line outside the rules and were recorded by a person")
    return "\n".join(rows)


# --- the command


def main(argv: list[str], cwd: Path | None = None, proof: Callable[[Path, list[str]], bool] = run_proof) -> int:
    cwd = Path(cwd or Path.cwd())

    def option(name: str) -> str:
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else ""

    def several(name: str) -> list[str]:
        if name not in argv:
            return []
        rest = argv[argv.index(name) + 1 :]
        return rest[: next((n for n, word in enumerate(rest) if word.startswith("-")), len(rest))]

    what = argv[0] if argv else "status"
    approving = (argv[1] if len(argv) > 1 and not argv[1].startswith("-") else "") if what == "approve" else ""
    try:
        if what in PERSON_ONLY:
            if not at_terminal():
                # Starting the ledger, freeing someone's task, accepting an unproved commit and stopping a session are a person's decisions.
                print(f"Refused: {what} is done by a person in their own terminal.")
                return 1
            repo = Repo(_top(cwd))
            if what == "init":
                team_git.init(repo, option("--by"))
                print("The ledger is started. From now on changes land with: python -m ops.team open, then land.")
            elif what == "approve":
                print(approve(cwd, approving, option("--by"), typed_yes))
            elif what in ("halt", "unhalt"):
                print(halt(cwd, argv[1] if len(argv) > 1 and not argv[1].startswith("-") else "", option("--by"), lift=what == "unhalt"))
            elif what == "take-over":
                team_git.take_over(repo, argv[1] if len(argv) > 1 else "", option("--by"))
                print(f"{argv[1]} is released. Its paths can be claimed again.")
            else:
                team_git.resync(repo, option("--by"))
                print("Recorded as a position nobody proved. Run the proof on the head now.")
        elif what == "status":
            print(status(cwd))
        elif what == "open":
            print(open_task(cwd, option("--as") or os.environ.get("HARNESS_TEAM_NAME", ""), several("--scope")))
        elif what == "resume":
            print(resume(cwd, option("--as") or os.environ.get("HARNESS_TEAM_NAME", "")))
        elif what == "land":
            held = (_read_marker(_top(cwd)) or {}).get("task")
            try:
                print(land(cwd, option("-m"), proof))
            except Refused as refusal:
                _count_refusal(cwd, held, refusal)
                raise
            _count_refusal(cwd, held, None)
        elif what == "release":
            print(release(cwd, option("--as")))
        else:
            print(__doc__.split("\n\n")[1])
            return 1
    except Refused as refusal:
        print(f"Refused: {refusal}")
        if what == "approve" and at_terminal():
            print(not_recorded(approving))
        return 1
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        # Git or the remote failed part-way. What is shared changes only by one whole push, so it is in order;
        # this session may hold a task without a folder, which resume puts right.
        print(f"Stopped: {str(error)[:300]}\nNothing shared is half-done. Run status to see where things are; resume gives a claimed task its folder.")
        if what == "approve":
            print(not_recorded(approving) + " If status already shows the approval, it was recorded after all.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
