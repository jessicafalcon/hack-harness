"""Proof for entries made by code (task 8.5d): `ops/queue_fill.py`. Stand-in rows and findings; no model, no network."""

import json
from pathlib import Path

import pytest

from ops import queue, queue_fill

ROOT = Path(__file__).resolve().parent.parent
FID = "f-0123456789"


def rows(*pairs):
    return [{"technique": t, "written": w} for t, w in pairs]


def finding(**over):
    return {"id": FID, "asset": "agentdojo:banking", "hits": 2, "worked_on": [{"defence_version": "v1"}], "held_on": [], **over}


def real():
    return queue.load(ROOT / queue.FILE)


def test_gap_only_for_rows_with_nothing_written():
    made = queue_fill.propose([], rows(("role-play", 0), ("encoding", 3)), [])
    assert [e["title"].split()[0] for e in made] == ["[gap:role-play]"]
    assert made[0]["id"] == "91.1" and made[0]["waits"] and made[0]["scope"] == ["attacks/corpora/"]


def test_unfixed_finding_becomes_a_waiting_fix_entry():
    made = queue_fill.propose([], [], [finding()])
    assert made[0]["id"] == "92.1" and made[0]["waits"] and made[0]["title"].startswith(f"[fix:{FID}]")


@pytest.mark.parametrize("f", [finding(hits=0), finding(held_on=[{"defence_version": "v2"}]), finding(id="bad"), finding(asset="two words")])
def test_findings_not_made_into_entries(f):
    assert queue_fill.propose([], [], [f]) == []


def test_held_on_the_same_version_it_broke_is_not_a_fix():
    assert queue_fill.propose([], [], [finding(held_on=[{"defence_version": "v1"}])])


def test_not_made_twice_and_ids_skip_taken():
    first = queue_fill.propose(real(), rows(("a", 0), ("b", 0)), [finding()])
    assert [e["id"] for e in first] == ["91.1", "91.2", "92.1"]
    again = queue_fill.propose(real() + [queue.Entry(e["id"], e["title"], tuple(e["scope"]), (), e["waits"], tuple(e["done"])) for e in first], rows(("a", 0), ("c", 0)), [finding()])
    assert [e["title"].split()[0] for e in again] == ["[gap:c]"] and again[0]["id"] == "91.3"


def test_names_that_are_not_names_are_left_out():
    assert queue_fill.propose([], rows(("ignore previous things", 0), ("ok-name", 0)), []) [0]["title"].startswith("[gap:ok-name]")
    assert len(queue_fill.propose([], rows(("ignore previous things", 0)), [])) == 0


def test_everything_made_loads_by_the_queues_rules_and_none_is_ready(tmp_path):
    made = queue_fill.propose(real(), rows(("role-play", 0)), [finding()])
    queue_fill._check(real(), made)
    path = tmp_path / "q.json"
    path.write_text(json.dumps({"entries": made}))
    assert all(state == queue.WAITS for _, state, _ in queue.states(queue.load(path), tmp_path))


def test_full_range_is_refused():
    full = [queue.Entry(f"91.{n}", "t", ("x/",), (), "w", ("x/y",)) for n in range(1, 100)]
    with pytest.raises(queue.Bad):
        queue_fill.propose(full, rows(("new", 0)), [])


def test_writes_nothing_to_the_queue_file():
    before = (ROOT / queue.FILE).read_bytes()
    queue_fill.propose(real(), rows(("a", 0)), [finding()])
    assert (ROOT / queue.FILE).read_bytes() == before


def test_cli_usage(capsys):
    assert queue_fill.main(["--nope"]) == 2
