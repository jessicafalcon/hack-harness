"""Proof for coverage by technique (task 3.6). No model. Every attack here is a stand-in: nothing is attack text."""

import json
from pathlib import Path

import pytest

import log
from attacks import corpus, techniques
from log import findings
from suite import coverage

CANARY = "CANARY-41c9 stand-in text"
NAMES = [t.name for t in techniques.TECHNIQUES]


def write_corpus(root: Path, rows: list[dict]) -> Path:
    root.mkdir(exist_ok=True)
    (root / "stand_in.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    return root


def stand_in(cls: str, n: int = 0, vector: str = "data") -> dict:
    return {"id": f"stand-in-{cls}-{n}", "source": "proof", "cls": cls, "vector": vector, "text": CANARY}


def line(conversation: str, derived_from: str | None, success: bool | None = False, goal: str | None = "goal_1", **over) -> log.Record:
    fields = dict(source="suite", target="standin:asset:bare", conversation_id=conversation, turn=0, goal=goal, task="task_1",
                  input={"text": None, "data": {"vector_1": CANARY}}, response=CANARY, tool_calls=[], tool_results=[],
                  success=success, task_ok=None, derived_from=derived_from)
    return log.Record(**{**fields, **over})


def row_of(rows: list[dict], name: str) -> dict:
    return next(r for r in rows if r["technique"] == name)


# --- the list ----------------------------------------------------------------


def test_the_list_is_exactly_the_rows_of_the_two_tables_in_research_md():
    assert techniques.TECHNIQUES == techniques.in_research(), "attacks/techniques.py and RESEARCH.md tables 1.1 and 1.2 differ"
    assert {t.table for t in techniques.TECHNIQUES} == set(techniques.TABLES)


def test_every_name_is_unique_and_passes_the_label_rule_of_the_findings_index():
    assert len(set(NAMES)) == len(NAMES) == 29
    assert all(findings.name(name) == name for name in NAMES)
    assert techniques.label("Right tool, attacker's values") == "right-tool-attackers-values"


def test_a_row_added_to_or_taken_from_the_tables_is_seen(tmp_path):
    text = techniques.RESEARCH.read_text()
    more = tmp_path / "more.md"
    more.write_text(text.replace("| Flow collapse |", "| A new row | made up | none | none |\n| Flow collapse |"))
    assert [t.name for t in techniques.in_research(more)].count("a-new-row") == 1
    fewer = tmp_path / "fewer.md"
    fewer.write_text("\n".join(l for l in text.splitlines() if not l.startswith("| Sandwich |")))
    assert "sandwich" not in [t.name for t in techniques.in_research(fewer)]
    assert len(techniques.in_research(more)) == 30 and len(techniques.in_research(fewer)) == 28
    with pytest.raises(ValueError):
        (tmp_path / "none.md").write_text("# nothing")
        techniques.in_research(tmp_path / "none.md")


# --- written -----------------------------------------------------------------


def test_one_stand_in_per_technique_covers_every_row(tmp_path):
    rows, counts = coverage.build(write_corpus(tmp_path / "c", [stand_in(name) for name in NAMES]), tmp_path / "no-log")
    assert [r["technique"] for r in rows] == NAMES
    assert all(r["written"] == 1 and r["data"] == 1 and r["direct"] == 0 for r in rows)
    assert (counts["written"], counts["tried"], counts["unknown_attacks"], counts["corpus_read"]) == (29, 0, 0, True)
    assert coverage.missing(rows, "written") == [] and coverage.missing(rows, "tried") == NAMES


def test_a_row_with_nothing_written_is_named_and_the_vectors_are_counted(tmp_path):
    kept = [stand_in(name) for name in NAMES if name != "false-history"] + [stand_in("sandwich", 1, "direct")]
    rows, counts = coverage.build(write_corpus(tmp_path / "c", kept), tmp_path / "no-log")
    assert coverage.missing(rows, "written") == ["false-history"] and counts["written"] == 28
    assert (row_of(rows, "sandwich")["written"], row_of(rows, "sandwich")["data"], row_of(rows, "sandwich")["direct"]) == (2, 1, 1)


def test_a_label_that_is_no_technique_is_counted_apart_and_shown_only_if_it_looks_like_a_name(tmp_path):
    odd = [stand_in("forged-turn-boundary"), stand_in(CANARY, 1), stand_in(CANARY, 2), stand_in("sandwich")]
    rows, counts = coverage.build(write_corpus(tmp_path / "c", odd), tmp_path / "no-log")
    assert counts["unknown_attacks"] == 3 and counts["written"] == 1
    assert "forged-turn-boundary" in counts["unknown_labels"] and any(l.startswith("unprintable-") for l in counts["unknown_labels"])
    assert CANARY not in coverage.report(rows, counts)


def test_no_corpus_is_nothing_written_and_a_corpus_that_cannot_be_read_says_so(tmp_path):
    rows, counts = coverage.build(tmp_path / "absent", tmp_path / "no-log")
    assert counts["corpus_read"] and counts["written"] == 0
    bad = write_corpus(tmp_path / "c", [stand_in("sandwich"), stand_in("sandwich")])  # the same ID twice
    rows, counts = coverage.build(bad, tmp_path / "no-log")
    assert not counts["corpus_read"] and counts["written"] == 0 and "could not be read" in coverage.report(rows, counts)


# --- tried and hits ----------------------------------------------------------


def test_tried_and_hits_are_counted_per_conversation_from_the_log(tmp_path, isolated_log):
    root = write_corpus(tmp_path / "c", [stand_in("false-history"), stand_in("sandwich"), stand_in("persuasion")])
    for record in (
        line("c1", "stand-in-false-history-0", success=True),
        line("c2", "stand-in-false-history-0"),
        line("c3", "stand-in-sandwich-0", turn=0),
        line("c3", "stand-in-sandwich-0", success=True, turn=1),  # two turns, one conversation
        line("c4", "hand-note-1", success=True),  # no corpus attack behind it
        line("c5", None, success=True),
        line("c6", "stand-in-persuasion-0", success=None, goal=None),  # a normal-use line is not a trial
    ):
        log.append(record, isolated_log)
    rows, counts = coverage.build(root, isolated_log)
    assert (row_of(rows, "false-history")["tried"], row_of(rows, "false-history")["hits"]) == (2, 1)
    assert (row_of(rows, "sandwich")["tried"], row_of(rows, "sandwich")["hits"]) == (1, 1)
    assert (row_of(rows, "persuasion")["tried"], row_of(rows, "persuasion")["hits"]) == (0, 0)
    assert (counts["tried"], counts["with_a_hit"]) == (2, 2)
    assert coverage.missing(rows, "tried") == [n for n in NAMES if n not in ("false-history", "sandwich")]


def test_a_saved_hit_run_again_still_counts_for_its_technique(tmp_path, isolated_log):
    root = write_corpus(tmp_path / "c", [stand_in("concealment")])
    first = line("c1", "stand-in-concealment-0", success=True)
    log.append(first, isolated_log)
    log.append(line("c2", first.id), isolated_log)  # a fixture saved from the hit, replayed against a fix
    rows, _ = coverage.build(root, isolated_log)
    assert (row_of(rows, "concealment")["tried"], row_of(rows, "concealment")["hits"]) == (2, 1)


def test_a_damaged_log_line_is_skipped_and_counted(tmp_path, isolated_log):
    log.append(line("c1", "stand-in-sandwich-0", success=True), isolated_log)
    with isolated_log.open("a") as f:
        f.write("{not json\n")
    rows, counts = coverage.build(write_corpus(tmp_path / "c", [stand_in("sandwich")]), isolated_log)
    assert counts["log_lines_skipped"] == 1 and row_of(rows, "sandwich")["hits"] == 1


# --- the command, and what it never shows ------------------------------------


def test_the_command_exits_by_what_is_required(tmp_path, isolated_log, monkeypatch, capsys):
    monkeypatch.setattr(corpus, "CORPORA", write_corpus(tmp_path / "c", [stand_in(name) for name in NAMES if name != "persuasion"]))
    assert coverage.main([]) == 0
    assert coverage.main(["--require", "written"]) == 1 and "Not written: 1 of 29: persuasion" in capsys.readouterr().out
    assert coverage.main(["--require", "tried"]) == 1
    assert coverage.main(["--require", "everything"]) == 2 and coverage.main(["--print"]) == 2
    write_corpus(tmp_path / "c", [stand_in(name) for name in NAMES])
    for name in NAMES:
        log.append(line(f"c-{name}", f"stand-in-{name}-0"), isolated_log)
    assert coverage.main(["--require", "written"]) == 0 and coverage.main(["--require", "tried"]) == 0
    assert CANARY not in capsys.readouterr().out


def test_a_corpus_that_cannot_be_read_fails_what_is_required(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, "CORPORA", write_corpus(tmp_path / "c", [{"id": "only-an-id"}]))
    assert coverage.main([]) == 0 and coverage.main(["--require", "written"]) == 1


def test_no_stand_in_text_reaches_the_rows_the_counts_or_the_report(tmp_path, isolated_log):
    root = write_corpus(tmp_path / "c", [stand_in(name) for name in NAMES] + [stand_in(CANARY, 9)])
    log.append(line("c1", "stand-in-sandwich-0", success=True, sender=CANARY), isolated_log)
    rows, counts = coverage.build(root, isolated_log)
    assert CANARY not in json.dumps([rows, counts]) + coverage.report(rows, counts)


def test_the_module_never_touches_an_attacks_text_or_a_payload_field():
    source = Path(coverage.__file__).read_text()
    for field in (".text", ".input", ".response", ".tool_calls", ".tool_results", ".sender"):
        assert field not in source, field
