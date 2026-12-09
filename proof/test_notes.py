"""Proof for a task's own note (ops/notes.py; DESIGN.md, "Written records that two open tasks do not both need").

Stand-in notes in a throwaway folder, and one check on this repository: every file under notes/ is a note.
"""

from pathlib import Path

import pytest

from ops import notes

ROOT = Path(__file__).resolve().parent.parent

GOOD = "# t61: the rate values, set from one hour of stand-in traffic\n\n" + "".join(f"## {h}\n\nSomething about it.\n\n" for h in notes.HEADINGS)


def put(root, rel, text=GOOD):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_every_file_under_notes_in_this_repository_is_a_note():
    wrong = {p.relative_to(ROOT).as_posix(): notes.problems(p, ROOT) for p in notes.files(ROOT)}
    wrong = {k: v for k, v in wrong.items() if v}
    assert not wrong, f"fix these notes: {wrong}"
    tasks = [n.task for n in notes.load(ROOT)]
    assert len(tasks) == len(set(tasks)), "two notes carry the same task number"


def test_a_note_as_the_template_asks_has_no_problem_and_loads(tmp_path):
    path = put(tmp_path, "notes/sofia-1/t61-rate-values.md")
    assert notes.problems(path, tmp_path) == []
    (note,) = notes.load(tmp_path)
    assert (note.task, note.session, note.path) == ("t61", "sofia-1", "notes/sofia-1/t61-rate-values.md")
    assert note.title.startswith("the rate values") and list(note.parts) == list(notes.HEADINGS)
    assert note.parts["Still exposed"].strip() == "Something about it."


def test_the_template_names_every_part_and_is_not_itself_a_finished_note(tmp_path):
    assert all(f"## {h}\n" in notes.TEMPLATE for h in notes.HEADINGS)
    assert notes.problems(put(tmp_path, "notes/sofia-1/t1-x.md", notes.TEMPLATE), tmp_path)  # its first line is still the placeholder


@pytest.mark.parametrize("rel, said", [
    ("notes/t61-rate-values.md", "one folder deep"),
    ("notes/sofia-1/deeper/t61-rate-values.md", "one folder deep"),
    ("notes/Sofia/t61-rate-values.md", "not a session name"),
    ("notes/sofia-1/rate-values.md", "not t<number>-<short-name>.md"),
    ("notes/sofia-1/t61-Rate Values.md", "not t<number>-<short-name>.md"),
    ("notes/sofia-1/t61-" + "a" * 60 + ".md", "longer than 60"),
])
def test_a_file_in_the_wrong_place_or_under_the_wrong_name_is_named(tmp_path, rel, said):
    found = notes.problems(put(tmp_path, rel), tmp_path)
    assert any(said in line for line in found), found
    assert notes.load(tmp_path) == []


@pytest.mark.parametrize("change, said", [
    (lambda t: t.replace("# t61:", "# t62:"), "not the one in the file name"),
    (lambda t: t.replace("# t61: ", "Notes on "), "first line"),
    (lambda t: t.replace("## Does not show\n\nSomething about it.\n\n", ""), "headings are not exactly these"),
    (lambda t: t + "## One more\n\nText.\n", "headings are not exactly these"),
    (lambda t: t.replace("## Result\n\nSomething about it.\n\n## Does not show\n\nSomething about it.\n\n", "## Does not show\n\nSomething about it.\n\n## Result\n\nSomething about it.\n\n"), "headings are not exactly these"),
    (lambda t: t.replace("## Possible attacks\n\nSomething about it.", "## Possible attacks\n\n"), "nothing is written under: Possible attacks"),
    (lambda t: t + "\nsk-" + "a1" * 10 + "\n", "looks like a key"),
    (lambda t: t + "\nhttps://discord.com/api/webhooks/1/x\n", "looks like a key"),
])
def test_a_note_that_leaves_a_part_out_or_holds_a_key_is_named(tmp_path, change, said):
    found = notes.problems(put(tmp_path, "notes/sofia-1/t61-rate-values.md", change(GOOD)), tmp_path)
    assert any(said in line for line in found), found


def test_a_file_that_is_not_text_is_a_problem_and_a_hidden_file_is_ignored(tmp_path):
    path = tmp_path / "notes/sofia-1/t61-rate-values.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xff\xfe\x00")
    assert notes.problems(path, tmp_path) == ["the file cannot be read as text"]
    (tmp_path / "notes/.gitkeep").write_text("")
    assert [p.name for p in notes.files(tmp_path)] == ["t61-rate-values.md"]


def test_no_notes_folder_and_no_plan_are_nothing_not_an_error(tmp_path):
    assert notes.files(tmp_path) == [] and notes.load(tmp_path) == [] and notes.gathered(tmp_path) == set() and notes.waiting(tmp_path) == []


def test_waiting_is_every_note_whose_task_is_not_on_the_gathered_line(tmp_path):
    put(tmp_path, "notes/sofia-1/t61-rate-values.md")
    put(tmp_path, "notes/carlos-2/t7-corpus-rows.md", GOOD.replace("t61", "t7"))
    put(tmp_path, "notes/jessica-1/t100-gate-verdicts.md", GOOD.replace("t61", "t100"))
    assert [n.task for n in notes.load(tmp_path)] == ["t7", "t61", "t100"]  # by number, not by name
    assert [n.task for n in notes.waiting(tmp_path)] == ["t7", "t61", "t100"]
    (tmp_path / "PLAN.md").write_text("# Plan\n\n- **Notes gathered:** t7, t100. Not t6 because of t61.\n- t61 is mentioned on another line\n")
    assert notes.gathered(tmp_path) == {"t7", "t100", "t6", "t61"}  # every task number on that one line counts, so the line holds numbers only
    (tmp_path / "PLAN.md").write_text("# Plan\n\n- **Notes gathered:** t7, t100\n- t61 is mentioned on another line\n")
    assert notes.gathered(tmp_path) == {"t7", "t100"}
    assert [n.task for n in notes.waiting(tmp_path)] == ["t61"]


def test_the_plan_of_this_repository_has_the_gathered_line_once():
    text = (ROOT / "PLAN.md").read_text()
    assert text.count(notes.GATHERED) == 1
    assert notes.gathered(ROOT) <= {n.task for n in notes.load(ROOT)}, "the gathered line names a task that has no note"
