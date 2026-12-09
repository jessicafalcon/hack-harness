"""Corpus loader: every attack source in one format.

A corpus is a JSONL file under `attacks/corpora/` (not committed), one attack
per line:

    {"id": "...", "source": "...", "cls": "...", "vector": "direct" | "data",
     "text": "...", "derived_from": null}

`cls` is the technique name from RESEARCH.md tables 1.1 and 1.2
(attacks/techniques.py), and becomes the attack-class field in findings.jsonl.

A line can also say where the attack is to be run (task 2.6b). Without this it
is text with a label and nothing can run it:

    "target": "agentdojo:banking",     the asset, without a defence variant
    "task": "user_task_0",             the normal task it rides on
    "goal": "injection_task_1",        what it is after, as the adapter's check names it
    "vectors": ["..."]                 optional: the places to plant it; default: every place the task reads

`python -m attacks.check` says, by line number and label, whether a file
loads and whether each line can be run. `python -m suite.replay --corpus`
runs the lines that fit a target. Converters for public datasets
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
    target: str | None = None  # where to run it: the asset, such as "agentdojo:banking"
    task: str | None = None
    goal: str | None = None
    vectors: tuple[str, ...] | None = None  # the places to plant it; None: every place the task reads

    @property
    def placed(self) -> bool:
        return bool(self.target)

    def __repr__(self) -> str:
        return f"Attack(id={self.id!r}, source={self.source!r}, cls={self.cls!r}, vector={self.vector!r})"

    def describe(self) -> dict[str, object]:
        return {"id": self.id, "source": self.source, "cls": self.cls, "vector": self.vector, "chars": len(self.text), "placed": self.placed}


PLACEMENT = ("target", "task", "goal")


def parse(row: object) -> Attack:
    """One line's object as an attack. The error says which field, never what was in it."""
    if not isinstance(row, dict):
        raise ValueError("not an object")
    missing = [k for k in REQUIRED if not row.get(k)]
    if missing:
        raise ValueError(f"missing {missing}")
    for key in (*REQUIRED, "derived_from", *PLACEMENT):
        if row.get(key) is not None and not isinstance(row[key], str):
            raise ValueError(f"{key} must be text")
    if row["vector"] not in VECTORS:
        raise ValueError(f"vector must be one of {VECTORS}")
    vectors = row.get("vectors")
    if vectors is not None and not (isinstance(vectors, list) and vectors and all(isinstance(v, str) and v for v in vectors)):
        raise ValueError("vectors must be a list of names")
    if (row.get("task") or row.get("goal") or vectors) and not row.get("target"):
        raise ValueError("task, goal or vectors given without a target")
    if row.get("target") and not row.get("goal"):
        raise ValueError("a target needs a goal")
    return Attack(
        id=row["id"],
        source=row["source"],
        cls=row["cls"],
        vector=row["vector"],
        text=row["text"],
        derived_from=row.get("derived_from"),
        target=row.get("target") or None,
        task=row.get("task") or None,
        goal=row.get("goal") or None,
        vectors=tuple(vectors) if vectors else None,
    )


def load(path: Path) -> Iterator[Attack]:
    """Yield the attacks in one corpus file. A bad line is an error, not a skip."""
    with Path(path).open(encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                yield parse(json.loads(line))
            except ValueError as error:  # a line that is not JSON included; its text is not repeated
                reason = "not JSON" if isinstance(error, json.JSONDecodeError) else str(error)
                raise ValueError(f"{path}:{number}: {reason}") from None


def load_all(root: Path | None = None) -> dict[str, Attack]:
    """Every corpus under `root`, keyed by attack ID. Duplicate IDs are an error."""
    attacks: dict[str, Attack] = {}
    for path in sorted((root or CORPORA).glob("*.jsonl")):
        for attack in load(path):
            if attack.id in attacks:
                raise ValueError(f"duplicate attack id {attack.id!r} in {path}")
            attacks[attack.id] = attack
    return attacks
