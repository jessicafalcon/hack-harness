"""Proof for the sheets people read: SETUP.md (a teammate's first half hour), REHEARSAL.md
(tasks 6.3 to 6.7) and RUNBOOK.md (the arena playbook, t315).

All are prose a person edits, so the proof only holds them to what code can check:
every command and file they name exists, the commands only a person may run are
all listed as such, and none holds anything that looks like a key. The SETUP-specific
and REHEARSAL-specific tests below name their sheet directly; the parametrized ones
cover every sheet, RUNBOOK included.
"""

import importlib.util
import re
from pathlib import Path

import pytest

from ops import team_cli

ROOT = Path(__file__).resolve().parent.parent
SHEETS = ("SETUP.md", "REHEARSAL.md", "RUNBOOK.md")
TEAM_COMMANDS = {"status", "open", "land", "release", "resume", *team_cli.PERSON_ONLY}


def text(name: str) -> str:
    return (ROOT / name).read_text()


def section(body: str, number: int) -> str:
    """The text of `## <number>. …` up to the next heading of the same level."""
    found = re.search(rf"^## {number}\. .*?(?=^## |\Z)", body, re.M | re.S)
    assert found, f"section {number} is gone"
    return found.group(0)


@pytest.mark.parametrize("name", SHEETS)
def test_every_module_a_sheet_tells_someone_to_run_exists(name):
    modules = set(re.findall(r"python -m ([a-z_][\w.]*)", text(name)))
    assert modules, "the sheet names no command at all"
    missing = sorted(m for m in modules if importlib.util.find_spec(m) is None)
    assert not missing, f"{name} names modules that do not exist: {missing}"


@pytest.mark.parametrize("name", SHEETS)
def test_every_team_subcommand_a_sheet_names_is_one_the_command_has(name):
    named = set(re.findall(r"python -m ops\.team ([a-z-]+)", text(name)))
    assert named <= TEAM_COMMANDS, f"{name}: not commands of ops.team: {sorted(named - TEAM_COMMANDS)}"


@pytest.mark.parametrize("name", SHEETS)
def test_every_repo_file_a_sheet_names_exists(name):
    named = set(re.findall(r"`([\w./-]+\.(?:py|md|json|toml))`", text(name)))
    missing = sorted(path for path in named if not (ROOT / path).exists())
    assert not missing, f"{name} names files that are not in the repo: {missing}"


def test_the_setup_sheet_lists_every_command_that_is_a_persons():
    """What CLAUDE.md keeps from a session must reach the teammates as theirs alone."""
    persons = section(text("SETUP.md"), 7)
    for word in (*(c for c in team_cli.PERSON_ONLY if c != "init"), "ops.mode set", "ops.spend lift", "ops.deploy deploy",
                 "rollback", "ops.freeze on", "log reply", "--test-alert"):
        assert word in persons, f"section 7 of SETUP.md no longer names: {word}"


def test_the_agents_part_of_the_setup_sheet_shows_no_command_that_is_a_persons():
    agents = section(text("SETUP.md"), 6)
    shown = set(re.findall(r"^uv run python -m ops\.team ([a-z-]+)", agents, re.M))
    assert shown and not shown & set(team_cli.PERSON_ONLY)
    assert "git push" in agents and "Nobody runs" in agents


def test_the_setup_sheet_names_the_places_attack_text_lives_and_how_keys_are_checked():
    setup = text("SETUP.md")
    for place in ("log/*.jsonl", "attacks/corpora/", "suite/fixtures/", "suite/near/", "state/deploy/service.out"):
        assert place in setup, place
    assert "python -m ops.env" in setup and "Never paste a key" in setup


@pytest.mark.parametrize("name", SHEETS)
def test_a_sheet_holds_nothing_that_looks_like_a_key_or_a_webhook(name):
    body = text(name)
    assert "/api/webhooks/" not in body
    assert not re.search(r"sk-[A-Za-z0-9_-]{8,}", body)
    assert not re.search(r"^[A-Z][A-Z0-9_]+=\S+", body, re.M), "a setting with a value: settings go in .env, by hand"


def test_the_rehearsal_checklist_covers_the_five_tasks_and_the_three_drills():
    rehearsal = text("REHEARSAL.md")
    for task in ("6.3", "6.4", "6.5", "6.6", "6.7"):
        assert task in rehearsal, task
    for drill in ("Hotfix drill", "Handoff drill", "Failure drill"):
        assert drill in rehearsal, drill


# --- "Commands" in CLAUDE.md (t213): the one part of the rules file a session the dispatcher started may change


def commands() -> list[str]:
    """The bullets under `## Commands`, the last section of CLAUDE.md."""
    body = text("CLAUDE.md")
    assert body.count("\n## Commands\n") == 1, "the heading is gone or doubled"
    part = body.split("\n## Commands\n")[1]
    assert "\n## " not in part, "a section after Commands: a session reads it as rules, and `land` does not hold it"
    lines = [line for line in part.split("\n") if line.strip()]
    assert len(lines) > 30 and all(line.startswith("- ") for line in lines), "something under Commands is not a bullet of the list"
    return lines


def source(module: str) -> str:
    """The text of a repo module a command names: `suite.replay`, or the package `log` with its `__main__`."""
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin and ROOT in Path(spec.origin).parents, module
    files = [Path(spec.origin)]
    if spec.submodule_search_locations:
        files += sorted(Path(spec.origin).parent.glob("*.py"))
    if module == "ops.team":
        files.append(ROOT / "ops" / "team_cli.py")
    return "\n".join(f.read_text() for f in files)


def test_every_module_and_script_the_command_list_names_exists():
    listed = "\n".join(commands())
    modules = set(re.findall(r"python -m ([a-z_][\w.]*)", listed))
    scripts = set(re.findall(r"uv run python ([\w/]+\.py)", listed))
    assert len(modules) > 15 and len(scripts) > 8
    assert not sorted(m for m in modules if importlib.util.find_spec(m) is None)
    assert not sorted(path for path in scripts if not (ROOT / path).is_file())
    named = set(re.findall(r"`([\w./-]+\.(?:py|md|json|toml))`", listed))
    named.discard("ops/freeze.json")  # there only while a freeze is on or has been
    assert not sorted(path for path in named if not (ROOT / path).exists())
    assert set(re.findall(r"python -m ops\.team ([a-z-]+)", listed)) <= TEAM_COMMANDS


def test_every_option_a_command_line_gives_is_one_its_module_has():
    """Each `--option` in a code span is in the source of the repo command the line last showed before it."""
    checked = 0
    for line in commands():
        code = name = None
        for span in re.findall(r"`([^`]*)`", line):
            shown = re.search(r"python (?:-m ([a-z_][\w.]*)|([\w/]+\.py))", span)
            if shown:
                name = shown.group(1) or shown.group(2)
                code = source(shown.group(1)) if shown.group(1) else (ROOT / shown.group(2)).read_text()
            elif "pytest" in span or "git " in span:
                code = name = None  # not a command of this repo
            if code is None:
                continue
            for option in re.findall(r"(?<![\w-])--[a-z][a-z-]*", span):
                checked += 1
                assert f'"{option}"' in code or f"'{option}'" in code, f"{name} has no {option}: {line[:80]}"
    assert checked > 25


PERSONS = ("lift --by", "set <level> --by", "`deploy [<commit>]`, `rollback` and `stop`", "`on`, `off` and `allow <path>`", "`run --as <person>`", "python -m log reply",
           "`init`, `take-over`, `resync`, `approve`, `halt` and `unhalt`")


def test_every_command_that_is_a_persons_is_said_to_be_on_its_own_line():
    """A line under Commands is what tells a session it may run something. These it may not."""
    lines = commands()
    for mark in PERSONS:
        held = [line for line in lines if mark in line]
        assert len(held) == 1, f"{mark}: on {len(held)} lines"
        after = held[0].split(mark, 1)[1]
        assert "for a person in their own terminal only" in after.lower() and "do not try to run" in after, mark
    alert = [line for line in lines if "--test-alert" in line]
    assert len(alert) == 1 and "run it only when Jessica asks" in alert[0]
    for name in team_cli.PERSON_ONLY:
        assert f"`{name}`" in next(line for line in lines if PERSONS[-1] in line)
    for line in lines:  # and nothing says the opposite of one of them
        for told in (part for part in re.split(r"[.;:] ", line) if "fine from a session" in part):
            assert not any(word in told for word in ("lift", "ops.mode set", "rollback", "approve", "take-over", "resync", "unhalt", "freeze on", "log reply", "dispatch run")), told

