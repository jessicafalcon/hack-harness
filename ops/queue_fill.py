"""Entries for the queue made by code (task 8.5d): what a technique row with nothing written and a finding with no fix become.

A5 (confirmed by Jessica 2026-12-10): a person and code put tasks on the queue. This
module only *works out* the entries and prints them; it never writes `ops/queue.json`.
A landing whose scope is the queue file does that, with this module's output.

    uv run python -m ops.queue_fill            what would be added, as a table
    uv run python -m ops.queue_fill --json     the entries, as the lines of `entries` in the queue file

Two kinds, both made from labels and numbers only (no attack text is read or printed):

  gap  a row of `suite.coverage` with `written` 0. Entry id `91.<n>`. Its scope is the corpus
       folder and nothing else, and it always waits: the text is a person's to write
       (principle 6; tasks 3.6 and 10.1c), so a dispatcher never starts it.
  fix  a finding of `findings.jsonl` that has hits and no held run on a defence version other
       than the ones it worked on. Entry id `92.<n>`. It waits too: naming the failed layer is
       the Defence lead's, and the reproduction on a real model needs a spend limit from Jessica.
       Its scope is the one a fix session's brief gives (`suite/fix_brief.py`), and no wider (t239):
       the policy table of the asset's kind (`defence/policy_<kind>.py`), the prompt text
       (`defence/hardened_prompt.py`) and the fix's own proof file; the dispatcher adds the
       session's notes folder. Before t239 it was `defence/` whole, so one fix entry, once open,
       held every file of the defence against every other task. A finding whose asset's kind is
       not a name gets no entry. The table is named whether or not the file exists yet: for an
       asset with no table the entry says which file the fix would be in, and it waits like the rest.

An entry is only a line in the queue until a person lifts its `waits`; the lift is a landing on
the queue file. An id is the next free number in its range, so it does not hold across runs: the
key that makes a proposal the same one again is the tag in the title, `[gap:<technique>]` or
`[fix:<finding id>]`. A proposal whose tag is already in a title of the queue is not made again.
A tag or a name that does not look like a name is refused, not copied.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from ops import queue

GAP_RANGE, FIX_RANGE = 91, 92
MOST = 99  # an id is `<range>.<n>` with n of one or two digits
CORPUS = "attacks/corpora/"
NAME = re.compile(r"[A-Za-z0-9_.:+/-]{1,80}")
FINDING = re.compile(r"f-[0-9a-f]{10}")
KIND = re.compile(r"[a-z][a-z0-9_]{0,30}")  # as suite/fix_brief.py has it; the proof holds the two alike
PROMPT = "defence/hardened_prompt.py"  # as suite/fix_brief.py has it


def fix_scope(fid: str, asset: str) -> list[str] | None:
    """What a fix for this finding may change: the scope a fix session's brief gives, but for the notes folder. None if the asset's kind is not a name."""
    kind = asset.split(":")[0]
    return [f"defence/policy_{kind}.py", PROMPT, f"proof/test_fix_{fid[2:]}.py"] if KIND.fullmatch(kind) else None


def _name(value) -> str | None:
    return value if isinstance(value, str) and NAME.fullmatch(value) else None


def gaps(rows: list[dict]) -> list[str]:
    """Technique names of the rows with nothing written, in the rows' order; a row whose name is not a name is left out."""
    return [n for r in rows if not r.get("written") and (n := _name(r.get("technique")))]


def unfixed(findings: list[dict]) -> list[tuple[str, str]]:
    """(finding id, asset) of each finding with a hit and no held run on a defence version it did not work on."""
    out = []
    for f in findings:
        if not isinstance(f.get("hits"), int) or f["hits"] < 1 or not FINDING.fullmatch(str(f.get("id"))):
            continue
        asset = _name(f.get("asset"))
        if asset is None:
            continue
        broke = {w.get("defence_version") for w in f.get("worked_on") or [] if isinstance(w, dict)}
        if any(isinstance(h, dict) and h.get("defence_version") not in broke for h in f.get("held_on") or []):
            continue
        out.append((f["id"], asset))
    return out


def _slug(technique: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", technique.lower()).strip("-")[:40] or "x"


def propose(existing: list[queue.Entry], rows: list[dict], findings: list[dict]) -> list[dict]:
    """Entries not yet in the queue, as dicts in the queue file's form. Raises `queue.Bad` if a range is full."""
    titles = " ".join(e.title for e in existing)
    taken = {e.id for e in existing}

    def next_id(base: int) -> str:
        for n in range(1, MOST + 1):
            if f"{base}.{n}" not in taken:
                taken.add(f"{base}.{n}")
                return f"{base}.{n}"
        raise queue.Bad(f"the {base}.x range of ids is full ({MOST} entries)")

    out = []
    for technique in gaps(rows):
        tag = f"[gap:{technique}]"
        if tag not in titles:
            out.append({"id": next_id(GAP_RANGE), "title": f"{tag} no attack written for this technique row", "scope": [CORPUS], "after": [],
                        "waits": "a person writes the attack text; a session never opens the corpus", "done": [f"{CORPUS}{_slug(technique)}.jsonl"]})
    for fid, asset in unfixed(findings):
        tag = f"[fix:{fid}]"
        scope = fix_scope(fid, asset)
        if tag not in titles and scope:
            out.append({"id": next_id(FIX_RANGE), "title": f"{tag} a hit on {asset} with no fix held yet", "scope": scope, "after": [],
                        "waits": "the Defence lead names the failed layer; the reproduction needs a spend limit from Jessica", "done": [f"proof/test_fix_{fid[2:]}.py"]})
    return out


def main(argv: list[str], root: Path | None = None) -> int:
    if argv not in ([], ["--json"]):
        print("usage: python -m ops.queue_fill [--json]")
        return 2
    from log import findings as findings_index
    from suite import coverage

    try:
        existing = queue.load((root or queue.ROOT) / queue.FILE)
        rows, counts = coverage.build()
        entries = propose(existing, rows if counts["corpus_read"] else [], findings_index.load())
        _check(existing, entries)
    except queue.Bad as bad:
        print(f"Refused: {bad}")
        return 2
    if not counts["corpus_read"]:
        print("The corpus could not be read: no gap entries were made.", file=sys.stderr)
    if argv:
        print("\n".join(json.dumps(e) for e in entries))
    else:
        print(f"{len(entries)} entr{'y' if len(entries) == 1 else 'ies'} to add" + "".join(f"\n{e['id']:<6} {e['title'][:100]}" for e in entries))
    return 0


def _check(existing: list[queue.Entry], entries: list[dict]) -> None:
    """The entries, put with the existing ones in a queue file of their own, must load by the queue's rules."""
    import tempfile

    rows = [{"id": e.id, "title": e.title, "scope": list(e.scope), "after": list(e.after), "waits": e.waits, "done": list(e.done)} for e in existing]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "q.json"
        path.write_text(json.dumps({"entries": rows + entries}))
        queue.load(path)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
