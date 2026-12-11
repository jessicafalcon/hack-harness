"""Proof for the attack side's own budget (task 5.4a): `attacks/budget.py`. No model, no network; numbers only."""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from attacks import budget
from attacks.budget import Budget, Settings

ROOT = Path(__file__).resolve().parent.parent


def made(tmp_path, **caps) -> Budget:
    return Budget(Settings(caps=caps, file=tmp_path / "b.json"), clock=lambda: 1000.0)


def test_a_loop_with_no_budget_set_is_refused_everything_and_nothing_is_counted(tmp_path):
    b = made(tmp_path, writer={"attempts": 2})
    assert b.reserve("fanout") == budget.Decision(False, budget.UNSET)
    assert b.reserve("writer").allowed and b.status()["loops"]["fanout"] == {
        "set": False, "caps": {}, "used": {"attempts": 0, "tokens": 0, "usd": 0.0}, "unknown": 0, "share": None, "warn": False, "refusing": True}
    assert Budget(Settings(file=tmp_path / "none.json")).reserve("writer").reason == budget.UNSET and not (tmp_path / "none.json").exists()


def test_attempts_are_counted_before_they_are_sent_and_never_pass_their_number(tmp_path):
    b = made(tmp_path, fanout={"attempts": 3})
    assert [b.reserve("fanout").allowed for _ in range(5)] == [True, True, True, False, False]
    assert b.reserve("fanout") == budget.Decision(False, budget.USED, "attempts") and b.status()["loops"]["fanout"]["used"]["attempts"] == 3
    c = made(tmp_path / "c", fanout={"attempts": 10})
    assert c.reserve("fanout", 8).allowed and not c.reserve("fanout", 3).allowed and c.reserve("fanout", 2).allowed  # all of a batch or none
    assert c.status()["loops"]["fanout"]["used"]["attempts"] == 10


def test_tokens_and_dollars_are_added_afterwards_and_refuse_from_the_next_attempt(tmp_path):
    b = made(tmp_path, writer={"tokens": 1000, "usd": 1.0})
    assert b.reserve("writer").allowed
    b.record("writer", tokens=999, usd=0.2)
    assert b.reserve("writer").allowed
    b.record("writer", tokens=500, usd=0.2)  # passes its number by what the attempt in flight cost
    assert b.reserve("writer") == budget.Decision(False, budget.USED, "tokens")
    s = b.status()["loops"]["writer"]
    assert s["used"] == {"attempts": 2, "tokens": 1499, "usd": 0.4} and s["refusing"] and s["share"] == pytest.approx(1.499)
    d = made(tmp_path / "d", writer={"usd": 0.5})
    d.reserve("writer"), d.record("writer", usd=0.5)
    assert d.reserve("writer") == budget.Decision(False, budget.USED, "usd")


def test_the_two_loops_are_counted_apart_and_a_cost_not_known_is_counted_as_unknown(tmp_path):
    b = made(tmp_path, writer={"attempts": 1}, fanout={"attempts": 5, "usd": 1.0})
    assert b.reserve("writer").allowed and not b.reserve("writer").allowed and b.reserve("fanout").allowed
    b.record("fanout"), b.record("fanout", tokens=None, usd=None), b.record("fanout", usd=0.1), b.record("fanout", tokens=-5, usd=-1.0)
    s = b.status()["loops"]
    assert s["fanout"]["unknown"] == 2 and s["fanout"]["used"] == {"attempts": 1, "tokens": 0, "usd": 0.1} and s["writer"]["used"]["attempts"] == 1
    b.record("no-such-loop", usd=5.0)
    assert b.reserve("no-such-loop").reason == budget.UNKNOWN_LOOP and b.reserve("fanout", 0).reason == budget.UNKNOWN_LOOP and b.reserve("fanout", True).reason == budget.UNKNOWN_LOOP


def test_the_share_is_of_the_unit_nearest_its_number_and_warns_at_four_fifths(tmp_path):
    b = made(tmp_path, fanout={"attempts": 10, "usd": 1.0})
    for _ in range(7):
        b.reserve("fanout")
    assert b.status()["loops"]["fanout"]["share"] == pytest.approx(0.7) and not b.status()["loops"]["fanout"]["warn"]
    b.record("fanout", usd=0.8)
    s = b.status()["loops"]["fanout"]
    assert s["share"] == pytest.approx(0.8) and s["warn"] and not s["refusing"] and budget.WARN_AT == 0.8


@pytest.mark.parametrize("damage", ["not json", "[]", json.dumps({"loops": {}, "resets": []}),
                                    json.dumps({"loops": {"writer": {"attempts": -1, "tokens": 0, "usd": 0.0, "unknown": 0}, "fanout": {"attempts": 0, "tokens": 0, "usd": 0.0, "unknown": 0}}, "resets": []}),
                                    json.dumps({"loops": {"writer": {"attempts": 1.5, "tokens": 0, "usd": 0.0, "unknown": 0}, "fanout": {"attempts": 0, "tokens": 0, "usd": 0.0, "unknown": 0}}, "resets": []}),
                                    json.dumps({"loops": {"writer": {"attempts": True, "tokens": 0, "usd": 0.0, "unknown": 0}, "fanout": {"attempts": 0, "tokens": 0, "usd": 0.0, "unknown": 0}}, "resets": []})])
def test_a_file_that_is_damaged_refuses_every_loop_and_is_left_as_it_is(tmp_path, damage):
    b = made(tmp_path, writer={"attempts": 5}, fanout={"attempts": 5})
    (tmp_path / "b.json").write_text(damage)
    assert b.reserve("writer") == budget.Decision(False, budget.STATE) and b.reserve("fanout").reason == budget.STATE
    s = b.status()
    assert not s["readable"] and s["loops"]["writer"]["refusing"] and (tmp_path / "b.json").read_text() == damage
    assert budget.lines(s) == ["THE ATTACK BUDGET FILE CANNOT BE READ: every loop is refused"]
    assert budget.peek(b.settings) == s


def test_a_cost_that_cannot_be_written_down_refuses_everything_from_then_on(tmp_path):
    b = made(tmp_path, writer={"attempts": 5})
    assert b.reserve("writer").allowed
    (tmp_path / "b.json").write_text("damaged since")
    b.record("writer", usd=0.1)
    (tmp_path / "b.json").unlink()  # even if the file looks fresh again: this process lost a cost
    assert b.reserve("writer").reason == budget.STATE and not b.status()["readable"]
    where = tmp_path / "is-a-file"
    where.write_text("x")
    assert Budget(Settings(caps={"writer": {"attempts": 5}}, file=where / "b.json")).reserve("writer").reason == budget.STATE  # nowhere to write


def test_two_processes_worth_of_callers_share_one_count(tmp_path):
    settings = Settings(caps={"fanout": {"attempts": 40}}, file=tmp_path / "b.json")
    allowed = []

    def send():
        mine = Budget(settings)  # each its own object, as each process has
        for _ in range(10):
            allowed.append(mine.reserve("fanout").allowed)

    threads = [threading.Thread(target=send) for _ in range(8)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert sum(allowed) == 40 and len(allowed) == 80 and budget.read(tmp_path / "b.json")["loops"]["fanout"]["attempts"] == 40


def test_a_reset_starts_one_loop_again_and_keeps_who_and_what(tmp_path):
    b = made(tmp_path, writer={"attempts": 1}, fanout={"attempts": 1})
    b.reserve("writer"), b.reserve("fanout"), b.record("writer", tokens=7, usd=0.25)
    s = b.reset("writer", "carlos")
    assert s["resets"] == 1 and s["loops"]["writer"]["used"]["attempts"] == 0 and s["loops"]["fanout"]["used"]["attempts"] == 1
    assert b.reserve("writer").allowed and not b.reserve("fanout").allowed
    assert budget.read(tmp_path / "b.json")["resets"] == [{"time": 1000.0, "by": "carlos", "loop": "writer", "attempts": 1, "tokens": 7, "usd": 0.25, "unknown": 0}]
    for loop, by in (("writer", ""), ("writer", "Carlos Smith"), ("nobody", "carlos")):
        with pytest.raises(ValueError):
            b.reset(loop, by)


def test_raising_the_setting_gives_room_and_lowering_it_refuses_at_once(tmp_path):
    file = tmp_path / "b.json"
    b = Budget(Settings(caps={"writer": {"attempts": 2}}, file=file))
    b.reserve("writer"), b.reserve("writer")
    assert not b.reserve("writer").allowed and Budget(Settings(caps={"writer": {"attempts": 3}}, file=file)).reserve("writer").allowed
    assert Budget(Settings(caps={"writer": {"attempts": 1}}, file=file)).reserve("writer") == budget.Decision(False, budget.USED, "attempts")


def test_the_settings_are_read_from_one_line_per_loop_and_a_bad_one_is_an_error_not_no_budget():
    s = Settings.from_env({"HARNESS_ATTACK_BUDGET_WRITER": " attempts=200 , usd=5 ", "HARNESS_ATTACK_BUDGET_FANOUT": "off", "HARNESS_ATTACK_BUDGET_FILE": "/tmp/x.json"})
    assert s.caps == {"writer": {"attempts": 200, "usd": 5.0}} and s.file == Path("/tmp/x.json")
    assert Settings.from_env({}).caps == {} and Settings.from_env({}).file == budget.DEFAULT_FILE
    assert budget.setting("fanout") == "HARNESS_ATTACK_BUDGET_FANOUT"
    for bad in ("200", "attempts=0", "attempts=-1", "attempts=1.5", "attempts=x", "usd=nan", "usd=inf", "attempts=1,attempts=2", "turns=5", "attempts=1,", "attempts=1e99", "none"):
        with pytest.raises(ValueError, match="HARNESS_ATTACK_BUDGET_WRITER must be a list"):
            Settings.from_env({"HARNESS_ATTACK_BUDGET_WRITER": bad})
    with pytest.raises(ValueError):
        Settings(caps={"reproduction": {"usd": 1.0}})
    with pytest.raises(ValueError):
        Settings(caps={"writer": {}})


def test_the_settings_are_in_the_template_and_in_the_list_and_the_proof_uses_a_file_of_its_own(isolated_attack_budget):
    from ops import env

    template = (ROOT / ".env.example").read_text()
    for name in (budget.setting("writer"), budget.setting("fanout"), budget.FILE_SETTING):
        assert name in env.PLAIN_NAMES and f"# {name}=" in template
    assert Settings.from_env().file == isolated_attack_budget != budget.DEFAULT_FILE and Settings.from_env().caps == {}
    assert budget.DEFAULT_FILE == ROOT / "state" / "attack_budget.json"


def test_the_lines_are_fixed_words_and_numbers(tmp_path):
    b = made(tmp_path, writer={"attempts": 4, "tokens": 5000, "usd": 2.0})
    assert budget.lines(b.status()) == ["writer: 0 of 4 attempts, 0 of 5,000 tokens, $0.00 of $2.00 (0%)", "fanout: no budget set, so every attempt is refused (0 attempt(s) counted so far)"]
    for _ in range(4):
        b.reserve("writer")
    b.record("writer", tokens=1500, usd=0.5), b.record("writer")
    assert budget.lines(b.status())[0] == "writer: USED UP, REFUSING. 4 of 4 attempts, 1,500 of 5,000 tokens, $0.50 of $2.00 (100%); 1 attempt(s) of unknown cost"


def test_the_command_prints_the_numbers_and_a_reset_is_a_persons(tmp_path, capsys):
    environ = {"HARNESS_ATTACK_BUDGET_FANOUT": "attempts=2", "HARNESS_ATTACK_BUDGET_FILE": str(tmp_path / "b.json")}
    Budget(Settings.from_env(environ)).reserve("fanout", 2)
    assert budget.main([], environ) == 0
    assert capsys.readouterr().out.splitlines() == ["writer: no budget set, so every attempt is refused (0 attempt(s) counted so far)", "fanout: USED UP, REFUSING. 2 of 2 attempts (100%)"]
    assert budget.main(["reset", "fanout", "--by", "carlos"], environ, tty=lambda: False) == 1
    assert "a budget is reset by a person in their own terminal" in capsys.readouterr().out and budget.read(tmp_path / "b.json")["resets"] == []
    for argv in (["reset"], ["reset", "fanout"], ["reset", "nobody", "--by", "carlos"], ["reset", "fanout", "--by", "Carlos Smith"], ["lift"], ["--anything"]):
        assert budget.main(argv, environ, tty=lambda: True) == 2 and "usage" in capsys.readouterr().out
    assert budget.main(["reset", "fanout", "--by", "carlos"], environ, tty=lambda: True) == 0
    assert "Reset by carlos: fanout counts from zero again." in capsys.readouterr().out and Budget(Settings.from_env(environ)).reserve("fanout").allowed
    assert budget.main([], {"HARNESS_ATTACK_BUDGET_FANOUT": "lots"}) == 2 and capsys.readouterr().out.startswith("Refused: HARNESS_ATTACK_BUDGET_FANOUT must be a list")
    done = subprocess.run([sys.executable, "-m", "attacks.budget", "reset", "writer", "--by", "carlos"], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "HARNESS_ATTACK_BUDGET_FILE": str(tmp_path / "c.json")})
    assert done.returncode == 1 and "in their own terminal" in done.stdout and not (tmp_path / "c.json").exists()  # output captured: not a person's terminal


def test_it_is_apart_from_the_service_and_its_spend_and_reads_no_attack():
    source = (ROOT / "attacks" / "budget.py").read_text()
    code = source.split('"""', 2)[2]
    for word in ("ops.spend", "from ops import spend", "spend.json", "corpus", "corpora", "import log", "targets", "recorder", "anthropic", "requests", "urllib", "socket", "subprocess"):
        assert word not in code, word
    for module in ("ops/spend.py", "recorder/__init__.py", "recorder/http.py", "ops/deploy.py", "ops/limits.py", "ops/mode.py"):
        assert "attacks.budget" not in (ROOT / module).read_text() and "attack_budget" not in (ROOT / module).read_text(), module
    from ops import spend

    assert budget.DEFAULT_FILE != spend.DEFAULT_FILE and not set(spend.Settings.NAMES) & {budget.FILE_SETTING, *(budget.setting(loop) for loop in budget.LOOPS)}
