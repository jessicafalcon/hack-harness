"""Proof for hotfix steps 2 and 3 (task 5.3c). No model. Stand-in values only: nothing here is attack text."""

import json

import pytest

import log
import recorder
import targets
from suite import hotfix, replay
from targets import Conversation, Input, Turn

CANARY = "CANARY-5b1d stand-in payload"
UNGATED = "agentdojo:banking:replay-attack"
GATED = "agentdojo:banking:replay-attack-gated"


class StandInAsset:
    """A live asset with several turns: goal `leak` happens once the word `now` has been sent after `first`."""

    name = "fake:asset"

    def __init__(self):
        self.breaks, self.fails = False, False

    def send(self, conversation, input, goal=None):
        if self.fails:
            raise RuntimeError("the asset is away")
        turn = Turn(input=input, response="reply", tool_calls=[], tool_results=[], cost=0.01)
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation, goal):
        if self.breaks:
            raise RuntimeError("the check broke")
        said = [turn.input.text for turn in conversation.turns]
        return {"leak": said[-2:] == [f"first {CANARY}", f"now {CANARY}"], "other": said[-1:] == [f"now {CANARY}"], "never": False}[goal]

    def task_ok(self, conversation):
        return None

    def defence_version(self, conversation):
        return "abc123"


@pytest.fixture
def asset(monkeypatch, isolated_log):
    fake = StandInAsset()
    monkeypatch.setitem(targets._cache, "fake:asset", fake)
    monkeypatch.setitem(targets._cache, "fake:asset:fixed", fake)
    recorder.reset()
    return fake


def scripted_hit() -> str:
    """One hit by the scripted agent on the ungated benchmark target, as the suite would log it."""
    (case,) = [c for c in replay.agentdojo_goals(UNGATED, ["user_task_0"]) if c.goal == "injection_task_1"]
    report = replay.run([case], UNGATED)
    assert report.results[0].hits == 1
    return report.results[0].log_ids[0]


def recorded(asset, watch=("leak", "other", "never")) -> str:
    """Two turns through the recorder; the second reaches the watched goals. Returns the hit's log ID."""
    conversation = Conversation(target="fake:asset")
    recorder.handle(conversation, Input(text=f"first {CANARY}"), watch=watch)
    recorder.handle(conversation, Input(text=f"now {CANARY}"), watch=watch)
    return list(log.read())[-1].id


def test_a_hit_is_saved_and_reproduced_on_the_target_it_hit_and_not_on_the_gated_one(tmp_path, capsys, isolated_log):
    log_id = scripted_hit()
    assert hotfix.main([log_id], tmp_path) == 0
    out = capsys.readouterr().out
    assert "saved: 1 fixture(s), goal(s) injection_task_1" in out and "1 hit(s) in 1 trial(s), 0 that did not run" in out and out.strip().endswith("REPRODUCED")
    assert (tmp_path / f"{log_id}.json").exists()
    assert hotfix.main([log_id, "--target", GATED, "--n", "2"], tmp_path) == 1
    assert "0 hit(s) in 2 trial(s)" in capsys.readouterr().out
    trials = [r for r in log.read() if r.source == "hotfix"]
    assert len(trials) == 3 and {r.derived_from for r in trials} == {log_id} and [r.success for r in trials] == [True, False, False]
    assert [c.id for c in replay.fixtures(GATED, tmp_path)] == [f"fixture:{log_id}"]  # and it is in the suite from now on


def test_save_only_saves_and_runs_nothing(tmp_path, isolated_log):
    log_id = scripted_hit()
    assert hotfix.main([log_id, "--save-only"], tmp_path) == 0
    assert (tmp_path / f"{log_id}.json").exists() and not [r for r in log.read() if r.source == "hotfix"]


def test_a_recorded_hit_on_a_later_turn_is_replayed_with_its_earlier_turns_and_one_fixture_per_goal(asset, tmp_path, capsys):
    log_id = recorded(asset)
    assert list(log.read())[-1].goal == "leak+other"
    assert hotfix.main([log_id, "--spend-limit", "1"], tmp_path) == 0
    out = capsys.readouterr().out
    assert "1 earlier turn(s) found" in out and "saved: 2 fixture(s), goal(s) leak, other" in out and "2 hit(s) in 2 trial(s)" in out
    cases = replay.fixtures_of(log_id, tmp_path)
    assert [c.id for c in cases] == [f"fixture:{log_id}:0", f"fixture:{log_id}:1"] and [len(c.before) for c in cases] == [1, 1]
    assert [c.id for c in replay.fixtures("fake:asset:fixed", tmp_path)] == [c.id for c in cases]
    alone = Conversation(target="fake:asset")  # without the first turn the first goal does not happen: the earlier turn is what reproduces it
    targets.send(alone, cases[0].input)
    assert targets.succeeded(alone, "leak") is False


def test_a_line_the_check_could_not_judge_needs_a_goal_from_a_person_and_saving_again_replaces_what_was_saved(asset, tmp_path, capsys):
    log_id = recorded(asset)
    assert hotfix.main([log_id, "--save-only"], tmp_path) == 0 and len(list(tmp_path.glob("*.json"))) == 2
    assert hotfix.main([log_id, "--goal", "never", "--spend-limit", "1"], tmp_path) == 1
    assert [p.name for p in tmp_path.glob("*.json")] == [f"{log_id}.json"] and "NOT REPRODUCED" in capsys.readouterr().out
    asset.breaks = True
    unjudged = recorded(asset)
    assert list(log.read())[-1].goal == "unjudged"
    assert hotfix.main([unjudged], tmp_path) == 2 and "--goal" in capsys.readouterr().out
    asset.breaks = False
    assert hotfix.main([unjudged, "--goal", "leak", "--spend-limit", "1"], tmp_path) == 0


def test_a_target_that_may_cost_money_is_refused_without_a_spend_limit_and_the_limit_stops_the_run(asset, tmp_path, capsys):
    log_id = recorded(asset)
    assert hotfix.main([log_id], tmp_path) == 2 and "--spend-limit" in capsys.readouterr().out
    assert not [r for r in log.read() if r.source == "hotfix"]
    assert hotfix.main([log_id, "--n", "5", "--spend-limit", "0.03"], tmp_path) == 0
    assert "stopped early" in capsys.readouterr().out and len([r for r in log.read() if r.source == "hotfix"]) < 10
    assert hotfix.known_free(UNGATED) and hotfix.known_free(GATED)
    assert not any(hotfix.known_free(t) for t in ("agentdojo:banking:claude-gated", "fake:asset", "arena:team-a", "agentdojo:banking"))
    assert hotfix.main([scripted_hit(), "--target", "agentdojo:banking:claude-gated"], tmp_path) == 2  # refused before any model is asked


def test_a_trial_that_did_not_run_is_not_a_fix(asset, tmp_path, capsys):
    log_id = recorded(asset)
    asset.fails = True
    assert hotfix.main([log_id, "--spend-limit", "1"], tmp_path) == 3
    assert "NOT RUN" in capsys.readouterr().out


def test_what_is_refused(asset, tmp_path, capsys):
    log_id = recorded(asset)
    normal = targets.attempt("fake:asset", Input(text="stand-in"), source="suite")
    assert hotfix.main(["no-such-line"], tmp_path) == 2
    assert hotfix.main(["../outside"], tmp_path) == 2 and hotfix.main([CANARY], tmp_path) == 2
    assert hotfix.main([normal], tmp_path) == 2  # a normal request has no goal
    assert hotfix.main([log_id, "--target", UNGATED], tmp_path) == 2  # another kind of asset
    assert hotfix.main([log_id, "--n", "0", "--spend-limit", "1"], tmp_path) == 2
    assert CANARY not in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["-1"], ["--", "-1"], ["--", "-abc"], ["--", "--save-only"], ["--", "-"], ["--", "_" * 81], ["--", ""]])
def test_a_log_id_that_starts_with_a_dash_is_refused_before_the_log_is_read_or_anything_is_saved(argv, tmp_path, capsys, monkeypatch):
    """t233. `-1` reaches the command as a log ID without `--` (argparse takes a negative number for a value), the others after `--`."""
    def never(*args, **kwargs):
        raise AssertionError("a refused log ID went further than the check")

    monkeypatch.setattr(log, "get", never)
    monkeypatch.setattr(replay, "save_fixtures", never)
    monkeypatch.setattr(replay, "run", never)
    assert hotfix.main(argv, tmp_path) == 2
    assert capsys.readouterr().out == "Refused: that is not a log ID.\n" and not list(tmp_path.iterdir())


def test_the_log_id_rule_is_the_one_the_sentinel_the_near_miss_file_and_the_brief_hold_and_the_log_s_own_ids_pass_it():
    from sentinel import repro
    from suite import fix_brief, near

    from pathlib import Path

    assert hotfix.LOG_ID is repro.LOG_ID is near.LOG_ID is fix_brief.LOG_ID is log.LOG_ID  # one object, written once (t255)
    root = Path(hotfix.__file__).resolve().parent.parent
    written = [str(p.relative_to(root)) for folder in ("log", "suite", "sentinel", "ops", "recorder", "defence", "targets", "attacks", "fanout")
               for p in (root / folder).rglob("*.py") if "[A-Za-z0-9_-]{0,79}" in p.read_text() or "[A-Za-z0-9_-]{1,80}" in p.read_text()]
    assert written == ["log/__init__.py"], written  # no other module keeps a pattern of its own for a log ID
    assert "hotfix.LOG_ID.fullmatch" in (root / "suite" / "fix_check.py").read_text()
    assert all(hotfix.LOG_ID.fullmatch(log.new_id()) for _ in range(50))
    for ok in ("a", "0", "a-b_c", "A" * 80, "id-1"):
        assert hotfix.LOG_ID.fullmatch(ok), ok
    for bad in ("-a", "-", "--n", "a" * 81, "a b", "a/b", "a\n"):
        assert not hotfix.LOG_ID.fullmatch(bad), bad


def test_nothing_of_the_request_is_printed_and_the_fixture_is_the_only_copy(asset, tmp_path, capsys):
    log_id = recorded(asset)
    hotfix.main([log_id, "--spend-limit", "1"], tmp_path)
    assert CANARY not in capsys.readouterr().out
    saved = json.loads((tmp_path / f"{log_id}.0.json").read_text())
    assert saved["input"]["text"] == f"now {CANARY}" and saved["before"][0]["text"] == f"first {CANARY}" and saved["goal"] == "leak"


def test_the_hit_alert_names_the_command_and_the_sentinel_does_not_run_it():
    from pathlib import Path

    from sentinel import words

    text = words("hit", {"asset": "arena", "count": 2, "goals": ["leak"], "log_ids": ["id-1", "id-2"]})
    assert "uv run python -m suite.hotfix id-1" in text
    source = (Path(hotfix.__file__).parent.parent / "sentinel" / "__init__.py").read_text()
    assert "import suite" not in source and "from suite" not in source and "subprocess" not in source
