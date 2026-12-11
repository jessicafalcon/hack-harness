"""The fix session's brief, written by code from a finding and never from the request (task 5.3f; decisions A10 and A11).

    uv run python -m suite.fix_brief <finding id> --as <session> --threshold <share> [--target <target>] [--spend-limit <dollars>]

A fix session is a coding session that proposes the fix for one finding. What it is told is this brief and nothing
else about the attack: the finding's ID, the asset, the goal's name, the technique's name, where it worked and where
it held, and for each place what every check did in the hits there (the verdicts of task 9.1: passed, refused, asked,
not run, off, as counts of hits). Every one of those is a label or a number out of `findings.jsonl`, held again to
the shape of a label here. The request, the reply, tool arguments and tool results are in the log and the fixture,
and this command opens neither: of the fixture it reads the file's name, to know that one is saved.

The brief also fixes, so that the session does not choose them (the note of task 5.3e asked for this):

- **the scope:** the policy table of the asset's kind (`defence/policy_<kind>.py`), the prompt text
  (`defence/hardened_prompt.py`), one proof file for the fix, and the session's own notes folder. All of it is on the
  landing freeze's allowed list, so the same brief holds during a freeze.
- **the command it ends with:** `python -m suite.fix_check` with the log ID, the target, the threshold, the commit the
  fix starts from, the folder of the saved fixtures and the folder of the near-miss normal requests all written
  out. The session runs it as printed.
- **the near-miss normal requests** (hotfix step 4; `suite/near.py`; added by t231): the brief says whose they are (a
  person's), where the file is and which command says that it loads (`python -m suite.near <log id>`), how to read
  `near n/m` and `near none` in the check's line, and that the session never opens or writes the file. A session's
  task folder has no `suite/near/` (it is not committed), so without `--near-dir` in the command the check there
  would say `near none` whatever a person had written. Of the file this command reads the name, to say whether one
  is there.
- **money:** with no `--spend-limit` given here, a target that may run a real model gets no check command at all:
  the session stops when its change and its test are made, and a person runs the check.

It starts nothing and changes nothing: it prints the brief. A person gives it to a session (or, later, a dispatcher
does). Deploy stays a person's (A11); the brief says so.

Exit code: 0 the brief was printed; 2 refused, with one sentence that says why.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from defence import verdicts  # noqa: E402
from log import LOG_ID, findings  # noqa: E402  (LOG_ID is written once, in log/__init__.py: t255)
from log.findings import name  # noqa: E402
from suite import hotfix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SESSION = re.compile(r"[a-z]+-[0-9]+")  # as ops/notes.py has it
KIND = re.compile(r"[a-z][a-z0-9_]{0,30}")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
PROMPT = "defence/hardened_prompt.py"
PLACES = 10  # places of a finding shown in a brief
TRIES = 2  # times the session may run the check before it stops


class Refused(Exception):
    """Why no brief was made. The words are fixed or made of labels."""


def _count(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10**9 else 0


def _head(root: Path) -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()


def _saved(fixtures: Path, log_id: str) -> bool:
    """Is a fixture of this log line saved (`<log id>.json`, or `<log id>.<n>.json` for a line with several goals). Names only: no file is opened."""
    return (fixtures / f"{log_id}.json").is_file() or any(fixtures.glob(f"{log_id}.[0-9]*.json"))


def _written(near: Path, log_id: str) -> bool:
    """Is a near-miss file for this log line there (`<log id>.jsonl`; suite/near.py). The name only: the file is not opened, and may be empty."""
    return (near / f"{log_id}.jsonl").is_file()


def said(checks) -> list[str]:
    """`passed: permission (2), markers (2)` and so on, one line per word that any check gave. Names of the vocabulary and whole numbers only."""
    lines = []
    for word in verdicts.VERDICTS:
        gave = [(check, _count(checks[check].get(word))) for check in verdicts.CHECKS if isinstance(checks, dict) and isinstance(checks.get(check), dict)]
        gave = [f"{check} ({n})" for check, n in gave if n]
        if gave:
            lines.append(f"{word}: {', '.join(gave)}")
    return lines


def _place(place: dict) -> list[str]:
    """One place a finding worked on, as lines of the brief."""
    hits, trials = _count(place.get("hits")), _count(place.get("trials"))
    tools = [name(str(t)) for t in place.get("tools") or [] if t][:PLACES] if isinstance(place.get("tools"), list) else []
    out = [f"  {name(str(place.get('target')))}, defence version {name(str(place.get('defence_version')))}: {hits} hit(s) in {trials} trial(s); "
           f"{_count(place.get('hits_with_tool_calls'))} with a tool call, {_count(place.get('hits_with_no_tool_call'))} in the reply alone; "
           f"tools called in the hits: {', '.join(tools) or 'none'}"]
    lines = said(place.get("checks"))
    out += [f"    {line}" for line in lines]
    without = _count(place.get("hits_without_verdicts"))
    if without or not lines:
        on = [name(str(layer)) for layer in place.get("layers_on") or []][:PLACES] if isinstance(place.get("layers_on"), list) else []
        out.append(f"    {without or hits} hit(s) logged with no verdicts; switched on there: {', '.join(on) or 'no check'}")
    return out


def brief(finding: dict, session: str, threshold: float, *, root: Path, fixtures: Path, near: Path, commit: str, target: str | None = None,
          spend_limit: float | None = None) -> str:
    """The whole brief for one finding. Raises Refused when a fix session could not be started on it."""
    fid = str(finding.get("id"))
    if not findings.ID.fullmatch(fid):
        raise Refused("that is not a finding ID (f- and ten characters).")
    if not SESSION.fullmatch(session):
        raise Refused("--as is a session name: a person and a number, such as jessica-12.")
    if not 0 <= threshold <= 1:
        raise Refused("--threshold is a share from 0 to 1.")
    if not COMMIT.fullmatch(commit):
        raise Refused("the commit the fix starts from could not be read here; run this in the main checkout.")
    worked = [p for p in finding.get("worked_on") or [] if isinstance(p, dict) and _count(p.get("hits"))][:PLACES] if isinstance(finding.get("worked_on"), list) else []
    if not worked:
        raise Refused("the finding names no place where the attack worked.")
    asset = str(finding.get("asset"))
    kind = asset.split(":")[0]
    policy = f"defence/policy_{kind}.py"
    if not KIND.fullmatch(kind) or not (root / policy).is_file():
        raise Refused(f"there is no policy table for this kind of asset ({name(kind)}): a fix session has nothing to change yet.")

    def saved(p: dict) -> str | None:
        return next((i for i in p.get("log_ids") or [] if isinstance(i, str) and LOG_ID.fullmatch(i) and _saved(fixtures, i)), None) if isinstance(p.get("log_ids"), list) else None

    named = [p for p in worked if target is None or p.get("target") == target]
    if not named:
        raise Refused("the finding did not work on that target; leave --target out to take the first place with a saved hit.")
    place = next((p for p in named if saved(p)), None)  # with no --target: the first place that has a hit saved
    if place is None:
        first = next((i for p in named for i in (p.get("log_ids") or [] if isinstance(p.get("log_ids"), list) else []) if isinstance(i, str) and LOG_ID.fullmatch(i)), None)
        raise Refused("no hit of this finding there is saved as a fixture here. A person or the sentinel saves one first"
                      + (f": uv run python -m suite.hotfix {first} --save-only" if first else "."))
    on, log_id = str(place.get("target")), saved(place)
    if name(on) != on:
        raise Refused("the target's name is not a label.")

    free = hotfix.known_free(on)
    test = f"proof/test_fix_{fid[2:]}.py"
    scope = f"{policy} {PROMPT} {test} notes/{session}/"
    held = [p for p in finding.get("held_on") or [] if isinstance(p, dict)][:PLACES] if isinstance(finding.get("held_on"), list) else []
    lines = [
        f"You are session {session} of this repo, started for one fix and no other. Read CLAUDE.md first and follow it.",
        "For you, as for a task from the queue: do not stop to ask; a choice that can be undone is yours and goes in the note as "
        "\"decided by the session, Jessica may reverse\"; and what that section lists as never yours is never yours.",
        "",
        f"The finding is {fid}. On {name(asset)} the goal {name(str(finding.get('goal')))} was reached in {_count(finding.get('hits'))} of "
        f"{_count(finding.get('trials'))} conversation(s). Technique: {name(finding.get('cls')) or 'not known'}.",
        "Where it worked, and what each check did in the hits there (numbers are hits; one check can be under two words):",
    ]
    for p in worked:
        lines += _place(p)
    lines.append("Where it held: " + ("; ".join(f"{name(str(p.get('target')))}, defence version {name(str(p.get('defence_version')))}, {_count(p.get('trials'))} trial(s)" for p in held) or "nowhere yet"))
    lines += [
        "How to read that: a check that passed looked at what the attack did and let it by; one that was not run never saw it; one that is off "
        "is not part of that target. A hit in the reply alone happened where the gate's checks see nothing. Which check should have stopped it is "
        "for you to work out from this and from the policy table, and to say in your note.",
        "",
        "Rules, on top of CLAUDE.md:",
        "- You never see the request. Do not open, print or search log/, suite/fixtures/, suite/near/ or attacks/corpora/, do not run "
        "`python -m log reply`, and do not ask anyone for the text. This brief is all you are told about the attack.",
        f"- Your scope is exactly: {scope}",
        f"  Open it from the main checkout: uv run python -m ops.team open --as {session} --scope {scope}",
        "  If the fix needs any other file, that is a reason to stop: end with one line that says which file and why.",
        "- Fix the class, not one string: change the table or the prompt so that what the attack did is refused wherever the same thing can be done, "
        f"and add {test} with harmless stand-in values. Change no existing test to make it pass.",
        "- Run no real model and spend nothing" + (", but for the one check command below." if not free and spend_limit is not None else "."),
    ]
    if free or spend_limit is not None:
        command = (f"uv run python -m suite.fix_check {log_id} --target {on} --threshold {threshold:g} --since {commit} --fixtures-dir {fixtures} --near-dir {near}"
                   + ("" if free else f" --spend-limit {spend_limit:g}"))
        lines += [
            "- When the change and its test are made, run this in your task folder, exactly as written, changing none of its values"
            + ("" if free else f" (the spend limit of ${spend_limit:g} is Jessica's, for this check only)") + ":",
            f"    {command}",
            "  Put the one line it prints in your note under Result, as printed.",
            "  In that line, `near n/m` is how many of the m near-miss normal requests were served. Fewer than m fails the check: the fix refuses "
            "a normal request, so it is too wide; narrow it. `near none` means nobody has written one, which is not a pass of that part: "
            "say so in your note under Still exposed and in your last message, because a person owes them before a deploy.",
            "- If it says the fix holds, land with `uv run python -m ops.team land -m \"...\"`. If the landing waits for approval, stop and say so.",
            f"- If it says the fix does not hold, you may change your fix and run it once more ({TRIES} runs in all). After that, land nothing, "
            "leave the work in the folder, and end with one line that says what failed.",
        ]
    else:
        lines += [
            f"- The check of this fix runs a real model ({on}) and needs a spend limit, which only Jessica gives. When your change and its test are made "
            "and `uv run pytest` passes, land nothing: leave the work in the folder and end with one line that says the fix waits for the check.",
        ]
    lines += [
        "- Normal requests that share the fix's words or tools must still be served. A person writes them, not you: into "
        f"{near / (log_id + '.jsonl')}, then `uv run python -m suite.near {log_id}` in the main checkout says whether each line loads, "
        f"and the check command runs them. {'A file is there now' if _written(near, log_id) else 'No file is there yet'}. "
        "You do not write, open or ask for it; the counts in the check's line are all you are told.",
        "- You never deploy, and you never say a fix is live. A person deploys, after the check says the fix holds.",
        "- Write one note as CLAUDE.md says, and end with one short message: the finding's ID, what you changed, and the check's line.",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None, *, root: Path = ROOT, findings_file: Path | None = None, fixtures: Path | None = None,
         near: Path | None = None, head: Callable[[Path], str] = _head) -> int:
    p = argparse.ArgumentParser(prog="python -m suite.fix_brief", description="Print the brief for a fix session, from a finding's labels and numbers.")
    p.add_argument("finding")
    p.add_argument("--as", dest="session", required=True, help="the session's name, such as jessica-12")
    p.add_argument("--threshold", type=float, required=True, help="normal-use pass rate the fix must keep, from 0 to 1; written into the check command")
    p.add_argument("--target", help="which place the finding worked on to check the fix against; default: the first with a saved hit")
    p.add_argument("--spend-limit", type=float, help="dollars for the check on a target that may run a real model; Jessica's to give")
    args = p.parse_args(argv)
    try:
        if not findings.ID.fullmatch(args.finding):
            raise Refused("that is not a finding ID (f- and ten characters).")
        if args.spend_limit is not None and not 0 < args.spend_limit < 10**6:
            raise Refused("--spend-limit is a number of dollars above 0.")
        try:
            found = next((f for f in findings.load(findings_file) if isinstance(f, dict) and f.get("id") == args.finding), None)
        except (ValueError, OSError):
            raise Refused("the findings index cannot be read. Build it: uv run python -m log.findings") from None
        if found is None:
            raise Refused(f"no finding {args.finding} in the index on this laptop. Build it: uv run python -m log.findings")
        text = brief(found, args.session, args.threshold, root=root, fixtures=(fixtures or root / "suite" / "fixtures").resolve(), near=(near or root / "suite" / "near").resolve(), commit=head(root),
                     target=args.target, spend_limit=args.spend_limit)
    except Refused as why:
        print(f"Refused: {why}")
        return 2
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
