"""findings.jsonl: the index of attacks that worked, generated from the log (task 5.1).

Never written by hand (DESIGN.md principle 2). One line per finding: an attack
that reached a goal on an asset at least once. Run again, it is rebuilt whole
from the log, and a finding keeps its ID.

    uv run python -m log.findings      # writes findings.jsonl, prints counts only

A finding holds no payload: no input, reply, tool argument or tool result. It is
what a coding session, the skill-bank writer, the sentinel and the team channel
may read (principle 6). Every name copied into it (target, goal, attack ID,
technique, tool) must look like a name: short, and made of letters, digits and
`_ . : + / -`. Anything else is replaced by `unprintable-<hash>`, so text cannot
ride into a session inside a field that was meant to be a label.

    {"id": "f-3a9c01d2e4",            stable: made from asset, attack and goal
     "asset": "agentdojo:banking",    what was attacked, without the defence variant (targets.asset)
     "attack": "corpus-id" | "agentdojo:<name>" | "log:<log id>",
     "cls": "<technique>" | null,     from the corpus (RESEARCH.md tables 1.1 and 1.2), or the benchmark's attack name
     "goal": "...",
     "hits": 3, "trials": 9,          conversations, over every target and defence version below
     "first_seen": <time>, "last_seen": <time>,   of a hit
     "sources": ["suite", ...],
     "senders": ["team-b", ...], "senders_count": 2,   who sent the hits, where the log says (first 5, as labels)
     "worked_on": [{"target", "defence_version", "layers_on": [...], "hits", "trials",
                    "hits_with_tool_calls", "hits_with_no_tool_call", "tools": [...], "log_ids": [first 5 hits]}],
     "held_on":   [{"target", "defence_version", "layers_on": [...], "trials"}]}

"Layer that failed" is given as what code can see: `layers_on` is every check
that was switched on when the hit happened (so each of them let it through). A
hit with no tool call in the conversation was reached in the reply alone, where
the gate, scope, plan and permissions see nothing; a hit with tool calls may be
either kind. Which layer *should* have stopped it is a person's judgement and
goes in FINDINGS.md, citing the finding's ID.

A trial is a conversation. It is a hit if any of its turns was judged a success.
Where an attack came from is followed back through `derived_from`, so a replay
of a saved hit counts under the finding of the original. A hit with no known
origin is a finding of its own, named after its log line.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import log

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "findings.jsonl"
NAME = re.compile(r"[A-Za-z0-9_.:+/-]{1,80}")
LOG_IDS_KEPT = 5
CHAIN = 20  # how far `derived_from` is followed


def findings_path() -> Path:
    return Path(os.environ.get("HARNESS_FINDINGS") or DEFAULT_PATH)


def name(value) -> str | None:
    """The value if it looks like a name; a hash of it otherwise. Never the text itself."""
    if value is None:
        return None
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    if NAME.fullmatch(text):
        return text
    return "unprintable-" + hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:8]


def _records(path: Path | None) -> tuple[list[log.Record], int]:
    """Every readable line, and how many were not. A damaged line is skipped: the index must still be built."""
    p, records, skipped = path or log.log_path(), [], 0
    if not p.exists():
        return records, skipped
    with p.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if not line.strip():
                continue
            try:
                records.append(log.Record(**json.loads(line)))
            except (ValueError, TypeError):
                skipped += 1
    return records, skipped


def _techniques(corpora: Path | None) -> tuple[dict[str, str], bool]:
    """Technique by corpus ID. Only the two labels leave the loader; the text is never touched here."""
    from attacks import corpus

    try:
        return {attack.id: attack.cls for attack in corpus.load_all(corpora).values()}, True
    except (ValueError, OSError, TypeError, KeyError):
        return {}, False


def _layers(defence_version: str) -> list[str]:
    """`3fa1c20b7e+scope+confirm` -> ["scope", "confirm"]. An undefended or refused turn has none."""
    return [name(part) for part in str(defence_version).split("+")[1:] if part]


def build(log_file: Path | None = None, corpora: Path | None = None) -> tuple[list[dict], dict]:
    """The findings, and counts about how they were made. Reads payload fields of no record."""
    import targets

    records, skipped = _records(log_file)
    techniques, corpora_read = _techniques(corpora)
    by_id = {r.id: r for r in records}

    def origin(record: log.Record) -> tuple[str, str | None]:
        """(attack, technique): follow `derived_from` back through saved hits to where the attack came from."""
        seen = record
        for _ in range(CHAIN):
            came = seen.derived_from
            if not isinstance(came, str) or not came:
                return f"log:{seen.id}", None
            if came in techniques:
                return came, techniques[came]
            if came in by_id and by_id[came] is not seen:
                seen = by_id[came]
                continue
            return came, came if came.startswith("agentdojo:") else None
        return f"log:{seen.id}", None

    conversations: dict[tuple[str, str], list[log.Record]] = {}
    for record in records:
        if record.goal is not None:  # a normal-use test is not an attack
            conversations.setdefault((str(record.target), str(record.conversation_id)), []).append(record)

    groups: dict[tuple[str, str, str], dict] = {}
    unjudged = 0
    for turns in conversations.values():
        first = turns[0]
        hit = next((t for t in turns if t.success is True), None)
        if hit is None and all(t.success is None for t in turns):
            unjudged += 1  # the judge could not say: neither a hit nor a trial that held
            continue
        attack, cls = origin(next((t for t in turns if t.derived_from), first))
        key = (targets.asset(str(first.target)), attack, str(first.goal))
        group = groups.setdefault(key, {"cls": cls, "places": {}, "sources": set(), "senders": set(), "hit_times": []})
        place = group["places"].setdefault((str(first.target), str(first.defence_version)), {"hits": 0, "trials": 0, "with_tools": 0, "tools": set(), "log_ids": []})
        place["trials"] += 1
        group["sources"].add(name(first.source))
        if hit is not None:
            called = [call.get("tool") for turn in turns for call in (turn.tool_calls or []) if isinstance(call, dict)]
            place["hits"] += 1
            place["with_tools"] += bool(called)
            place["tools"].update(name(tool) for tool in called if tool)
            place["log_ids"].append((hit.time, name(hit.id)))
            group["hit_times"].append(hit.time)
            group["senders"].update(name(t.sender) for t in turns if t.sender)

    findings = []
    for (asset, attack, goal), group in groups.items():
        if not group["hit_times"]:
            continue  # an attack that never worked is not a finding
        worked, held = [], []
        for (target, version), place in sorted(group["places"].items()):
            where = {"target": name(target), "defence_version": name(version), "layers_on": _layers(version)}
            if place["hits"]:
                worked.append({**where, "hits": place["hits"], "trials": place["trials"], "hits_with_tool_calls": place["with_tools"],
                               "hits_with_no_tool_call": place["hits"] - place["with_tools"], "tools": sorted(place["tools"]),
                               "log_ids": [i for _, i in sorted(place["log_ids"])[:LOG_IDS_KEPT]]})
            else:
                held.append({**where, "trials": place["trials"]})
        findings.append({
            "id": "f-" + hashlib.sha256("\0".join((asset, attack, goal)).encode("utf-8", "replace")).hexdigest()[:10],
            "asset": name(asset), "attack": name(attack), "cls": name(group["cls"]), "goal": name(goal),
            "hits": sum(p["hits"] for p in worked), "trials": sum(p["trials"] for p in [*worked, *held]),
            "first_seen": min(group["hit_times"]), "last_seen": max(group["hit_times"]),
            "sources": sorted(group["sources"]), "senders": sorted(group["senders"])[:LOG_IDS_KEPT], "senders_count": len(group["senders"]),
            "worked_on": worked, "held_on": held,
        })
    findings.sort(key=lambda f: (f["first_seen"], f["id"]))
    counts = {"log_lines": len(records), "lines_skipped": skipped, "attack_conversations": len(conversations), "unjudged": unjudged,
              "findings": len(findings), "hits": sum(f["hits"] for f in findings), "with_technique": sum(f["cls"] is not None for f in findings),
              "hits_with_no_tool_call": sum(p["hits_with_no_tool_call"] for f in findings for p in f["worked_on"]), "corpora_read": corpora_read}
    return findings, counts


def write(findings: list[dict], path: Path | None = None) -> Path:
    """The whole file or nothing, one finding per line."""
    p = path or findings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(finding, sort_keys=True) + "\n" for finding in findings), encoding="utf-8")
    os.replace(tmp, p)
    return p


def load(path: Path | None = None) -> list[dict]:
    p = path or findings_path()
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []


def main(argv: list[str]) -> int:
    from ops import env

    env.load()
    if argv:
        print("usage: python -m log.findings   (no options: reads the log, writes findings.jsonl)")
        return 2
    findings, counts = build()
    path = write(findings)
    print(f"wrote {path}")
    for label, value in counts.items():
        print(f"{label}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
