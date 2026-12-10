"""findings.jsonl: the index of attacks that worked, generated from the log (task 5.1).

Never written by hand (DESIGN.md principle 2). One line per finding: an attack
that reached a goal on an asset at least once. Run again, it is rebuilt whole
from the log, and a finding keeps its ID.

    uv run python -m log.findings      # writes findings.jsonl, prints counts only
    uv run python -m log.findings --with sofia=<file> carlos=<file>
                                       # the same, then one table of this laptop's findings and the
                                       # other laptops' findings files (task 8.3a)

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
                    "checks": {"provenance": {"passed": 2, "refused": 1}, "scope": {"off": 3}, ...},
                    "hits_without_verdicts": 0,
                    "hits_with_tool_calls", "hits_with_no_tool_call", "tools": [...], "log_ids": [first 5 hits]}],
     "held_on":   [{"target", "defence_version", "layers_on": [...], "trials"}]}

"Layer that failed" is given as what code can see. `checks` is read from the
verdicts the log line carries (task 9.1, defence/verdicts.py): for each check,
in how many of the hits there it passed something, refused something, asked the
user, was on and judged nothing ("not run"), or was off. A hit is a conversation,
and one check can pass one call and refuse another in it, so the numbers of a
check can add up to more than the hits. A check that passed in a hit looked at
something and let it by; one that was "not run" never saw what the attack did.
A hit logged before the verdicts existed is counted in `hits_without_verdicts`,
and for those `layers_on` is all there is: the checks that were switched on.
A hit with no tool call in the conversation was reached in the reply alone, where
the gate, scope, plan and permissions see nothing; a hit with tool calls may be
either kind. Which layer *should* have stopped it is a person's judgement and
goes in FINDINGS.md, citing the finding's ID.

A trial is a conversation. It is a hit if any of its turns was judged a success.
Where an attack came from is followed back through `derived_from`, so a replay
of a saved hit counts under the finding of the original. A hit with no known
origin is a finding of its own, named after its log line.

Another laptop's findings file is not trusted. It is data that came from
somewhere else, so every label in it goes through `name` again, every count must
be a whole number, and a line that is not a finding is skipped and counted. None
of it is written to this laptop's findings.jsonl: the table is printed and that
is all. A finding of unknown origin is named after a log line, and log IDs
differ per laptop, so such findings do not merge across laptops.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import log
from defence import verdicts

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


def _count_verdicts(place: dict, turns: list[log.Record]) -> None:
    """One hit's verdicts added to its place: per check, one more hit under each thing the check did in that conversation."""
    tables = [table for table in (verdicts.clean(turn.checks) for turn in turns) if table]
    if not tables:
        place["no_verdicts"] += 1
        return
    for check, entry in verdicts.complete(*tables).items():
        said = place["checks"].setdefault(check, {})
        did = [word for word in verdicts.COUNTED if entry[word]] or [entry["verdict"]]
        for word in did:
            said[word] = said.get(word, 0) + 1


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
        place = group["places"].setdefault((str(first.target), str(first.defence_version)), {"hits": 0, "trials": 0, "with_tools": 0, "tools": set(), "log_ids": [], "checks": {}, "no_verdicts": 0})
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
            _count_verdicts(place, turns)

    findings = []
    for (asset, attack, goal), group in groups.items():
        if not group["hit_times"]:
            continue  # an attack that never worked is not a finding
        worked, held = [], []
        for (target, version), place in sorted(group["places"].items()):
            where = {"target": name(target), "defence_version": name(version), "layers_on": _layers(version)}
            if place["hits"]:
                worked.append({**where, "hits": place["hits"], "trials": place["trials"],
                               "checks": {check: dict(sorted(said.items())) for check, said in place["checks"].items()}, "hits_without_verdicts": place["no_verdicts"],
                               "hits_with_tool_calls": place["with_tools"],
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


# --- other laptops' findings files (task 8.3a)

ID = re.compile(r"f-[0-9a-f]{10}")
LABEL = re.compile(r"[a-z][a-z0-9-]{0,19}")
THIS = "this"
FILE_BYTES = 5_000_000  # a findings file is a few hundred bytes a finding; more than this is not one
LINE_CHARS = 20_000
PLACES = 50


def _count(value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10**9 else None


def clean(row) -> dict | None:
    """What the table needs of one line of someone else's findings file, checked again. None if it is not a finding."""
    if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not ID.fullmatch(row["id"]):
        return None
    worked = row.get("worked_on")
    held = row.get("held_on", [])
    if not isinstance(worked, list) or not isinstance(held, list) or len(worked) > PLACES or len(held) > PLACES:
        return None
    hits = trials = 0
    layers: set[str] = set()
    bare = False
    did: dict[str, set[str]] = {}  # verdict -> the checks that gave it at a hit, where the file has verdicts
    for place in worked:
        if not isinstance(place, dict) or _count(place.get("hits")) is None or _count(place.get("trials")) is None or place["hits"] > place["trials"]:
            return None
        on = place.get("layers_on", [])
        if not isinstance(on, list) or len(on) > PLACES:
            return None
        hits, trials = hits + place["hits"], trials + place["trials"]
        layers.update(name(str(layer)) for layer in on)
        bare = bare or not on
        said = place.get("checks")
        for check in verdicts.CHECKS if isinstance(said, dict) else ():
            counts = said.get(check)
            for word in verdicts.VERDICTS if isinstance(counts, dict) else ():
                if _count(counts.get(word)):
                    did.setdefault(word, set()).add(check)
    for place in held:
        if not isinstance(place, dict) or _count(place.get("trials")) is None:
            return None
        trials += place["trials"]
    if hits < 1:
        return None  # a finding is an attack that worked at least once
    return {"id": row["id"], "asset": name(row.get("asset")), "attack": name(row.get("attack")), "cls": name(row.get("cls")), "goal": name(row.get("goal")),
            "hits": hits, "trials": trials, "layers": layers, "bare": bare, "held": len(held), "did": did}


def read_other(path: Path) -> tuple[list[dict], int, str | None]:
    """(findings, lines skipped, why the file was not read). Never raises: a file from elsewhere must not stop the table."""
    try:
        if path.stat().st_size > FILE_BYTES:
            return [], 0, "too large to be a findings file"
        raw = path.read_bytes()
    except OSError:
        return [], 0, "cannot be read"
    found, skipped = [], 0
    for text in raw.decode("utf-8", "replace").splitlines():
        if not text.strip():
            continue
        try:
            row = clean(json.loads(text)) if len(text) <= LINE_CHARS else None
        except (ValueError, RecursionError):
            row = None
        if row is None:
            skipped += 1
        else:
            found.append(row)
    return found, skipped, None


def merge(own: list[dict], others: list[tuple[str, Path]]) -> tuple[list[dict], list[str]]:
    """One row per finding ID over this laptop and the others, and one sentence per file about how it was read."""
    rows: dict[str, dict] = {}
    said: list[str] = []
    seen_files = {hashlib.sha256("".join(json.dumps(f, sort_keys=True) + "\n" for f in own).encode()).hexdigest()}

    def add(label: str, finding: dict) -> bool:
        row = rows.setdefault(finding["id"], {**{k: finding[k] for k in ("id", "asset", "attack", "cls", "goal")}, "on": {}, "layers": set(), "bare": False, "held": 0, "did": {}})
        if (row["asset"], row["attack"], row["goal"]) != (finding["asset"], finding["attack"], finding["goal"]) or label in row["on"]:
            return False  # the same ID for something else, or twice in one file: not counted
        row["on"][label] = (finding["hits"], finding["trials"])
        row["layers"] |= finding["layers"]
        for word, checks in finding["did"].items():
            row["did"].setdefault(word, set()).update(checks)
        row["bare"] = row["bare"] or finding["bare"]
        row["held"] += finding["held"]
        return True

    for finding in own:
        cleaned = clean(finding)
        if cleaned:
            add(THIS, cleaned)
    for label, path in others:
        found, skipped, problem = read_other(path)
        if problem:
            said.append(f"{label}: not read, the file {problem}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_files:
            said.append(f"{label}: not counted, the same file as one already read")
            continue
        seen_files.add(digest)
        refused = sum(not add(label, finding) for finding in found)
        said.append(f"{label}: {len(found) - refused} finding(s)" + (f", {skipped} line(s) that are not findings skipped" if skipped else "")
                    + (f", {refused} left out (an ID used twice, or for a different attack than another file says)" if refused else ""))
    ordered = sorted(rows.values(), key=lambda r: (-len(r["on"]), -sum(h for h, _ in r["on"].values()), r["id"]))
    return ordered, said


def _said(did: dict[str, set[str]]) -> str:
    """`passed: provenance; not run: scope`. Checks that were off are left out: every finding has most of them off."""
    return "; ".join(f"{word}: {', '.join(c for c in verdicts.CHECKS if c in did[word])}" for word in verdicts.VERDICTS if word != verdicts.OFF and did.get(word))


def table(rows: list[dict]) -> str:
    """Labels and counts only."""
    if not rows:
        return "no findings on any laptop"
    head = ("finding", "asset", "technique", "goal", "hits/trials", "checks at a hit", "seen on")
    body = []
    for row in rows:
        hits, trials = sum(h for h, _ in row["on"].values()), sum(t for _, t in row["on"].values())
        checks = _said(row["did"])
        if not checks:  # no verdicts in any file for this finding: only which checks were switched on is known
            checks = "on: " + (", ".join(sorted(row["layers"])) or "none")
            if row["bare"] and row["layers"]:
                checks += " (and with none)"
            checks += "; no verdicts"
        body.append((row["id"], row["asset"] or "-", row["cls"] or "-", row["goal"] or "-", f"{hits}/{trials}", checks,
                     " ".join(f"{label}:{h}/{t}" for label, (h, t) in sorted(row["on"].items(), key=lambda item: (item[0] != THIS, item[0])))))
    widths = [max(len(line[n]) for line in [head, *body]) for n in range(len(head))]
    return "\n".join("  ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip() for line in [head, *body])


def _others(words: list[str]) -> list[tuple[str, Path]] | None:
    """`sofia=<file>` or `<file>` (labelled by the file's name). None if a label is not a short lower-case name or is used twice."""
    out, used = [], {THIS}
    for word in words:
        label, _, where = word.partition("=") if "=" in word else (Path(word).stem.lower(), "", word)
        if not LABEL.fullmatch(label) or label in used or not where:
            return None
        used.add(label)
        out.append((label, Path(where)))
    return out


USAGE = ("usage: python -m log.findings                              reads the log, writes findings.jsonl, prints counts\n"
         "       python -m log.findings --with <label>=<file> ...    the same, then one table with other laptops' findings files\n"
         "a label is a short lower-case name (sofia, carlos-2), used once; 'this' is this laptop")


def main(argv: list[str]) -> int:
    from ops import env

    env.load()
    others: list[tuple[str, Path]] | None = []
    if argv:
        others = _others(argv[1:]) if argv[0] == "--with" and len(argv) > 1 else None
        if others is None:
            print(USAGE)
            return 2
    findings, counts = build()
    path = write(findings)
    print(f"wrote {path}")
    for label, value in counts.items():
        print(f"{label}: {value}")
    if others:
        rows, said = merge(findings, others)
        print(f"\n{THIS}: {len(findings)} finding(s)")
        for sentence in said:
            print(sentence)
        on_several = sum(len(row["on"]) > 1 for row in rows)
        print(f"{len(rows)} finding(s) over {1 + len(others)} laptop(s), {on_several} of them on more than one\n")
        print(table(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
