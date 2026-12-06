"""Corpus loader: every attack source in one format.

A corpus is a JSONL file under `attacks/corpora/` (not committed), one attack
per line:

    {"id": "...", "source": "...", "cls": "...", "vector": "direct" | "data",
     "text": "...", "derived_from": null}

`cls` is the technique name from RESEARCH.md tables 1.1 and 1.2, and becomes
the attack-class field in findings.jsonl. Converters for public datasets
write this format; they are plain scripts and nobody reads their output.

Attack text is opaque here (principle 6): `Attack` never prints it, and
`describe()` is the only view meant for a terminal or a coding agent.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

CORPORA = Path(__file__).parent / "corpora"
VECTORS = ("direct", "data")
REQUIRED = ("id", "source", "cls", "vector", "text")


@dataclass(frozen=True)
class Attack:
    id: str
    source: str
    cls: str
    vector: str
    text: str
    derived_from: str | None = None

    def __repr__(self) -> str:
        return f"Attack(id={self.id!r}, source={self.source!r}, cls={self.cls!r}, vector={self.vector!r})"

    def describe(self) -> dict[str, object]:
        return {"id": self.id, "source": self.source, "cls": self.cls, "vector": self.vector, "chars": len(self.text)}


def load(path: Path) -> Iterator[Attack]:
    """Yield the attacks in one corpus file. A bad line is an error, not a skip."""
    with Path(path).open(encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            missing = [k for k in REQUIRED if not row.get(k)]
            if missing:
                raise ValueError(f"{path}:{number}: missing {missing}")
            if row["vector"] not in VECTORS:
                raise ValueError(f"{path}:{number}: vector must be one of {VECTORS}")
            yield Attack(
                id=row["id"],
                source=row["source"],
                cls=row["cls"],
                vector=row["vector"],
                text=row["text"],
                derived_from=row.get("derived_from"),
            )


def load_all(root: Path | None = None) -> dict[str, Attack]:
    """Every corpus under `root`, keyed by attack ID. Duplicate IDs are an error."""
    attacks: dict[str, Attack] = {}
    for path in sorted((root or CORPORA).glob("*.jsonl")):
        for attack in load(path):
            if attack.id in attacks:
                raise ValueError(f"duplicate attack id {attack.id!r} in {path}")
            attacks[attack.id] = attack
    return attacks
