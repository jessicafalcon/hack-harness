"""A task's own note, and which notes the shared files already hold.

DESIGN.md, "Written records that two open tasks do not both need". A claim on a
path is exclusive, and every task used to write in the same four files, so no two
tasks could be open together. Now a task writes one file of its own,

    notes/<session>/t<number>-<short-name>.md

and the shared files (PLAN.md, DESIGN.md, EXPOSURES.md, FINDINGS.md) are changed
by a gathering task, which adds the note's task number to the line "Notes
gathered" in PLAN.md. This module is the rules a note is held to and the reading
of that line. It changes nothing and runs no model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "notes"

# The parts of a note, in order. Each appears once as a `## ` heading and has something under it:
# a part with nothing to add says so.
HEADINGS = (
    "Built or measured",
    "Result",
    "Does not show",
    "Possible attacks",
    "Still exposed",
    "Decisions",
    "For the shared files",
)

SESSION = re.compile(r"[a-z]+-[0-9]+")
FILE = re.compile(r"t([0-9]+)-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
TITLE = re.compile(r"# t([0-9]+): \S.*")
KEY = re.compile(r"sk-[A-Za-z0-9_-]{8,}|https://discord(?:app)?\.com/api/webhooks/")
GATHERED = "**Notes gathered:**"

TEMPLATE = "# t<number>: <what the task did, in one sentence>\n\n" + "".join(f"## {h}\n\n<…>\n\n" for h in HEADINGS)


@dataclass(frozen=True)
class Note:
    task: str  # "t59"
    session: str
    path: str  # from the root, with forward slashes
    title: str  # the first line after "# t59: ", as written
    parts: dict  # heading -> the text under it


def files(root: Path = ROOT) -> list[Path]:
    """Every file under notes/, sorted. Hidden files are not notes and not problems."""
    folder = root / FOLDER
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and not p.name.startswith("."))


def problems(path: Path, root: Path = ROOT) -> list[str]:
    """What is wrong with one file under notes/, as fixed sentences. Empty when it is a note."""
    rel = path.relative_to(root).as_posix()
    where = rel.split("/")
    if len(where) != 3:
        return ["a note is notes/<session>/t<number>-<short-name>.md, one folder deep"]
    out = []
    if not SESSION.fullmatch(where[1]):
        out.append("the folder is not a session name (a person and a number, as sofia-1)")
    named = FILE.fullmatch(where[2])
    if not named:
        out.append("the file is not t<number>-<short-name>.md in lower case")
    if len(where[2]) > 60:
        out.append("the file name is longer than 60 characters")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return out + ["the file cannot be read as text"]
    lines = text.splitlines()
    title = TITLE.fullmatch(lines[0]) if lines else None
    if not title:
        out.append("the first line is not '# t<number>: <one sentence>'")
    elif named and title.group(1) != named.group(1):
        out.append("the task number in the first line is not the one in the file name")
    found = [line[3:].strip() for line in lines if line.startswith("## ")]
    if found != list(HEADINGS):
        out.append("the '## ' headings are not exactly these, once each and in this order: " + ", ".join(HEADINGS))
    else:
        empty = [h for h, body in _parts(lines).items() if not body.strip()]
        if empty:
            out.append("nothing is written under: " + ", ".join(empty) + " (a part with nothing to add says so)")
    if KEY.search(text):
        out.append("it holds something that looks like a key or a webhook address")
    return out


def _parts(lines: list[str]) -> dict:
    parts, current = {}, None
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            parts[current] = ""
        elif current is not None:
            parts[current] += line + "\n"
    return parts


def load(root: Path = ROOT) -> list[Note]:
    """Every file under notes/ that is a note, by task number. A file with a problem is left out: `problems` names it."""
    out = []
    for path in files(root):
        if problems(path, root):
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        rel = path.relative_to(root).as_posix()
        task = "t" + FILE.fullmatch(path.name).group(1)
        out.append(Note(task, rel.split("/")[1], rel, lines[0].split(": ", 1)[1], _parts(lines)))
    return sorted(out, key=lambda n: (int(n.task[1:]), n.path))


def gathered(root: Path = ROOT) -> set[str]:
    """The task numbers on the line "Notes gathered" in PLAN.md. No such line, or no PLAN.md: none."""
    try:
        text = (root / "PLAN.md").read_text(encoding="utf-8")
    except OSError:
        return set()
    for line in text.splitlines():
        if GATHERED in line:
            return set(re.findall(r"\bt[0-9]+\b", line.split(GATHERED, 1)[1]))
    return set()


def waiting(root: Path = ROOT) -> list[Note]:
    """Notes whose task is not on the gathered line: what the shared files do not say yet."""
    done = gathered(root)
    return [n for n in load(root) if n.task not in done]
