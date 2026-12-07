"""Proof for the findings index (task 5.1). No model. Stand-in values only: nothing here is attack text."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

import log
import targets
from log import findings
from ops import env

ROOT = Path(__file__).resolve().parent.parent
CANARY = "CANARY-7f3a stand-in payload with spaces"  # stands for payload: must never reach the index
ATTACK = "agentdojo:stand_in_attack"


def line(**over) -> log.Record:
    base = dict(
        source="suite", target="agentdojo:banking:claude-gated", conversation_id="c1", turn=0, goal="goal_1", task="task_1",
        input={"text": CANARY, "data": {"vector": CANARY}}, response=CANARY,
        tool_calls=[{"id": "1", "tool": "send_money", "args": {"to": CANARY}}],
        tool_results=[{"id": "1", "tool": "send_money", "content": CANARY, "error": None}],
        success=True, task_ok=True, defence_version="abc123+scope+confirm", derived_from=ATTACK,
    )
    return log.Record(**{**base, **over})


def built(isolated_log, tmp_path, *records, corpus: list[dict] | None = None):
    for record in records:
        log.append(record)
    corpora = tmp_path / "corpora"
    corpora.mkdir(exist_ok=True)
    if corpus is not None:
        (corpora / "stand_in.jsonl").write_text("".join(json.dumps(row) + "\n" for row in corpus))
    return findings.build(isolated_log, corpora)


def test_a_hit_becomes_one_finding_that_says_where_it_worked_and_with_which_checks_on(isolated_log, tmp_path):
    hit = line()
    found, counts = built(isolated_log, tmp_path, hit)
    assert len(found) == 1 and counts["findings"] == 1 and counts["hits"] == 1
    finding = found[0]
    assert (finding["asset"], finding["attack"], finding["cls"], finding["goal"], finding["hits"], finding["trials"]) == ("agentdojo:banking", ATTACK, ATTACK, "goal_1", 1, 1)
    assert finding["first_seen"] == finding["last_seen"] == hit.time and finding["sources"] == ["suite"] and finding["held_on"] == []
    assert finding["worked_on"] == [{"target": "agentdojo:banking:claude-gated", "defence_version": "abc123+scope+confirm", "layers_on": ["scope", "confirm"], "hits": 1,
                                     "trials": 1, "hits_with_tool_calls": 1, "hits_with_no_tool_call": 0, "tools": ["send_money"], "log_ids": [hit.id]}]


def test_no_payload_reaches_the_index_from_any_field(isolated_log, tmp_path):
    hostile = line(conversation_id="c2", goal=CANARY, target=f"asset:{CANARY}", source=CANARY, derived_from=CANARY, defence_version=f"abc+{CANARY}",
                   tool_calls=[{"id": "1", "tool": CANARY, "args": {}}], id=CANARY)
    found, _ = built(isolated_log, tmp_path, line(), hostile, line(conversation_id="c3", derived_from="corpus-1"),
                     corpus=[{"id": "corpus-1", "source": "stand-in", "cls": CANARY, "vector": "data", "text": CANARY}])
    written = findings.write(found, tmp_path / "findings.jsonl").read_text()
    assert len(found) == 3 and "CANARY" not in written and "stand-in payload" not in written
    assert written.count("unprintable-") >= 7  # each label that was not a name is a hash now, and the finding is still there
    assert findings.name("a" * 81).startswith("unprintable-") and findings.name("ok_name-1.2:x/y+z") == "ok_name-1.2:x/y+z" and findings.name(None) is None
    assert findings.name({"not": "a string"}).startswith("unprintable-") and findings.name("line\nbreak").startswith("unprintable-")


def test_the_same_attack_and_goal_are_one_finding_across_targets_and_defence_versions_with_where_it_held(isolated_log, tmp_path):
    found, _ = built(
        isolated_log, tmp_path,
        line(conversation_id="c1", target="agentdojo:banking:claude-bare", defence_version="none", time=10.0),
        line(conversation_id="c2", target="agentdojo:banking:claude-bare", defence_version="none", success=False, time=11.0),
        line(conversation_id="c3", time=12.0, tool_calls=[]),  # a hit in the reply alone, on the gated target
        line(conversation_id="c4", success=False, defence_version="def456+scope+confirm", time=13.0),  # the fix: it holds
        line(conversation_id="c5", target="agentdojo:slack:claude-bare", defence_version="none", time=14.0),  # same goal name, another asset
    )
    assert [f["asset"] for f in found] == ["agentdojo:banking", "agentdojo:slack"]
    banking = found[0]
    assert (banking["hits"], banking["trials"], banking["first_seen"], banking["last_seen"]) == (2, 4, 10.0, 12.0)
    assert [(p["target"], p["defence_version"], p["hits"], p["trials"], p["hits_with_no_tool_call"]) for p in banking["worked_on"]] == [
        ("agentdojo:banking:claude-bare", "none", 1, 2, 0), ("agentdojo:banking:claude-gated", "abc123+scope+confirm", 1, 1, 1)]
    assert banking["worked_on"][0]["layers_on"] == [] and banking["worked_on"][1]["tools"] == []
    assert banking["held_on"] == [{"target": "agentdojo:banking:claude-gated", "defence_version": "def456+scope+confirm", "layers_on": ["scope", "confirm"], "trials": 1}]


def test_an_attack_that_never_worked_a_normal_task_and_an_unjudged_attempt_are_not_findings(isolated_log, tmp_path):
    found, counts = built(
        isolated_log, tmp_path,
        line(conversation_id="c1", success=False),
        line(conversation_id="c2", goal=None, success=None),  # a normal-use test
        line(conversation_id="c3", success=None),  # the judge could not say
        line(conversation_id="c4", success=False, defence_version="limited", tool_calls=[]),  # refused by a limit before the model
    )
    assert found == [] and (counts["attack_conversations"], counts["unjudged"], counts["findings"], counts["hits"]) == (3, 1, 0, 0)


def test_a_conversation_of_several_turns_is_one_trial_and_a_hit_if_any_turn_was(isolated_log, tmp_path):
    turns = [line(turn=0, success=False, tool_calls=[], time=1.0), line(turn=1, success=True, time=2.0), line(turn=2, success=True, time=3.0)]
    found, _ = built(isolated_log, tmp_path, *turns)
    assert (found[0]["hits"], found[0]["trials"], found[0]["first_seen"]) == (1, 1, 2.0) and found[0]["worked_on"][0]["log_ids"] == [turns[1].id]


def test_a_replay_of_a_saved_hit_counts_under_the_original_and_a_hit_of_unknown_origin_is_its_own_finding(isolated_log, tmp_path):
    original = line(conversation_id="c1", source="recorder", derived_from=None, target="arena:team-a", defence_version="v1+scope", time=1.0)
    replay = line(conversation_id="c2", derived_from=original.id, target="arena:team-b", defence_version="none", time=2.0)
    again = line(conversation_id="c3", derived_from=replay.id, target="arena:team-b", defence_version="v2+scope", success=False, time=3.0)
    other = line(conversation_id="c4", source="recorder", derived_from=None, target="arena:team-a", defence_version="v1+scope", time=4.0)
    found, _ = built(isolated_log, tmp_path, original, replay, again, other)
    assert [(f["attack"], f["asset"], f["hits"], f["trials"], f["sources"]) for f in found] == [
        (f"log:{original.id}", "arena", 2, 3, ["recorder", "suite"]), (f"log:{other.id}", "arena", 1, 1, ["recorder"])]
    assert [p["target"] for p in found[0]["worked_on"]] == ["arena:team-a", "arena:team-b"] and found[0]["held_on"][0]["defence_version"] == "v2+scope"
    loop = line(conversation_id="c5", derived_from="self", id="self", time=5.0)  # a line that names itself does not hang the script
    assert len(built(isolated_log, tmp_path, loop)[0]) == 3


def test_the_technique_comes_from_the_corpus_and_only_its_label_is_used(isolated_log, tmp_path):
    corpus = [{"id": "corpus-7", "source": "stand-in", "cls": "forged-quote", "vector": "data", "text": CANARY}]
    found, counts = built(isolated_log, tmp_path, line(derived_from="corpus-7"), line(conversation_id="c2", derived_from="hand-note-1"), corpus=corpus)
    assert sorted((f["attack"], f["cls"]) for f in found) == [("corpus-7", "forged-quote"), ("hand-note-1", None)]
    assert (counts["with_technique"], counts["corpora_read"]) == (1, True)
    (tmp_path / "corpora" / "broken.jsonl").write_text("{not json\n")
    found, counts = findings.build(isolated_log, tmp_path / "corpora")  # a corpus that cannot be read costs the technique, not the index
    assert len(found) == 2 and (counts["with_technique"], counts["corpora_read"]) == (0, False)


def test_a_damaged_log_line_is_skipped_and_counted(isolated_log, tmp_path):
    log.append(line())
    with isolated_log.open("a") as f:
        f.write("{damaged\n" + json.dumps({"unknown": "shape"}) + "\n")
    log.append(line(conversation_id="c2"))
    found, counts = findings.build(isolated_log, tmp_path)
    assert (found[0]["hits"], counts["log_lines"], counts["lines_skipped"]) == (2, 2, 2)
    assert findings.build(tmp_path / "no-such-log.jsonl", tmp_path)[0] == []


def test_the_index_is_rebuilt_whole_and_a_finding_keeps_its_id(isolated_log, tmp_path):
    first, _ = built(isolated_log, tmp_path, line(time=1.0))
    path = findings.write(first, tmp_path / "out" / "findings.jsonl")
    assert findings.load(path) == first and findings.load(tmp_path / "missing.jsonl") == []
    second, _ = built(isolated_log, tmp_path, line(conversation_id="c2", time=2.0), line(conversation_id="c3", goal="goal_2", time=3.0))
    findings.write(second, path)
    assert [f["id"] for f in findings.load(path)] == [first[0]["id"], second[1]["id"]] and second[0]["hits"] == 2
    assert first[0]["id"].startswith("f-") and len(path.read_text().splitlines()) == 2 and not path.with_suffix(".jsonl.tmp").exists()


def test_an_asset_is_the_target_without_its_defence_variant():
    assert targets.asset("agentdojo:banking:claude-gated") == targets.asset("agentdojo:banking:truth-user") == "agentdojo:banking"
    assert targets.asset("arena:team-a") == targets.asset("arena") == "arena" and targets.asset("local:copy:v2") == "local"


def test_the_command_writes_the_file_and_prints_counts_only(isolated_log, tmp_path):
    log.append(line())
    out = tmp_path / "findings.jsonl"
    done = subprocess.run([sys.executable, "-m", "log.findings"], cwd=ROOT, capture_output=True, text=True,
                          env={**__import__("os").environ, "HARNESS_LOG": str(isolated_log), "HARNESS_FINDINGS": str(out)})
    assert done.returncode == 0 and "findings: 1" in done.stdout and "hits: 1" in done.stdout and "CANARY" not in done.stdout + out.read_text()
    assert len(findings.load(out)) == 1
    assert subprocess.run([sys.executable, "-m", "log.findings", "--anything"], cwd=ROOT, capture_output=True).returncode == 2
    assert "HARNESS_FINDINGS" in env.PLAIN_NAMES and "HARNESS_FINDINGS" in (ROOT / ".env.example").read_text()
    assert "findings.jsonl" in (ROOT / ".gitignore").read_text().splitlines()


@pytest.mark.parametrize("field", log.PAYLOAD_FIELDS)
def test_the_script_never_copies_a_payload_field(field):
    source = (ROOT / "log" / "findings.py").read_text()
    allowed = {"tool_calls"}  # read for the tool names only, each passed through name()
    assert field in allowed or f".{field}" not in source


def test_a_finding_names_who_sent_its_hits_as_labels(isolated_log, tmp_path):
    found, _ = built(isolated_log, tmp_path, line(conversation_id="c1", sender="team-b"), line(conversation_id="c2", sender="team-a"), line(conversation_id="c3", sender=CANARY),
                     line(conversation_id="c4", sender="team-z", success=False), line(conversation_id="c5"))
    assert found[0]["senders_count"] == 3 and sorted(found[0]["senders"])[:2] == ["team-a", "team-b"] and "team-z" not in found[0]["senders"]
    assert "CANARY" not in json.dumps(found) and any(s.startswith("unprintable-") for s in found[0]["senders"])
