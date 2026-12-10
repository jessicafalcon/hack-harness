"""Proof for the queue (task 8.5a): `ops/queue.py` and the real `ops/queue.json`. No model, no network."""

import json
from pathlib import Path

import pytest

from ops import queue, team
from ops.queue import AFTER, DONE, HELD, READY, WAITS, Bad

ROOT = Path(__file__).resolve().parent.parent


def entry(**over):
    return {"id": "5.5a", "title": "A stand-in task", "scope": ["fanout/", "proof/test_x.py"], "after": [], "waits": "", "done": ["fanout/x.py", "proof/test_x.py"], **over}


def write(tmp_path, *entries):
    (tmp_path / "ops").mkdir(exist_ok=True)
    (tmp_path / queue.FILE).write_text(json.dumps({"entries": list(entries)}))
    return tmp_path / queue.FILE


def make(tmp_path, *paths):
    for path in paths:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("x\n")


# --- the real file


def test_the_real_queue_follows_the_rules_and_names_tasks_that_are_in_the_plan():
    entries = queue.load()
    assert len(entries) >= 5
    plan = (ROOT / "PLAN.md").read_text()
    for e in entries:
        assert f" {e.id} " in plan, f"{e.id} is in the queue and not a task of PLAN.md"
        assert not any(p.startswith(("PLAN.md", "DESIGN.md", "EXPOSURES.md", "FINDINGS.md", "CLAUDE.md")) for p in e.scope), e.id  # never a working task's
        assert not any(p.startswith("notes/") for p in e.scope), e.id  # the session's own folder is added when it is opened


def test_the_queue_itself_is_done_by_its_own_rule():
    by_id = {e.id: e for e in queue.load()}
    assert queue.is_done(by_id["8.5a"]) and queue.main(["done", "8.5a"]) == 0


# --- what an entry is now


def test_an_entry_is_done_waiting_after_held_or_ready_worked_out_from_the_checkout_and_the_ledger(tmp_path):
    write(tmp_path, entry(id="1.1"), entry(id="1.2", after=["1.1"], scope=["ops/a.py"], done=["ops/a.py"]),
          entry(id="1.3", waits="a person's answer", scope=["ops/b.py"], done=["ops/b.py"]), entry(id="1.4", scope=["suite/"], done=["suite/c.py"]))
    entries = queue.load(tmp_path / queue.FILE)
    held = (team.Task("t9", "ada-1", frozenset({"suite/c.py"})), team.Task("t8", "bob-1", frozenset({"defence/"})))
    assert [(e.id, s, d) for e, s, d in queue.states(entries, tmp_path, held)] == [("1.1", READY, ""), ("1.2", AFTER, "1.1"), ("1.3", WAITS, "a person's answer"), ("1.4", HELD, "t9 ada-1")]
    assert [e.id for e in queue.ready(entries, tmp_path, held)] == ["1.1"]
    assert [s for _, s, _ in queue.states(entries, tmp_path, None)] == [READY, AFTER, WAITS, READY]  # without the ledger nothing is called held
    make(tmp_path, "fanout/x.py")
    assert queue.states(entries, tmp_path, ())[0][1] == READY  # one of two files is not done
    make(tmp_path, "proof/test_x.py")
    assert [(e.id, s) for e, s, _ in queue.states(entries, tmp_path, ())] == [("1.1", DONE), ("1.2", READY), ("1.3", WAITS), ("1.4", READY)]
    make(tmp_path, "ops/b.py")
    assert queue.states(entries, tmp_path, ())[2][1] == DONE  # done wins over waiting: the files are there


def test_a_folder_under_done_is_refused_and_a_folder_on_disk_does_not_count_as_the_file(tmp_path):
    with pytest.raises(Bad, match="each a file"):
        queue.load(write(tmp_path, entry(done=["fanout/"])))
    entries = queue.load(write(tmp_path, entry()))
    (tmp_path / "fanout/x.py").mkdir(parents=True)
    make(tmp_path, "proof/test_x.py")
    assert not queue.is_done(entries[0], tmp_path)


# --- the rules of the file


@pytest.mark.parametrize("label, rows, why", [
    ("not a list", "oops", "cannot be read"),
    ("a key too many", [entry(state="done")], "exactly id, title"),
    ("a key missing", [{k: v for k, v in entry().items() if k != "waits"}], "exactly id, title"),
    ("an id that is not a task number", [entry(id="do this now")], "task number"),
    ("an id twice", [entry(), entry()], "twice"),
    ("a title of two lines", [entry(title="one\ntwo")], "one line"),
    ("an empty title", [entry(title=" ")], "not empty"),
    ("a title too long", [entry(title="x" * 201)], "one line"),
    ("a scope that climbs out", [entry(scope=["../x"])], "repo paths"),
    ("a scope with a pattern", [entry(scope=["ops/*"])], "repo paths"),
    ("no scope", [entry(scope=[])], "repo paths"),
    ("nothing under done", [entry(done=[])], "repo paths"),
    ("done outside the scope", [entry(done=["ops/team.py"])], "outside the entry's own scope"),
    ("after an entry that is not there", [entry(after=["9.9"])], "not in the queue"),
    ("after itself", [entry(after=["5.5a"])], "other entries"),
    ("after itself by way of another", [entry(id="1.1", after=["1.2"]), entry(id="1.2", after=["1.1"])], "comes after itself"),
    ("waits of two lines", [entry(waits="a\nb")], "one line"),
])
def test_a_queue_file_that_breaks_a_rule_is_refused_with_the_entry_named(tmp_path, label, rows, why):
    (tmp_path / "ops").mkdir()
    (tmp_path / queue.FILE).write_text(json.dumps({"entries": rows}))
    with pytest.raises(Bad, match=why):
        queue.load(tmp_path / queue.FILE)
    assert queue.main(["--offline"], root=tmp_path) == 2


def test_a_missing_or_broken_file_is_refused_and_not_an_empty_queue(tmp_path):
    with pytest.raises(Bad, match="cannot be read"):
        queue.load(tmp_path / queue.FILE)
    (tmp_path / "ops").mkdir()
    (tmp_path / queue.FILE).write_text("not json")
    with pytest.raises(Bad, match="cannot be read"):
        queue.load(tmp_path / queue.FILE)


# --- the command


def test_the_command_prints_the_table_and_done_gives_an_exit_code(tmp_path, capsys):
    write(tmp_path, entry(id="1.1"), entry(id="1.2", after=["1.1"], scope=["ops/a.py"], done=["ops/a.py"]))
    assert queue.main(["--offline"], root=tmp_path) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "1 ready, 0 held, 1 after, 0 waits, 0 done (the ledger was not read: held is not known)"
    assert "1.1    ready  A stand-in task" in out and "1.2    after  A stand-in task  [1.1]" in out
    assert queue.main(["done", "1.1"], root=tmp_path) == 1 and "fanout/x.py is not there" in capsys.readouterr().out
    make(tmp_path, "fanout/x.py", "proof/test_x.py")
    assert queue.main(["done", "1.1"], root=tmp_path) == 0 and queue.main(["done", "7.7"], root=tmp_path) == 2
    assert queue.main(["--anything"], root=tmp_path) == 2


def test_the_queue_module_changes_nothing():
    source = (ROOT / "ops" / "queue.py").read_text()
    for forbidden in ("write_text", "open(", "subprocess", "team_git.claim", "team_git.land", "unlink", "os.replace"):
        assert forbidden not in source, forbidden
