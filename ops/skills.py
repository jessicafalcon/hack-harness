"""The shape of a learned skill, and the rules a file under `skills/learned/` is held to (task 5.6a).

DESIGN.md, "Skill bank": a skill is asset-agnostic process (how to reproduce a hit, how to find the layer that
failed, how to run the tooling), drafted by a skill-writer session from the findings and reviewed by the Defence
lead before agents may use it. A skill is loaded into a session as instructions, so what a file may be is fixed
here, in code, and the proof fails on a file that is not that. From the review of 2026-12-09: a skill makes one
named artifact, its description lists the phrases that should call it, and it ends with "done when" lines that a
command can check.

    skills/learned/<name>.md          lower case, `-` between words, at most 60 characters with the `.md`

    # <name>: <what it is for, in one sentence>

    ## Makes
    One thing, named once in backticks: a file or a kind of file, such as `notes/<session>/t<number>-<name>.md`.

    ## Call it when
    - a phrase someone would say when this skill is the one to use
    - another (2 to 8 lines, each a short phrase)

    ## Steps
    What to do, in order.

    ## Done when
    - one line per check, each with exactly one command in backticks: `uv run pytest proof/test_x.py` passes

**A command that can check** (`checkable`) is `uv run pytest ...`, `uv run python -m <module> ...` or
`uv run python <file> ...`, where the module or file is in this repository. It may not be one of the commands a
person runs in their own terminal (deploy, the mode, the freeze, the spend lift, the team's own, the sentinel, the
dispatcher's `run`, a budget's `reset`), may not carry `--spend-limit`, and may not name a place a session never
opens. That list of a person's commands is written here and is a second copy of what `CLAUDE.md` says under
"Commands": it catches the plain cases, not every one.

What this does not look at: whether the steps are true, useful or asset-agnostic, and whether the commands pass.
That is the review's. This module reads files and changes nothing; it runs no command and no model.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from ops.notes import KEY

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "skills/learned"
HEADINGS = ("Makes", "Call it when", "Steps", "Done when")
FILE = re.compile(r"([a-z0-9]+(?:-[a-z0-9]+)*)\.md")
TITLE = re.compile(r"# ([a-z0-9]+(?:-[a-z0-9]+)*): \S.*")
TICKED = re.compile(r"`([^`\n]+)`")
PHRASES, CHECKS = (2, 8), (1, 6)  # how many lines "Call it when" and "Done when" hold, fewest and most
PHRASE = (3, 80)  # characters of one phrase
LINES, CHARACTERS = 150, 8000  # a skill is loaded into a session whole: it stays short
CLOSED = ("attacks/corpora", "suite/fixtures", "suite/near", "log/results.jsonl", ".jsonl", ".env", "team_sessions", "state/")
PERSONS_MODULES = ("sentinel", "ops.team", "ops.team_cli", "ops.deploy", "ops.dispatch", "log")  # with any argument but the read-only ones below
READ_ONLY = {"ops.team": ("status",), "ops.deploy": ("drill", ""), "ops.dispatch": ("",), "log": ("",)}
PERSONS_WORDS = ("lift", "set", "deploy", "rollback", "stop", "on", "off", "allow", "reset", "reply", "run", "--test-alert", "--watch")
TEMPLATE = "# <name>: <what it is for, in one sentence>\n\n## Makes\n\n`<the one artifact>`\n\n## Call it when\n\n- <a phrase>\n- <another>\n\n## Steps\n\n<…>\n\n## Done when\n\n- `uv run pytest proof/<file>` passes\n"


def files(root: Path = ROOT) -> list[Path]:
    """Every file under skills/learned/, sorted. Hidden files are not skills and not problems."""
    folder = root / FOLDER
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and not p.name.startswith("."))


def _parts(lines: list[str]) -> dict[str, list[str]]:
    parts: dict[str, list[str]] = {}
    current = None
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            parts[current] = []
        elif current is not None:
            parts[current].append(line)
    return parts


def checkable(command: str, root: Path = ROOT) -> str | None:
    """Why this is not a command that can check, as a fixed sentence; None if it is one."""
    try:
        words = shlex.split(command)
    except ValueError:
        return "a command cannot be split into words"
    if any(ch in command for ch in ";|&><$`\n") or len(words) < 3 or words[:2] != ["uv", "run"]:
        return "a check is one command that starts `uv run`, with no pipe, redirect or second command"
    if "--spend-limit" in words or any(w.startswith("--spend-limit") for w in words):
        return "a check may not spend: no --spend-limit"
    if any(place in word for word in words for place in CLOSED):
        return "a check may not name a place a session never opens, or a state or log file"
    rest = words[2:]
    if rest[0] == "pytest":
        named = [w for before, w in zip(rest, rest[1:]) if not w.startswith("-") and before not in ("-m", "-k")]  # -m and -k take a word of their own
        if any(not (root / w.split("::")[0]).exists() for w in named):
            return "a check names a test file that is not in the repository"
        return None
    if rest[0] != "python" or len(rest) < 2:
        return "a check is `uv run pytest`, `uv run python -m <module>` or `uv run python <file>`"
    if rest[1] == "-m":
        if len(rest) < 3 or not re.fullmatch(r"[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)*", rest[2]):
            return "a check names no module"
        module, arguments = rest[2], rest[3:]
        base = root / Path(*module.split("."))
        if not (base.with_suffix(".py").is_file() or (base / "__main__.py").is_file()):
            return "a check names a module that is not in the repository"
        first = next((w for w in arguments if not w.startswith("-")), "")
        if module in PERSONS_MODULES and first not in READ_ONLY.get(module, ()):
            return "a check may not be a command a person runs in their own terminal"
    else:
        module, arguments = "", rest[2:]
        if not re.fullmatch(r"[A-Za-z0-9_./-]+\.py", rest[1]) or ".." in rest[1] or rest[1].startswith("/") or not (root / rest[1]).is_file():
            return "a check names a file that is not in the repository"
    if any(w in PERSONS_WORDS for w in arguments):
        return "a check may not be a command a person runs in their own terminal"
    return None


def problems(path: Path, root: Path = ROOT) -> list[str]:
    """What is wrong with one file under skills/learned/, as fixed sentences. Empty when it is a skill."""
    where = path.relative_to(root).as_posix().split("/")
    if len(where) != 3:
        return ["a skill is skills/learned/<name>.md, with no folder under it"]
    out = []
    named = FILE.fullmatch(where[2])
    if not named:
        out.append("the file is not <name>.md in lower case with - between words")
    if len(where[2]) > 60:
        out.append("the file name is longer than 60 characters")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return out + ["the file cannot be read as text"]
    lines = text.splitlines()
    if len(lines) > LINES or len(text) > CHARACTERS:
        out.append(f"it is longer than {LINES} lines or {CHARACTERS} characters")
    title = TITLE.fullmatch(lines[0]) if lines else None
    if not title:
        out.append("the first line is not '# <name>: <one sentence>'")
    elif named and title.group(1) != named.group(1):
        out.append("the name in the first line is not the file's name")
    if KEY.search(text):
        out.append("it holds something that looks like a key or a webhook address")
    if [line[3:].strip() for line in lines if line.startswith("## ")] != list(HEADINGS):
        return out + ["the '## ' headings are not exactly these, once each and in this order: " + ", ".join(HEADINGS)]
    parts = _parts(lines)
    empty = [h for h in HEADINGS if not "".join(parts[h]).strip()]
    if empty:
        return out + ["nothing is written under: " + ", ".join(empty)]
    if len(TICKED.findall("\n".join(parts["Makes"]))) != 1:
        out.append("Makes names exactly one artifact, once, in backticks")
    phrases = [line for line in parts["Call it when"] if line.strip()]
    if not PHRASES[0] <= len(phrases) <= PHRASES[1] or any(not line.startswith("- ") or not PHRASE[0] <= len(line[2:].strip()) <= PHRASE[1] for line in phrases):
        out.append(f"Call it when is {PHRASES[0]} to {PHRASES[1]} lines that start '- ', each a phrase of {PHRASE[0]} to {PHRASE[1]} characters")
    checks = [line for line in parts["Done when"] if line.strip()]
    if not CHECKS[0] <= len(checks) <= CHECKS[1] or any(not line.startswith("- ") or len(TICKED.findall(line)) != 1 for line in checks):
        out.append(f"Done when is {CHECKS[0]} to {CHECKS[1]} lines that start '- ', each with exactly one command in backticks")
    else:
        out += sorted({f"Done when: {why}" for line in checks if (why := checkable(TICKED.findall(line)[0], root))})
    return out


def main() -> int:
    found = files(ROOT)
    bad = {p.relative_to(ROOT).as_posix(): problems(p, ROOT) for p in found}
    bad = {name: why for name, why in bad.items() if why}
    print(f"{len(found)} file(s) under {FOLDER}/, {len(bad)} that are not a skill")
    for name, why in bad.items():
        shown = name if re.fullmatch(r"[A-Za-z0-9_./-]{1,120}", name) else "a file whose name is not a name"
        print(f"{shown}:" + "".join(f"\n  {line}" for line in why))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
