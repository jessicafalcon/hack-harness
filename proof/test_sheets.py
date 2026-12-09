"""Proof for the two sheets people read: SETUP.md (a teammate's first half hour) and REHEARSAL.md (tasks 6.3 to 6.7).

Both are prose a person edits, so the proof only holds them to what code can check:
every command and file they name exists, the commands only a person may run are
all listed as such, and neither holds anything that looks like a key.
"""

import importlib.util
import re
from pathlib import Path

import pytest

from ops import team_cli

ROOT = Path(__file__).resolve().parent.parent
SHEETS = ("SETUP.md", "REHEARSAL.md")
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
    for place in ("log/*.jsonl", "attacks/corpora/", "suite/fixtures/", "state/deploy/service.out"):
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
