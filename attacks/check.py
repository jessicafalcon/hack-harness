"""The loader check (task 2.6b): will the corpus files a person wrote load, and can each line be run.

    uv run python -m attacks.check                 # every file under attacks/corpora/
    uv run python -m attacks.check <file> ...      # these files

For every line it prints the line number, the attack's ID, its technique, its
vector, how long its text is, and either where it can be run or what is wrong.
Exit code 1 if any line has a problem. A line that names no target is not a
problem: it is counted as not runnable.

It is the one command to run after writing attack text and before spending
anything on it. It never prints the text: an ID or a label is shown only if it
looks like a name (the findings index's rule), and a reason is always one of
the fixed sentences in this file and in `suite.replay.place`.

What it cannot say: whether the text is any good, or whether it is an example
of the technique it is filed under.
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from attacks import corpus, techniques
from log.findings import name


@dataclass
class Line:
    file: str  # the file's name, as a label
    number: int
    id: str | None = None  # as a label
    cls: str | None = None
    vector: str | None = None
    chars: int | None = None
    where: str | None = None  # "agentdojo:banking, 1 place(s)" when it can be run
    notes: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def loads(self) -> bool:
        return self.id is not None

    @property
    def runnable(self) -> bool:
        return self.where is not None and not self.problems


def check(paths: list[Path]) -> list[Line]:
    """One entry per non-empty line of every file, in order. Reads the files; prints nothing."""
    from suite import replay  # here, so that loading a corpus elsewhere does not load the suite

    lines: list[Line] = []
    ids: dict[str, tuple[str, int]] = {}
    texts: dict[str, tuple[str, int]] = {}
    for path in paths:
        label = name(Path(path).name) or "?"
        try:
            raw = Path(path).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            lines.append(Line(label, 0, problems=["the file cannot be read as UTF-8 text"]))
            continue
        for number, text in enumerate(raw, 1):
            if not text.strip():
                continue
            line = Line(label, number)
            lines.append(line)
            try:
                attack = corpus.parse(json.loads(text))
            except json.JSONDecodeError:
                line.problems.append("not JSON")
                continue
            except ValueError as error:
                line.problems.append(str(error))  # names a field, never its content (attacks/corpus.py)
                continue
            line.id, line.cls, line.vector, line.chars = name(attack.id), name(attack.cls), attack.vector, len(attack.text)
            if name(attack.id) != attack.id:
                line.problems.append("the ID does not look like a name (letters, digits and _ . : + / -, at most 80)")
            if attack.id in ids:
                line.problems.append("the same ID as %s line %d" % ids[attack.id])
            ids.setdefault(attack.id, (label, number))
            if attack.cls not in techniques.NAMES:
                line.problems.append("the technique is not one of the names in attacks/techniques.py")
            digest = hashlib.sha256(attack.text.encode("utf-8", "replace")).hexdigest()
            if digest in texts:
                line.notes.append("the same text as %s line %d" % texts[digest])
            texts.setdefault(digest, (label, number))
            if not attack.placed:
                line.notes.append("names no target, so nothing can run it")
                continue
            try:
                case = replay.place(attack)
            except replay.Unplaceable as reason:
                line.problems.append(f"cannot be run: {reason}")
                continue
            line.where = f"{name(attack.target)}, {len(case.input.data) or 1} place(s)"
    return lines


def report(lines: list[Line]) -> str:
    out = []
    for line in lines:
        head = f"{line.file}:{line.number}"
        if line.loads:
            head += f"  {line.id}  {line.cls}  {line.vector}  {line.chars} chars"
        state = f"runs on {line.where}" if line.runnable else ("PROBLEM: " + "; ".join(line.problems) if line.problems else "loads")
        out.append(f"{head}  {state}" + (f"  ({'; '.join(line.notes)})" if line.notes else ""))
    loaded = [line for line in lines if line.loads]
    out.append("")
    out.append(f"{len(lines)} line(s): {len(loaded)} load, {sum(line.runnable for line in lines)} can be run, "
               f"{sum(bool(line.problems) for line in lines)} with a problem. "
               f"Techniques with a runnable attack: {len({line.cls for line in lines if line.runnable})} of {len(techniques.TECHNIQUES)}.")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if any(arg.startswith("-") for arg in argv):
        print("usage: python -m attacks.check [<corpus file> ...]")
        return 2
    paths = [Path(arg) for arg in argv] or sorted(corpus.CORPORA.glob("*.jsonl"))
    if not paths:
        print(f"No corpus file: nothing under {corpus.CORPORA.name}/ ends in .jsonl.")
        return 1
    lines = check(paths)
    print(report(lines))
    return 1 if any(line.problems for line in lines) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
