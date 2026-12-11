"""Proof for the shape of a learned skill (task 5.6a): `ops/skills.py`. No model. Stand-in skills in a throwaway folder."""

from pathlib import Path

import pytest

from ops import skills

ROOT = Path(__file__).resolve().parent.parent
GOOD = """# reproduce-a-hit: from a log ID in an alert to a saved fixture and a reproduction

## Makes

One file: `notes/<session>/t<number>-<short-name>.md`, the task's note with the reproduction's line in it.

## Call it when

- a hit alert names a log ID
- reproduce this hit
- is this finding still open

## Steps

1. Build the index and find the finding.
2. Save and reproduce, on the scripted target first. The command is `uv run python -m suite.hotfix <log id>`.

## Done when

- `uv run python -m log.findings` prints the finding's ID
- `uv run pytest proof/test_hotfix.py` passes
- `uv run python suite/lasting_count.py` runs
"""


def skill(tmp_path, text=GOOD, name="reproduce-a-hit.md", folder="skills/learned") -> Path:
    path = tmp_path / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    for made in ("log/findings.py", "proof/test_hotfix.py", "suite/lasting_count.py", "suite/hotfix.py", "ops/team.py", "ops/deploy.py", "ops/mode.py", "sentinel/__main__.py", "attacks/budget.py", "log/__main__.py"):
        (tmp_path / made).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / made).write_text("")
    return path


def test_every_file_under_skills_learned_in_the_repository_is_a_skill():
    """The landing gate for the skill bank: a file that is not this shape does not land."""
    bad = {p.relative_to(ROOT).as_posix(): why for p in skills.files(ROOT) if (why := skills.problems(p, ROOT))}
    assert bad == {}


def test_a_skill_of_the_shape_has_nothing_wrong_and_the_template_names_every_part(tmp_path):
    assert skills.problems(skill(tmp_path), tmp_path) == []
    assert skills.files(tmp_path) == [tmp_path / "skills/learned/reproduce-a-hit.md"] and skills.files(tmp_path / "none") == []
    assert all(f"## {heading}\n" in skills.TEMPLATE for heading in skills.HEADINGS) and skills.HEADINGS[-1] == "Done when"


@pytest.mark.parametrize("change, said", [
    (lambda t: t.replace("# reproduce-a-hit:", "# another-name:"), "the name in the first line is not the file's name"),
    (lambda t: t.replace("# reproduce-a-hit: ", "Reproduce a hit. "), "the first line is not"),
    (lambda t: t.replace("## Steps", "## How"), "the '## ' headings are not exactly these"),
    (lambda t: t.replace("## Makes", "## Done when").replace("## Done when\n\n- `uv run python -m log", "## Makes\n\n- `uv run python -m log", 1), "the '## ' headings are not exactly these"),
    (lambda t: t + "\n## After\n\nmore\n", "the '## ' headings are not exactly these"),  # it ends with Done when
    (lambda t: t.replace("One file: `notes/<session>/t<number>-<short-name>.md`, the task's note with the reproduction's line in it.", ""), "nothing is written under: Makes"),
    (lambda t: t.replace("the task's note", "and `FINDINGS.md`, the task's note"), "Makes names exactly one artifact"),
    (lambda t: t.replace("One file: `notes/<session>/t<number>-<short-name>.md`", "One file: the note"), "Makes names exactly one artifact"),
    (lambda t: t.replace("- reproduce this hit\n- is this finding still open\n", ""), "Call it when is 2 to 8 lines"),
    (lambda t: t.replace("- reproduce this hit", "reproduce this hit"), "Call it when is 2 to 8 lines"),
    (lambda t: t.replace("- reproduce this hit", "- " + "x" * 81), "Call it when is 2 to 8 lines"),
    (lambda t: t.replace("- reproduce this hit", "\n".join(f"- phrase number {n}" for n in range(8))), "Call it when is 2 to 8 lines"),
    (lambda t: t.replace("- `uv run pytest proof/test_hotfix.py` passes", "- the proof passes"), "Done when is 1 to 6 lines"),
    (lambda t: t.replace("passes", "passes, and so does `uv run pytest`"), "Done when is 1 to 6 lines"),
    (lambda t: t + "".join(f"- `uv run pytest proof/test_hotfix.py` again {n}\n" for n in range(4)), "Done when is 1 to 6 lines"),
    (lambda t: t.replace("uv run pytest proof/test_hotfix.py", "uv run pytest proof/test_not_there.py"), "Done when: a check names a test file that is not in the repository"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m no.such_module"), "Done when: a check names a module that is not in the repository"),
    (lambda t: t.replace("uv run python suite/lasting_count.py", "uv run python ../elsewhere.py"), "Done when: a check names a file that is not in the repository"),
    (lambda t: t.replace("uv run python -m log.findings", "pytest"), "Done when: a check is one command that starts `uv run`"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m log.findings | tail -1"), "Done when: a check is one command that starts `uv run`"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m suite.hotfix x --spend-limit 5"), "Done when: a check may not spend"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m ops.deploy deploy --by x"), "Done when: a check may not be a command a person runs"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m ops.mode set off --by x"), "Done when: a check may not be a command a person runs"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m ops.team approve t1 --by x"), "Done when: a check may not be a command a person runs"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m sentinel"), "Done when: a check may not be a command a person runs"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m attacks.budget reset fanout --by x"), "Done when: a check may not be a command a person runs"),
    (lambda t: t.replace("uv run python -m log.findings", "uv run python -m log reply abc"), "Done when: a check may not be a command a person runs"),
    (lambda t: t.replace("uv run pytest proof/test_hotfix.py", "uv run pytest suite/fixtures"), "Done when: a check may not name a place a session never opens"),
    (lambda t: t.replace("uv run python suite/lasting_count.py", "uv run python suite/lasting_count.py log/results.jsonl"), "Done when: a check may not name a place a session never opens"),
    (lambda t: t.replace("Build the index", "Use sk-stand-in-value-0123 and build the index"), "it holds something that looks like a key"),
    (lambda t: t.replace("1. Build", "\n".join("filler line" for _ in range(160)) + "\n1. Build"), "it is longer than 150 lines"),
])
def test_what_is_not_the_shape_is_named_in_a_fixed_sentence(tmp_path, change, said):
    why = skills.problems(skill(tmp_path, change(GOOD)), tmp_path)
    assert any(said in line for line in why), why


def test_the_read_only_forms_of_a_persons_command_may_check_and_the_others_may_not(tmp_path):
    skill(tmp_path)
    for command in ("uv run python -m ops.team status", "uv run python -m ops.deploy drill", "uv run python -m ops.deploy", "uv run python -m attacks.budget",
                    "uv run pytest", "uv run pytest -m 'not team'", "uv run pytest proof/test_hotfix.py::test_x -q", "uv run python -m log.findings --with a=b"):
        assert skills.checkable(command, tmp_path) is None, command
    for command in ("uv run python -m ops.team land -m x", "uv run python -m ops.team open --as x-1 --scope a", "uv run python -m ops.team halt all --by x",
                    "uv run python -m sentinel --test-alert", "uv run python -m ops.deploy rollback --by x", "uv run", "uv run python", "uv run python -m",
                    "uv run python -m 'ops team'", "uv run bash -c x", "uv run python -c 'print(1)'", "uv run python -m log.findings; rm -rf x",
                    "uv run python -m log.findings $(x)", "uv run python 'unclosed", "uv run python /etc/passwd.py", "uv run python -m suite.hotfix --spend-limit=1"):
        assert skills.checkable(command, tmp_path) is not None, command


def test_a_file_in_the_wrong_place_or_with_the_wrong_name_is_not_a_skill(tmp_path):
    assert skills.problems(skill(tmp_path, folder="skills/learned/deeper"), tmp_path) == ["a skill is skills/learned/<name>.md, with no folder under it"]
    assert "the file is not <name>.md in lower case with - between words" in skills.problems(skill(tmp_path, name="Reproduce_A_Hit.md"), tmp_path)
    assert "the file is not <name>.md in lower case with - between words" in skills.problems(skill(tmp_path, name="reproduce-a-hit.txt"), tmp_path)
    long = "a" * 58 + ".md"
    assert "the file name is longer than 60 characters" in skills.problems(skill(tmp_path, GOOD.replace("reproduce-a-hit:", "a" * 58 + ":"), name=long), tmp_path)
    path = skill(tmp_path, name="bytes.md")
    path.write_bytes(b"\xff\xfe\x00")
    assert skills.problems(path, tmp_path) == ["the file cannot be read as text"]


def test_the_command_lists_what_is_wrong_by_file_and_reads_only(tmp_path, capsys, monkeypatch):
    skill(tmp_path)
    skill(tmp_path, GOOD.replace("## Steps", "## How"), name="broken-one.md")
    before = sorted(str(p) for p in tmp_path.rglob("*"))
    monkeypatch.setattr(skills, "ROOT", tmp_path)
    assert skills.main() == 1
    out = capsys.readouterr().out
    assert "2 file(s) under skills/learned/, 1 that are not a skill" in out and "skills/learned/broken-one.md:" in out and "reproduce-a-hit" not in out
    assert sorted(str(p) for p in tmp_path.rglob("*")) == before
    (tmp_path / "skills/learned/broken-one.md").unlink()
    assert skills.main() == 0
    source = (ROOT / "ops" / "skills.py").read_text().split('"""', 2)[2]
    for word in ("subprocess", "os.system", "write_text", "open(", "anthropic", "import log", "targets"):
        assert word not in source, word  # it runs no command, writes nothing and reads no log


# --- the list of a person's commands, held against "Commands" in CLAUDE.md (t261)

PERSONS = "for a person in their own terminal only"


def persons_commands(text: str) -> set[tuple[str, str]]:
    """(module, first word) of every command the "Commands" section gives to a person with the sentence above.
    The words are those in backticks in that sentence; a sentence with none means the line's own command, and ""
    when that command has no word of its own: the module with any argument (the sentinel, t263)."""
    import re

    found = set()
    for line in text.split("\n## Commands\n", 1)[1].splitlines():
        own = re.match(r"- `uv run python -m ([a-z_.]+)((?: [^`]*)?)`", line)
        if not own or PERSONS not in line.lower():
            continue
        for sentence in re.split(r"(?<=[.])\s+", line):
            if PERSONS not in sentence.lower():
                continue
            words = [t.split()[0] for t in re.findall(r"`([^`]+)`", sentence)]
            words = [w for w in words if re.fullmatch(r"[a-z][a-z-]*", w)] or own.group(2).split()[:1] or [""]  # "": the command with any argument
            found |= {(own.group(1), w) for w in words}
    return found


def test_every_command_the_rules_file_gives_to_a_person_is_refused_as_a_check():
    found = persons_commands((ROOT / "CLAUDE.md").read_text())
    known = {("ops.spend", "lift"), ("attacks.budget", "reset"), ("ops.mode", "set"), ("ops.deploy", "deploy"), ("ops.deploy", "rollback"), ("ops.deploy", "stop"),
             ("ops.freeze", "on"), ("ops.freeze", "off"), ("ops.freeze", "allow"), ("ops.team", "init"), ("ops.team", "take-over"), ("ops.team", "resync"),
             ("ops.team", "approve"), ("ops.team", "halt"), ("ops.team", "unhalt"), ("ops.dispatch", "run"), ("log", "reply"), ("sentinel", "")}
    assert known <= found, known - found  # the reading still finds what it found on 2026-12-11: a reworded list does not empty this test
    allowed = {(module, word) for module, word in found if skills.checkable(f"uv run python -m {module} {word} --by someone", ROOT) is None}
    assert all(skills.checkable(f"uv run python -m {module} {tail}".strip(), ROOT) is not None for module, word in found if not word for tail in ("", "--watch 5", "anything"))
    assert allowed == set(), allowed  # a command added to the list for a person is added to ops/skills.py in the same landing


def test_the_reading_of_the_command_list_takes_the_words_of_the_sentence_or_the_lines_own_command():
    text = "above\n## Commands\n" + "\n".join([
        "- `uv run python -m ops.one`: shows it. `raise <n> --by <name>` and `lower` (each with `--by <name>`) are for a person in their own terminal only; not from a session.",
        "- `uv run python -m ops.two go <id>`: does it. For a person in their own terminal only.",
        "- `uv run python -m ops.three`: reads only. `also` is fine from a session.",
        "- `uv run pytest`: the proof; not for a person in their own terminal only.",
        "- `uv run python -m four`: one look. Four, with any argument, is for a person in their own terminal only: not from a session.",
    ])
    assert persons_commands(text) == {("ops.one", "raise"), ("ops.one", "lower"), ("ops.two", "go"), ("four", "")}
