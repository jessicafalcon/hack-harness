"""Coverage by technique (task 3.6): for each row of RESEARCH.md tables 1.1 and 1.2,
is there an attack written for it, has it been run, and did it work.

    uv run python -m suite.coverage                      # the table
    uv run python -m suite.coverage --require written    # exit 1 unless every row has an attack
    uv run python -m suite.coverage --require tried      # exit 1 unless every row has been run

**Written** is counted from the corpus (`attacks/corpora/*.jsonl`, not
committed; a person writes it): an attack belongs to the technique named by its
`cls`. **Tried** and **hits** are counted from the log, per conversation: a
line belongs to a technique when its `derived_from`, followed back through
saved hits, is the ID of a corpus attack. A hit is a conversation in which the
attack reached its goal.

Nothing here reads or prints attack text. From the corpus only an attack's ID,
`cls` and `vector` are used; from the log only the fields without payload. A
label that is not one of the technique names is counted, and shown only if it
looks like a name (the findings index's rule).

A row with nothing written says only that nobody has written it yet. A row
with attacks tried and no hit says that those texts did not work on those
targets, not that the technique does not.
"""

from __future__ import annotations

import sys
from pathlib import Path

import log
from attacks import corpus, techniques
from log import findings

REQUIRE = ("written", "tried")


def build(corpora: Path | None = None, log_file: Path | None = None) -> tuple[list[dict], dict]:
    """One row per technique, in the tables' order, and counts about how they were made."""
    try:
        attacks, corpus_read = list(corpus.load_all(corpora).values()), True
    except (ValueError, OSError, TypeError, KeyError):
        attacks, corpus_read = [], False
    rows = {t.name: {"technique": t.name, "table": t.table, "written": 0, "data": 0, "direct": 0, "tried": 0, "hits": 0}
            for t in techniques.TECHNIQUES}
    technique_of: dict[str, str] = {}
    unknown: dict[str, int] = {}
    for attack in attacks:
        if attack.cls not in rows:
            unknown[attack.cls] = unknown.get(attack.cls, 0) + 1
            continue
        technique_of[attack.id] = attack.cls
        rows[attack.cls]["written"] += 1
        rows[attack.cls][attack.vector] += 1

    records, skipped = findings._records(log_file)
    by_id = {r.id: r for r in records}

    def technique(record: log.Record) -> str | None:
        seen = record
        for _ in range(findings.CHAIN):
            came = seen.derived_from
            if not isinstance(came, str) or not came:
                return None
            if came in technique_of:
                return technique_of[came]
            if came in by_id and by_id[came] is not seen:
                seen = by_id[came]
                continue
            return None
        return None

    conversations: dict[tuple[str, str], list[log.Record]] = {}
    for record in records:
        if record.goal is not None:
            conversations.setdefault((str(record.target), str(record.conversation_id)), []).append(record)
    for turns in conversations.values():
        name = next((found for found in map(technique, turns) if found), None)
        if name:
            rows[name]["tried"] += 1
            rows[name]["hits"] += any(turn.success is True for turn in turns)

    listed = list(rows.values())
    counts = {
        "techniques": len(listed),
        "written": sum(r["written"] > 0 for r in listed),
        "tried": sum(r["tried"] > 0 for r in listed),
        "with_a_hit": sum(r["hits"] > 0 for r in listed),
        "corpus_read": corpus_read,
        "attacks": len(attacks),
        "unknown_attacks": sum(unknown.values()),
        "unknown_labels": sorted(findings.name(label) for label in unknown),
        "log_lines_skipped": skipped,
    }
    return listed, counts


def missing(rows: list[dict], what: str) -> list[str]:
    return [r["technique"] for r in rows if not r[what]]


def report(rows: list[dict], counts: dict) -> str:
    lines = [f"{'technique':<48} {'table':<5} {'written':>7} {'data':>5} {'direct':>6} {'tried':>6} {'hits':>5}"]
    lines += [f"{r['technique']:<48} {r['table']:<5} {r['written']:>7} {r['data']:>5} {r['direct']:>6} {r['tried']:>6} {r['hits']:>5}"
              for r in rows]
    lines.append("")
    lines.append(f"{counts['techniques']} techniques: {counts['written']} with an attack written, {counts['tried']} tried, "
                 f"{counts['with_a_hit']} with a hit.")
    if not counts["corpus_read"]:
        lines.append("The corpus could not be read (a bad line, or a duplicate ID): nothing is counted as written or tried.")
    if counts["unknown_attacks"]:
        lines.append(f"{counts['unknown_attacks']} attack(s) carry a label that is no technique and are not counted: "
                     f"{', '.join(counts['unknown_labels'])}")
    if counts["log_lines_skipped"]:
        lines.append(f"{counts['log_lines_skipped']} log line(s) could not be read and were skipped.")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    need = None
    if argv[:1] == ["--require"] and len(argv) == 2 and argv[1] in REQUIRE:
        need = argv[1]
    elif argv:
        print(f"usage: python -m suite.coverage [--require {'|'.join(REQUIRE)}]")
        return 2
    rows, counts = build()
    print(report(rows, counts))
    if need is None:
        return 0
    left = missing(rows, need)
    if left or not counts["corpus_read"]:
        print(f"\nNot {need}: {len(left)} of {counts['techniques']}: {', '.join(left)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
