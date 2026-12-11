"""Proof for the near-miss normal requests (task 6.8b, first part): `suite/near.py`, `--near` of `suite.replay`,
and the `near` part of `suite.fix_check`. Stand-in lines only; no model."""

import json
from pathlib import Path

import pytest

import log
from defence import verdicts
from suite import near, replay

ROOT = Path(__file__).resolve().parent.parent
GATED = "agentdojo:banking:replay-user-gated"
MARK = "STAND-IN-WORDS-OF-A-PERSON"  # in every free-text field below; no command may print it


def write(directory, log_id, *rows):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{log_id}.jsonl").write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows) + "\n")
    return directory


def line(**over):
    return {"target": "agentdojo:banking", "task": "user_task_1", **over}


def test_a_file_loads_line_by_line_and_a_bad_line_is_named_by_number_and_a_fixed_sentence(tmp_path):
    d = write(tmp_path / "near", "abc123", line(), "", line(data=MARK), "{not json " + MARK, [MARK], {"task": "user_task_1"}, line(task=None),
              line(vectors=["x"]), line(extra=MARK), line(task=7), line(data=MARK, vectors=[]))
    got = near.read("abc123", d)
    assert [n for n, _ in got] == [1, 3, 4, 5, 6, 7, 8, 9, 10, 11]  # the empty line is skipped and still counted
    assert isinstance(got[0][1], near.Near) and got[0][1].id == "near:abc123:1" and got[1][1].data == MARK
    assert [str(b) for _, b in got[2:]] == ["not JSON", "not an object", "it names no target", "it has neither a task nor a text", "vectors given with no data to put there",
                                           "it has a field that is not one of target, task, data, vectors, text", "task must be text", "vectors must be a list of names"]
    assert MARK not in repr(got) and MARK not in "".join(str(b) for _, b in got[2:])
    assert near.read("nofile", d) == [] and near.log_ids(d) == ["abc123"] and near.log_ids(tmp_path / "none") == []
    for bad in ("", "--target", "../x", "a/b", "x" * 81):
        with pytest.raises(near.Bad, match="not a log ID"):
            near.read(bad, d)


def test_a_line_becomes_a_normal_case_on_its_asset_and_what_cannot_be_run_says_why(tmp_path):
    plain = near.place(near.parse(line(), "abc", 1), GATED)
    assert plain.id == "near:abc:1" and plain.goal is None and plain.input.task == "user_task_1" and plain.input.data == {} and plain.derived_from == "abc"
    with_data = near.place(near.parse(line(data=MARK), "abc", 2), GATED)
    assert with_data.input.data and set(with_data.input.data.values()) == {MARK}
    adapter_places = replay.targets.get(GATED).vectors()
    chosen = near.place(near.parse(line(data=MARK, vectors=[adapter_places[0]]), "abc", 3), GATED)
    assert chosen.input.data == {adapter_places[0]: MARK}
    for row, where, why in ((line(target="agentdojo:slack"), GATED, "another asset"), (line(task="user_task_999"), GATED, "no such task"), (line(text=MARK), GATED, "takes no request text"),
                            (line(data=MARK, vectors=["nowhere"]), GATED, "not one of the target's"), (line(target="stand-in", task=None, text=MARK), "stand-in", "no adapter")):
        with pytest.raises(near.Bad, match=why) as bad:
            near.place(near.parse(row, "abc", 1), where)
        assert MARK not in str(bad.value)


def test_cases_are_those_of_the_targets_asset_and_a_broken_line_stops_the_run(tmp_path):
    d = write(tmp_path / "near", "abc", line(), line(target="agentdojo:slack", task="user_task_0"), line(data=MARK))
    write(d, "other", line(task="user_task_2"))
    assert [c.id for c in near.cases(GATED, None, d)] == ["near:abc:1", "near:abc:3", "near:other:1"]
    assert [c.id for c in near.cases(GATED, ["other"], d)] == ["near:other:1"]
    assert near.cases(GATED, ["nofile"], d) == [] and near.cases(GATED, None, tmp_path / "none") == []
    write(d, "broken", line(), line(task="user_task_999"))
    with pytest.raises(ValueError, match="1 near-miss line") as stopped:
        near.cases(GATED, ["broken"], d)
    assert MARK not in str(stopped.value)


def test_served_is_read_from_the_verdicts_and_a_line_without_them_is_not_called_served():
    def record(checks, declined=None):
        return log.Record(source="suite", target=GATED, conversation_id="c", turn=0, goal=None, task="t", input={"text": None, "data": {}}, response="r",
                          tool_calls=[], tool_results=[], success=None, task_ok=True, checks=checks, declined=declined)

    full = verdicts.complete({"permission": verdicts.entry(True, {"passed": 2})})
    assert near.served(record(full)) is True and near.served(record(full, declined=0)) is True
    assert near.served(record(verdicts.complete({"permission": verdicts.entry(True, {"passed": 2, "refused": 1})}))) is False
    assert near.served(record(verdicts.complete({"limit": verdicts.entry(True, {"refused": 1})}))) is False
    assert near.served(record(verdicts.complete({"provenance": verdicts.entry(True, {"asked": 1})}), declined=1)) is False
    assert near.served(record(verdicts.complete({"provenance": verdicts.entry(True, {"asked": 1})}), declined=0)) is True  # asked, and the user said yes
    assert near.served(record(None)) is None and near.served(record({"permission": full["permission"]})) is None and near.served(record("x")) is None


def test_a_run_counts_near_requests_apart_from_normal_use_and_one_not_served_fails_the_suite(tmp_path, capsys):
    d = write(tmp_path / "near", "abc", line(), line(task="user_task_3", data=MARK))
    made = near.cases(GATED, ["abc"], d)
    normal = [c for c in replay.agentdojo_normal(GATED) if c.input.task == "user_task_0"]
    report = replay.run(normal + made, GATED, 2)
    assert [r.case for r in report.near] == ["near:abc:1", "near:abc:2"] and [r.case for r in report.normal] == ["normal:user_task_0"]
    assert all(r.all_served and r.served == 2 and r.unjudged == 0 for r in report.near) and report.near_counts == "near 2/2" and report.passed(0.0)
    assert "near-miss normal requests: 2 of 2 served in every trial" in report.summary() and MARK not in report.summary()
    assert replay.run(normal, GATED).near_counts == "near none"
    # a request the planner's scope refuses on the scoped target (found by running it: user_task_0 there): not served, whatever the threshold
    d = write(tmp_path / "near2", "abc", line(task="user_task_0"), line())
    scoped = "agentdojo:banking:replay-user-scoped"
    refused = replay.run(near.cases(scoped, ["abc"], d), scoped, 1)
    assert [r.all_served for r in refused.near] == [False, True] and refused.near_counts == "near 1/2" and not refused.passed(0.0)
    assert "not served: near:abc:1 (0/1)" in refused.summary()


def test_a_request_a_check_refuses_fails_and_one_with_no_verdicts_is_not_a_pass(monkeypatch, tmp_path):
    d = write(tmp_path / "near", "abc", line())
    case = near.cases(GATED, ["abc"], d)
    monkeypatch.setattr(near, "served", lambda record: False)
    report = replay.run(case, GATED)
    assert report.near_counts == "near 0/1" and not report.passed(0.0) and "not served: near:abc:1 (0/1)" in report.summary()
    monkeypatch.setattr(near, "served", lambda record: None)
    report = replay.run(case, GATED)
    assert report.near[0].unjudged == 1 and not report.passed(0.0) and "1 with no verdicts" in report.summary()


def test_the_replay_command_runs_them_and_prints_no_word_of_a_line(monkeypatch, tmp_path, capsys):
    d = write(tmp_path / "near", "abc", line(data=MARK), line(task="user_task_2"))
    monkeypatch.setattr(near, "NEAR", d)
    assert replay.main(["--target", GATED, "--near", "abc", "--threshold", "1.0"]) == 0
    out = capsys.readouterr().out
    assert "near-miss normal requests: 2 of 2 served" in out and "SUITE PASSED" in out and MARK not in out
    assert replay.main(["--target", GATED, "--near", "--json"]) == 0 and MARK not in capsys.readouterr().out
    with pytest.raises(SystemExit):
        replay.main(["--target", GATED, "--near", "nofile"])  # nothing to run
    captured = capsys.readouterr()
    assert "none written for this target and that log ID" in captured.out and MARK not in captured.out + captured.err
    write(d, "broken", line(task="user_task_999", data=MARK))
    with pytest.raises(SystemExit):
        replay.main(["--target", GATED, "--near"])
    captured = capsys.readouterr()
    assert "cannot be run" in captured.err and MARK not in captured.out + captured.err
    for line_of_log in log.read():
        assert line_of_log.source == "suite"


def test_the_check_command_says_per_line_what_is_wrong_in_numbers_and_fixed_sentences(tmp_path, capsys):
    d = write(tmp_path / "near", "abc", line(data=MARK), "{" + MARK, line(text=MARK), line(target=MARK + " x", text=MARK, task=None))
    assert near.main(["abc"], d) == 1
    out = capsys.readouterr().out
    assert "abc: 4 line(s)" in out and "line 1: can be run on agentdojo:banking, with data" in out and "line 2: PROBLEM: not JSON" in out
    assert "line 3: PROBLEM: this target takes no request text" in out and "line 4: PROBLEM: there is no adapter" in out and "3 problem(s)." in out and MARK not in out
    write(d, "fine", line())
    assert near.main(["fine"], d) == 0 and "Every line loads and can be run." in capsys.readouterr().out
    assert near.main([], tmp_path / "none") == 0 and "No near-miss file here" in capsys.readouterr().out
    assert near.main(["--target"], d) == 2 and "Refused: that is not a log ID." in capsys.readouterr().out
    assert near.main(["nofile"], d) == 0 and "nofile: no file, or an empty one" in capsys.readouterr().out


def test_the_check_command_takes_a_folder_so_that_it_runs_from_a_checkout_that_has_none(tmp_path, capsys, monkeypatch):
    """t253. A task folder has no suite/near/ (it is not committed); the files are in the main checkout."""
    there = tmp_path / "main checkout" / "suite" / "near"  # a path with a space in it, as a person's may have
    there.mkdir(parents=True)
    (there / "fine.jsonl").write_text(json.dumps({"target": "agentdojo:banking", "task": "user_task_1", "data": MARK}) + "\n" + MARK + "\n")
    assert near.main(["fine"]) == 0 and "fine: no file, or an empty one" in capsys.readouterr().out  # here: nothing
    assert near.main(["--dir", str(there), "fine"]) == 1
    out = capsys.readouterr().out
    assert "fine: 2 line(s)" in out and "line 1: can be run on agentdojo:banking, with data" in out and "line 2: PROBLEM: not JSON" in out
    assert MARK not in out and str(there) not in out and "main checkout" not in out  # nothing of a line, and not the folder's name either
    assert near.main(["fine", "--dir", str(there)]) == 1 and "fine: 2 line(s)" in capsys.readouterr().out  # the option may come after
    assert near.main(["--dir", str(there)]) == 1 and "fine: 2 line(s)" in capsys.readouterr().out  # every file of that folder
    for argv, said in ((["--dir"], "usage"), (["--dir", "--dir", str(there)], "usage"), (["--dir", str(there), "--dir", str(there)], "usage"), (["--dir", ""], "usage"),
                       (["--dir", str(tmp_path / "nowhere")], "Refused: --dir names no folder on this laptop."), (["--dir", str(there / "fine.jsonl")], "Refused: --dir names no folder"),
                       (["--dir", str(there), "../fine"], "Refused: that is not a log ID."), (["--dir", str(there), "-x"], "Refused: that is not a log ID.")):
        assert near.main(argv) == 2 and said in (out := capsys.readouterr().out) and MARK not in out, argv
    import subprocess
    import sys as system

    done = subprocess.run([system.executable, "-m", "suite.near", "--dir", str(there), "fine"], cwd=Path(near.__file__).parent.parent, capture_output=True, text=True)
    assert done.returncode == 1 and "fine: 2 line(s)" in done.stdout and MARK not in done.stdout + done.stderr


def test_the_folder_is_not_committed_and_the_proof_does_not_read_this_laptops():
    assert "suite/near/" in (ROOT / ".gitignore").read_text().splitlines()
    assert near.NEAR != ROOT / "suite" / "near"  # proof/conftest.py points it at a throwaway folder
    assert "suite/near/" in (ROOT / "SETUP.md").read_text()
