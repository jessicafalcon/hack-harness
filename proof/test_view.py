"""Proof for the one view (task 8.4a). No model, no network: the sources are stand-ins or files in a throwaway folder."""

import json
import os
import subprocess
import sys
from pathlib import Path

from ops import view

ROOT = Path(__file__).resolve().parent.parent
NOW = 1_800_000_000.0
CANARY = "CANARY-7f3a stand-in payload with spaces"  # stands for text that must not reach the screen


def sources(**over):
    base = {
        "team": lambda: "version 9, 4 position(s) landed, head abc1234567\nopen tasks:\n  t9  sofia-1  ops/limits.py notes/sofia-1/  (approved by jessica)",
        "notes": lambda: [("t9", "sofia-1"), ("t7", "carlos-2")],
        "freeze": lambda: None,
        "release": lambda: {"readable": True, "live": "3fa1c20b7e11", "running": True, "answers": True, "set_by": "sofia", "set_at": NOW - 720, "how": "deploy",
                            "rollback_goes_to": "0aa1c20b7e22", "withdrawn": ["1bb1c20b7e33"]},
        "mode": lambda: {"level": "read-only", "readable": True, "set_by": "sofia", "set_at": NOW - 7200, "changes_kept": 2},
        "spend": lambda: {"readable": True, "total_usd": 3.5, "since_lift_usd": 1.25, "cap_usd": 5.0, "tripped": False, "refusing": False, "turns": 40, "unknown_turns": 0,
                          "lifts": 1, "window_minutes": 10.0, "alarm_usd": 2.0},
        "attack": lambda: {"readable": True, "resets": 0, "loops": {
            "writer": {"set": True, "caps": {"attempts": 200, "usd": 5.0}, "used": {"attempts": 50, "tokens": 9000, "usd": 4.5}, "unknown": 2, "share": 0.9, "warn": True, "refusing": False},
            "fanout": {"set": False, "caps": {}, "used": {"attempts": 0, "tokens": 0, "usd": 0.0}, "unknown": 0, "share": None, "warn": False, "refusing": True}}},
        "alerts": lambda: {"looked": NOW - 30, "count": 2, "whole": True, "skipped": 0,
                           "last": [{"time": NOW - 60, "kind": "hit", "text": "HIT: 1 success mark(s) on agentdojo:banking."}, {"time": NOW - 4000, "kind": "down", "text": "DOWN: release x."}]},
        "log": lambda: {"bytes": 123456, "written": NOW - 5},
        "findings": lambda: {"count": 39, "built": NOW - 86400 * 2},
    }
    return {**base, **over}


def screen(**over) -> str:
    return view.render(view.gather(sources(**over)), NOW)


def test_one_screen_says_each_thing_from_its_source_with_ages_in_words():
    said = screen()
    for words in ("t9 sofia-1 ops/limits.py notes/sofia-1/ (approved by jessica)", "2 not yet gathered, newest first: t9 (sofia-1), t7 (carlos-2)", "Freeze    off",
                  "3fa1c20b7e11 is live, running, answers; set by sofia 12 minute(s) ago (deploy); a rollback goes to 0aa1c20b7e22; 1 withdrawn",
                  "READ-ONLY, set by sofia 2 hour(s) ago", "Attack    writer: AT 80% OR MORE. 50 of 200 attempts, $4.50 of $5.00 (90%); 2 attempt(s) of unknown cost",
                  "          fanout: no budget set, so every attempt is refused (0 attempt(s) counted so far)", "$1.25 since the last lift, cap $5.00 (25%); $3.50 in all over 40 turn(s)", "alarm at $2.00 in 10 minutes",
                  "2 in the file, the last 2 newest first; the sentinel last looked 30 second(s) ago", "1 minute(s) ago: [hit] HIT: 1 success mark(s) on agentdojo:banking.",
                  "123,456 bytes, last written 5 second(s) ago", "39 in the index, built 2 day(s) ago"):
        assert words in said, words
    assert said.index("[hit]") < said.index("[down]")


def test_what_is_wrong_is_said_in_capitals_in_its_own_line():
    said = screen(
        release=lambda: {"readable": True, "live": "3fa1c20b7e11", "running": False, "answers": False, "set_by": "sofia", "set_at": NOW, "how": "rollback", "rollback_goes_to": None, "withdrawn": []},
        mode=lambda: {"level": "off", "readable": False, "set_by": None, "set_at": None, "changes_kept": None},
        spend=lambda: {**sources()["spend"](), "refusing": True, "tripped": True},
        freeze=lambda: {"frozen": True, "since": "abcdef0123456789", "by": "jessica", "time": NOW - 3600, "overrides": [{"path": "x", "by": "j", "reason": "r"}]},
    )
    for words in ("NOT RUNNING, DOES NOT ANSWER", "no release to roll back to", "THE MODE FILE CANNOT BE READ", "REFUSING EVERY REQUEST. $1.25",
                  "ON since commit abcdef012345, set by jessica 1 hour(s) ago; 1 exception(s)"):
        assert words in said, words
    assert "THE DEPLOY RECORD CANNOT BE READ" in screen(release=lambda: {"readable": False, "live": None})
    assert "THE SPEND FILE CANNOT BE READ: with a cap set" in screen(spend=lambda: {"readable": False, "cap_usd": 5.0})
    assert "no release is live" in screen(release=lambda: {"readable": True, "live": None})


def test_a_source_that_fails_or_has_an_unexpected_shape_is_one_line_and_the_rest_is_shown():
    def broken():
        raise OSError(CANARY)

    said = screen(team=broken, spend=lambda: {"readable": True}, alerts=lambda: CANARY, mode=broken)
    assert "Team      NOT READ (OSError)" in said and "Spend     NOT READ (KeyError)" in said and "Alerts    NOT READ (TypeError)" in said and "Mode      NOT READ (OSError)" in said
    assert "3fa1c20b7e11 is live" in said and "39 in the index" in said and "CANARY" not in said
    assert "Notes     NOT READ" in view.render({}, NOW)  # nothing gathered at all is still a screen


def test_names_from_files_are_shown_as_names_or_as_a_hash_and_long_lists_are_cut():
    said = screen(
        notes=lambda: [(f"t{n}", "sofia-1") for n in range(30, 0, -1)] + [(CANARY, CANARY)],
        release=lambda: {**sources()["release"](), "set_by": CANARY, "how": CANARY, "live": CANARY, "rollback_goes_to": CANARY},
        mode=lambda: {"level": CANARY, "readable": True, "set_by": CANARY, "set_at": CANARY, "changes_kept": 1},
        team=lambda: "version 9\nopen tasks:\n" + "\n".join(f"  t{n}  sofia-{n}  ops/" for n in range(40)),
    )
    assert "CANARY" not in said and "stand-in payload" not in said and said.count("unprintable-") >= 5
    assert "31 not yet gathered" in said and "and 23 older" in said and "t22 (sofia-1)" not in said
    assert "and 28 more line(s): uv run python -m ops.team status" in said and "at an unknown time" in said


def test_the_alerts_are_read_from_the_end_of_the_file_one_line_each_and_cut(tmp_path):
    assert view.alerts(tmp_path) == {"looked": None, "count": 0, "last": [], "skipped": 0}
    rows = [{"time": NOW - n, "kind": "hit", "key": "k", "text": f"alert {n}"} for n in range(9, 0, -1)]
    rows.append({"time": "soon", "kind": CANARY, "key": "k", "text": "two\nlines \x1b[31m and " + "x" * 1000})
    (tmp_path / "alerts.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows) + CANARY + "\n[1]\n" + json.dumps({"time": 1}) + "\n")
    (tmp_path / "state.json").write_text("{}")
    seen = view.alerts(tmp_path)
    assert seen["count"] == 10 and seen["skipped"] == 3 and seen["whole"] and seen["looked"] is not None
    assert [a["text"] for a in seen["last"]][1:] == ["alert 1", "alert 2", "alert 3", "alert 4"]
    newest = seen["last"][0]
    assert newest["time"] is None and newest["kind"].startswith("unprintable-") and len(newest["text"]) <= view.ALERT_CHARS and "\n" not in newest["text"] and "\x1b" not in newest["text"]
    said = view.render({"alerts": ("ok", seen)}, NOW)
    assert "10 in the file, the last 5 newest first" in said and "3 line(s) not readable" in said and "at an unknown time: [unprintable-" in said
    with (tmp_path / "alerts.jsonl").open("a") as out:  # a file longer than the end that is read
        for n in range(4000):
            out.write(json.dumps({"time": NOW, "kind": "down", "key": "k", "text": "y" * 100}) + "\n")
    assert "more than " in view.render({"alerts": ("ok", view.alerts(tmp_path))}, NOW)


def test_of_the_log_only_its_size_and_time_are_read_and_the_script_names_no_payload_field():
    import log

    source = (ROOT / "ops" / "view.py").read_text()
    assert "st_size" in source and "log.log_path()" in source
    for field in log.PAYLOAD_FIELDS:
        assert f".{field}" not in source and f'"{field}"' not in source, field
    assert "open(" not in source.split("def log_file")[1].split("def findings_file")[0]  # the log is never opened


def test_the_command_prints_one_screen_and_writes_nothing(tmp_path):
    state = tmp_path / "state"
    (state / "sentinel").mkdir(parents=True)
    (state / "sentinel" / "alerts.jsonl").write_text(json.dumps({"time": 1.0, "kind": "test", "key": "test", "text": "Test alert from the sentinel. Nothing is wrong."}) + "\n")
    logged = tmp_path / "results.jsonl"
    logged.write_text(CANARY + "\n")
    env = {**os.environ, "HARNESS_SENTINEL_DIR": str(state / "sentinel"), "HARNESS_MODE_FILE": str(state / "mode.json"), "HARNESS_LOG": str(logged),
           "HARNESS_FINDINGS": str(tmp_path / "findings.jsonl"), "HARNESS_SPEND_FILE": str(state / "spend.json"), "HARNESS_DEPLOY_DIR": str(state / "deploy"),
           "HARNESS_ATTACK_BUDGET_FILE": str(state / "attack_budget.json")}
    before = sorted(str(p) for p in tmp_path.rglob("*"))
    done = subprocess.run([sys.executable, "-c", "import sys; from ops import view; view.SOURCES['team'] = lambda: 'no open task'; raise SystemExit(view.main(sys.argv[1:]))"],
                          cwd=ROOT, capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
    for words in ("One view.", "Team      no open task", "Attack    writer: no budget set, so every attempt is refused", "[test] Test alert from the sentinel", "Mode      normal (never set)", f"{len(CANARY) + 1} bytes", "no index built"):
        assert words in done.stdout, (words, done.stdout)
    assert "CANARY" not in done.stdout and sorted(str(p) for p in tmp_path.rglob("*")) == before  # nothing made, nothing kept
    (state / "attack_budget.json").write_text(json.dumps({"loops": {"writer": {"attempts": 3, "tokens": 0, "usd": 0.0, "unknown": 3},
                                                                    "fanout": {"attempts": 0, "tokens": 0, "usd": 0.0, "unknown": 0}}, "resets": []}))
    (state / "spend.json").write_text(json.dumps({"total_usd": 6.0, "since_lift_usd": 5.5, "turns": 3, "unknown_turns": 0, "tripped": True, "lifts": []}))
    (state / "mode.json").write_text(CANARY)
    capped = subprocess.run([sys.executable, "-c", "import sys; from ops import view; view.SOURCES['team'] = lambda: 'no open task'; raise SystemExit(view.main(sys.argv[1:]))"],
                            cwd=ROOT, capture_output=True, text=True, env={**env, "HARNESS_SPEND_CAP_USD": "5", "HARNESS_ATTACK_BUDGET_WRITER": "attempts=3"})
    assert "writer: USED UP, REFUSING. 3 of 3 attempts (100%); 3 attempt(s) of unknown cost" in capped.stdout, capped.stdout
    assert "REFUSING EVERY REQUEST. $5.50 since the last lift, cap $5.00 (110%); $6.00 in all over 3 turn(s)" in capped.stdout, capped.stdout
    assert "THE MODE FILE CANNOT BE READ" in capped.stdout and "CANARY" not in capped.stdout
    assert sorted(p.name for p in state.iterdir()) == ["attack_budget.json", "mode.json", "sentinel", "spend.json"]  # still no lock, no copy
    refused = subprocess.run([sys.executable, "-m", "ops.view", "--anything"], cwd=ROOT, capture_output=True, text=True)
    assert refused.returncode == 2 and "usage" in refused.stdout
