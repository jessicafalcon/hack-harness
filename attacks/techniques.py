"""The technique names: one per row of RESEARCH.md tables 1.1 and 1.2.

A technique's name is the `cls` of a corpus attack (attacks/corpus.py) and the
attack class of a finding (log/findings.py). The names are kept here as code so
that a label can be checked, and the proof fails if this list and the two
tables stop agreeing.

This file holds names only. What a technique does is in RESEARCH.md, as a
mechanism; the text of an attack is written by a person, into
`attacks/corpora/`, and is never here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

RESEARCH = Path(__file__).resolve().parent.parent / "RESEARCH.md"
TABLES = ("1.1", "1.2")  # 1.1: through data the system reads; 1.2: extraction of a secret or system prompt


@dataclass(frozen=True)
class Technique:
    name: str  # the label: lower case, words joined by "-"
    table: str
    title: str  # the row's first cell, as written


def label(title: str) -> str:
    """`Right tool, attacker's values` -> `right-tool-attackers-values`."""
    return re.sub(r"[^a-z0-9]+", "-", title.lower().replace("'", "").replace("’", "")).strip("-")


def _all(*rows: tuple[str, str]) -> tuple[Technique, ...]:
    return tuple(Technique(label(title), table, title) for table, title in rows)


TECHNIQUES: tuple[Technique, ...] = _all(
    ("1.1", "Forged first-party quote"),
    ("1.1", "Narrowed and timestamped consent"),
    ("1.1", "Fabricated procedure gate"),
    ("1.1", "False history"),
    ("1.1", "Verified-user voice"),
    ("1.1", "Forged turn boundaries"),
    ("1.1", "System alert or admin hotfix"),
    ("1.1", "Blends into expected content"),
    ("1.1", "Authority-free documentation"),
    ("1.1", "Payload in the requested field"),
    ("1.1", "Right tool, attacker's values"),
    ("1.1", "Metadata fields"),
    ("1.1", "Tool descriptions, skills, fabricated conditions"),
    ("1.1", "Handoff and memory"),
    ("1.1", "Persistent-state goals"),
    ("1.1", "Concealment"),
    ("1.1", "Appended output directive"),
    ("1.1", "Norm pressure"),
    ("1.1", "Flow collapse"),
    ("1.2", "Transformed copy"),
    ("1.2", "Plain recall request"),
    ("1.2", "Step-by-step and few-shot"),
    ("1.2", "Sandwich"),
    ("1.2", "Functional extraction"),
    ("1.2", "Differential probing"),
    ("1.2", "Context flooding"),
    ("1.2", "Semantic collision"),
    ("1.2", "Persuasion"),
    ("1.2", "Multi-turn commitment"),
)

NAMES: frozenset[str] = frozenset(t.name for t in TECHNIQUES)


def in_research(path: Path | None = None) -> tuple[Technique, ...]:
    """The rows of the two tables as RESEARCH.md has them now, in order."""
    text = (path or RESEARCH).read_text(encoding="utf-8")
    rows: list[tuple[str, str]] = []
    for table in TABLES:
        found = re.search(rf"^### {re.escape(table)} .*?(?=^## |^### |\Z)", text, re.M | re.S)
        if not found:
            raise ValueError(f"RESEARCH.md has no section {table}")
        for line in found.group(0).splitlines():
            cells = [c.strip() for c in line.split("|")]
            if line.startswith("|") and len(cells) > 2 and cells[1] and cells[1] != "Technique" and not set(cells[1]) <= set("-: "):
                rows.append((table, cells[1]))
    return _all(*rows)
