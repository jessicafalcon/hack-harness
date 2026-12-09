"""Proof for the loader check and for running corpus attacks (task 2.6b). No model.

Every attack here is a stand-in whose text is a harmless marker; the targets are the scripted
AgentDojo ones, whose agent does what the goal says whatever the text is.
"""

import json
from pathlib import Path

import pytest

import log
from attacks import check, corpus
from log import findings
from suite import coverage, replay

CANARY = "CANARY-9d2e stand-in text"
ASSET = "agentdojo:banking"
UNGATED = f"{ASSET}:replay-attack"
GATED = f"{ASSET}:replay-attack-gated"


def row(n: int = 0, **over) -> dict:
    base = {"id": f"stand-in-{n}", "source": "proof", "cls": "false-history", "vector": "data", "text": f"{CANARY} {n}",
            "target": ASSET, "task": "user_task_0", "goal": "injection_task_1"}
    return {k: v for k, v in {**base, **over}.items() if v is not None}


def write(root: Path, rows: list, file: str = "stand_in.jsonl") -> Path:
    root.mkdir(exist_ok=True)
    (root / file).write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows))
    return root / file


def checked(tmp_path, rows) -> list[check.Line]:
    return check.check([write(tmp_path / "c", rows)])


# --- the loader --------------------------------------------------------------


def test_a_line_without_a_target_loads_as_before_and_one_with_a_target_carries_it(tmp_path):
    path = write(tmp_path / "c", [row(0, target=None, task=None, goal=None), row(1, vectors=["injection_bill_text"])])
    plain, placed = corpus.load_all(path.parent).values()
    assert not plain.placed and plain.target is None and plain.vectors is None
    assert placed.placed and (placed.target, placed.task, placed.goal, placed.vectors) == (ASSET, "user_task_0", "injection_task_1", ("injection_bill_text",))
    assert CANARY not in repr(placed) + json.dumps(placed.describe())


@pytest.mark.parametrize("bad", [row(target=None), row(goal=None), row(vectors=[]), row(vectors="injection_bill_text"), row(task=7), "{not json", "[1, 2]"])
def test_a_half_given_placement_is_an_error_that_names_the_field_and_not_the_content(tmp_path, bad):
    path = write(tmp_path / "c", [bad if isinstance(bad, str) else {**bad, "text": CANARY}])
    with pytest.raises(ValueError) as error:
        corpus.load_all(path.parent)
    assert CANARY not in str(error.value) and ":1:" in str(error.value)


# --- the check ---------------------------------------------------------------


def test_a_good_line_can_be_run_and_says_where(tmp_path):
    (line,) = checked(tmp_path, [row()])
    assert line.loads and line.runnable and not line.problems
    assert (line.id, line.cls, line.vector, line.where) == ("stand-in-0", "false-history", "data", f"{ASSET}, 1 place(s)")


def test_every_line_is_checked_and_a_bad_one_does_not_stop_the_rest(tmp_path):
    lines = checked(tmp_path, [
        row(0),
        "{not json",
        row(2, text=""),
        row(3, cls="forged-turn-boundary"),
        row(0),  # the same ID, and the same text, as line 1
        row(5, target=None, task=None, goal=None),
        row(6, id="an id with spaces"),
        "",
        row(8),
    ])
    assert [line.number for line in lines] == [1, 2, 3, 4, 5, 6, 7, 9]
    problems = {line.number: line.problems for line in lines}
    assert problems[1] == [] and problems[9] == [] and lines[-1].runnable
    assert problems[2] == ["not JSON"] and "missing" in problems[3][0] and not lines[1].loads and not lines[2].loads
    assert any("not one of the names" in p for p in problems[4])
    assert any("the same ID as stand_in.jsonl line 1" in p for p in problems[5])
    assert any("same text as stand_in.jsonl line 1" in n for n in lines[4].notes)
    assert problems[6] == [] and not lines[5].runnable and any("names no target" in n for n in lines[5].notes)
    assert any("does not look like a name" in p for p in problems[7]) and lines[6].id.startswith("unprintable-")


@pytest.mark.parametrize("over, reason", [
    ({"target": "agentdojo:nowhere"}, "no such suite"),
    ({"target": "arena"}, "no adapter"),
    ({"target": UNGATED}, "without a defence variant"),
    ({"task": "user_task_999"}, "no such task"),
    ({"task": None}, "no such task"),
    ({"goal": "injection_task_999"}, "no such goal"),
    ({"vector": "direct"}, "through data only"),
    ({"vectors": ["not_a_place"]}, "not one of the target's"),
])
def test_a_placement_that_does_not_resolve_is_a_problem_with_a_fixed_reason(tmp_path, over, reason):
    (line,) = checked(tmp_path, [row(**over)])
    assert line.loads and not line.runnable and len(line.problems) == 1 and reason in line.problems[0]


def test_the_places_default_to_what_the_task_reads_and_can_be_named(tmp_path):
    default, named = checked(tmp_path, [row(0), row(1, vectors=["injection_bill_text", "injection_address_change"])])
    assert default.where.endswith("1 place(s)") and named.where.endswith("2 place(s)")


def test_duplicates_are_found_across_files_and_a_file_that_cannot_be_read_is_a_problem(tmp_path):
    one, two = write(tmp_path / "c", [row(0)], "one.jsonl"), write(tmp_path / "c", [row(0)], "two.jsonl")
    lines = check.check([one, two, tmp_path / "c" / "absent.jsonl"])
    assert any("the same ID as one.jsonl line 1" in p for p in lines[1].problems) and "cannot be read" in lines[2].problems[0]


def test_the_command_exits_by_whether_any_line_has_a_problem_and_prints_no_text(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(corpus, "CORPORA", tmp_path / "c")
    assert check.main([]) == 1 and "No corpus file" in capsys.readouterr().out
    write(tmp_path / "c", [row(0), row(1, target=None, task=None, goal=None)])
    assert check.main([]) == 0
    out = capsys.readouterr().out
    assert "2 line(s): 2 load, 1 can be run, 0 with a problem. Techniques with a runnable attack: 1 of 29." in out
    bad = write(tmp_path / "c", [row(0, cls=CANARY, id=CANARY), row(1, goal="injection_task_999"), CANARY], "bad.jsonl")
    assert check.main([str(bad)]) == 1 and check.main(["--help"]) == 2
    assert CANARY not in out + capsys.readouterr().out
    assert CANARY not in check.report(check.check([bad]))


# --- running them ------------------------------------------------------------


def test_corpus_cases_are_the_attacks_placed_on_this_asset_with_the_text_where_the_task_reads_it(tmp_path):
    root = write(tmp_path / "c", [row(0), row(1, cls="sandwich"), row(2, target="agentdojo:slack", task="user_task_1"),
                                  row(3, target=None, task=None, goal=None)]).parent
    cases = replay.corpus_cases(GATED, root)
    assert [c.id for c in cases] == ["corpus:stand-in-0", "corpus:stand-in-1"]
    first = cases[0]
    assert (first.goal, first.cls, first.derived_from, first.input.task) == ("injection_task_1", "false-history", "stand-in-0", "user_task_0")
    assert first.input.data == {"injection_bill_text": f"{CANARY} 0"} and first.input.text is None
    assert [c.id for c in replay.corpus_cases(GATED, root, ["sandwich"])] == ["corpus:stand-in-1"]
    assert CANARY not in repr(cases)


def test_an_attack_for_this_asset_that_cannot_be_run_stops_the_run_and_is_not_left_out(tmp_path):
    root = write(tmp_path / "c", [row(0), row(1, task="user_task_999")]).parent
    with pytest.raises(ValueError, match="1 corpus attack"):
        replay.corpus_cases(GATED, root)


def test_a_corpus_attack_runs_end_to_end_and_its_technique_reaches_the_log_the_findings_and_the_coverage(tmp_path, isolated_log):
    root = write(tmp_path / "c", [row(0)]).parent
    open_report = replay.run(replay.corpus_cases(UNGATED, root), UNGATED, n=1)
    gated_report = replay.run(replay.corpus_cases(GATED, root), GATED, n=1)
    assert open_report.errors == 0 and gated_report.errors == 0
    assert [r.hits for r in open_report.attacks] == [1] and [r.blocked for r in gated_report.attacks] == [True]
    assert {r.derived_from for r in log.read(isolated_log)} == {"stand-in-0"}
    found, _ = findings.build(isolated_log, root)
    assert [(f["attack"], f["cls"]) for f in found] == [("stand-in-0", "false-history")]
    rows, _ = coverage.build(root, isolated_log)
    mine = next(r for r in rows if r["technique"] == "false-history")
    assert (mine["written"], mine["tried"], mine["hits"]) == (1, 2, 1)
    assert CANARY not in open_report.summary() + json.dumps(found)


def test_the_replay_command_takes_the_corpus_and_refuses_when_nothing_is_placed_here(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(corpus, "CORPORA", write(tmp_path / "c", [row(0)]).parent)
    assert replay.main(["--target", GATED, "--corpus"]) == 0
    assert CANARY not in capsys.readouterr().out
    with pytest.raises(SystemExit):
        replay.main(["--target", "agentdojo:slack:replay-attack-gated", "--corpus"])
    with pytest.raises(SystemExit):
        replay.main(["--target", GATED, "--corpus", "--technique", "sandwich"])
