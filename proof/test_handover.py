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
