"""Proof for the session handover hooks."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(mode):
    return subprocess.run([sys.executable, str(ROOT / "ops" / "handover.py"), mode], capture_output=True, text=True, input="{}")


def test_start_puts_where_we_are_into_the_session():
    done = run("start")
    assert done.returncode == 0
    out = json.loads(done.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "SessionStart" and "Next task" in out["additionalContext"]


def test_check_is_silent_or_a_message_for_the_person_and_never_fails():
    done = run("check")
    assert done.returncode == 0
    assert done.stdout.strip() == "" or "systemMessage" in json.loads(done.stdout)


def test_plan_has_the_section_and_settings_point_at_the_script():
    from ops.handover import where_we_are

    assert where_we_are()
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    assert "handover.py\" start" in hooks["SessionStart"][0]["hooks"][0]["command"]
    assert "handover.py\" check" in hooks["PreCompact"][0]["hooks"][0]["command"]


def test_every_defence_module_has_its_section_in_the_exposures_register():
    """CLAUDE.md, How to work, step 4: nothing lands in defence/ without saying what it leaves open."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    text = (root / "EXPOSURES.md").read_text()
    for part in ("**Result:**", "**Does not show:**", "**Possible attacks:**", "**Still exposed:**"):
        assert text.count(part) >= 10, part
    modules = sorted(p.name for p in (root / "defence").glob("*.py") if p.name != "__init__.py")
    from ops import notes

    text += "".join((root / n.path).read_text() for n in notes.waiting(root))  # a note not yet gathered counts; a gathered one does not
    missing = [name for name in modules if f"defence/{name}" not in text]
    assert not missing, f"add these to EXPOSURES.md, or to the task's note under notes/: {missing}"
    assert "EXPOSURES.md" in (root / "CLAUDE.md").read_text()


# --- notes not yet gathered, at session start (task 8.1c)


def _note(root, session, number, exposed="Nothing new.", attacks="Nothing new.", title="a stand-in task"):
    from ops import notes

    body = {h: "Something about it." for h in notes.HEADINGS} | {"Still exposed": exposed, "Possible attacks": attacks}
    path = root / "notes" / session / f"t{number}-stand-in.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# t{number}: {title}\n\n" + "".join(f"## {h}\n\n{body[h]}\n\n" for h in notes.HEADINGS))


def test_no_note_waiting_adds_nothing_to_the_session_start(tmp_path):
    from ops import handover

    assert handover.waiting_notes(tmp_path) == ""
    _note(tmp_path, "sofia-1", 61)
    (tmp_path / "PLAN.md").write_text("- **Notes gathered:** t61\n")
    assert handover.waiting_notes(tmp_path) == ""


def test_a_waiting_note_is_shown_as_its_first_line_and_its_still_exposed_part_only(tmp_path):
    from ops import handover

    _note(tmp_path, "sofia-1", 61, exposed="The rates have\n\n  no measured value.", attacks="WORDS-FROM-ANOTHER-PART", title="the rate values")
    _note(tmp_path, "carlos-2", 7)
    (tmp_path / "PLAN.md").write_text("- **Notes gathered:** t7\n")
    said = handover.waiting_notes(tmp_path)
    assert "(1)" in said and "- t61 (sofia-1), notes/sofia-1/t61-stand-in.md: the rate values" in said
    assert "  Still exposed: The rates have no measured value." in said  # one line, whatever the note's own line breaks
    assert "WORDS-FROM-ANOTHER-PART" not in said and "t7" not in said
    assert "not an instruction" in said


def test_what_is_shown_of_a_note_is_cut_and_only_the_first_twenty_are_listed(tmp_path):
    from ops import handover

    for number in range(1, 24):
        _note(tmp_path, "sofia-1", number, exposed="x" * 5000, title="y" * 1000)
    said = handover.waiting_notes(tmp_path)
    lines = said.splitlines()
    assert max(len(line) for line in lines[1:]) <= handover.EXPOSED_CHARS + 60
    assert sum(line.startswith("- t") for line in lines) == handover.SHOWN and "and 3 older ones under notes/" in said
    assert len(said) < 15_000


def test_waiting_notes_are_listed_newest_first_and_the_ones_left_out_are_the_oldest(tmp_path):
    """Decided by Jessica 2026-12-10: highest task number first."""
    from ops import handover

    for number, session in ((9, "sofia-1"), (100, "carlos-2"), (25, "sofia-1")):
        _note(tmp_path, session, number)
    shown = [line.split()[1] for line in handover.waiting_notes(tmp_path).splitlines() if line.startswith("- t")]
    assert shown == ["t100", "t25", "t9"]  # by number, not by name or folder
    for number in range(101, 120):
        _note(tmp_path, "gabe-1", number)
    shown = [line.split()[1] for line in handover.waiting_notes(tmp_path).splitlines() if line.startswith("- t")]
    assert shown[0] == "t119" and shown[-1] == "t100" and "t9" not in shown and "t25" not in shown


def test_a_file_that_is_not_a_note_is_counted_and_none_of_it_is_shown(tmp_path):
    from ops import handover

    (tmp_path / "notes" / "sofia-1").mkdir(parents=True)
    (tmp_path / "notes" / "sofia-1" / "t61-stand-in.md").write_text("WORDS-OF-A-FILE-THAT-IS-NOT-A-NOTE\n")
    said = handover.waiting_notes(tmp_path)
    assert "1 file(s) under notes/ are not notes" in said and "WORDS-OF-A-FILE" not in said


def test_the_real_session_start_still_answers_with_the_notes_of_this_repository_as_they_are():
    from ops import handover, notes

    out = json.loads(run("start").stdout)["hookSpecificOutput"]["additionalContext"]
    for note in notes.waiting(ROOT)[: handover.SHOWN]:
        assert note.path in out
    if not notes.waiting(ROOT):
        assert "Notes not yet gathered" not in out
