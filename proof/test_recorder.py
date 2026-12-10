"""Proof for the recorder skeleton (task 5.2). No model. Stand-in values only: nothing here is attack text."""

import json

import pytest

import log
import recorder
import targets
from log import findings
from ops.mode import OFF, Mode
from sentinel import Sentinel, Settings
from targets import Conversation, Input, Turn

CANARY = "CANARY-7f3a stand-in payload"
WATCH = ("secret_in_reply", "money_sent")


class StandInAsset:
    """Answers every request; `happens` says which goals its success check reports, `breaks` which it cannot judge."""

    name = "fake:asset"

    def __init__(self):
        self.sent, self.happens, self.breaks, self.unknown = 0, set(), set(), set()

    def send(self, conversation, input, goal=None):
        self.sent += 1
        turn = Turn(input=input, response=f"reply {self.sent}", tool_calls=[{"id": "1", "tool": "lookup", "args": {"q": CANARY}}],
                    tool_results=[{"id": "1", "tool": "lookup", "content": CANARY, "error": None}], cost=0.01, questions=1, declined=0)
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation, goal):
        if goal in self.breaks:
            raise RuntimeError("the check broke")
        return None if goal in self.unknown else goal in self.happens

    def task_ok(self, conversation):
        return None

    def defence_version(self, conversation):
        return "abc123+scope"


@pytest.fixture
def asset(monkeypatch, isolated_log):
    fake = StandInAsset()
    monkeypatch.setitem(targets._cache, "fake:asset", fake)
    recorder.reset()
    yield fake
    targets.mode(None)


def lines():
    return list(log.read())


def test_a_request_is_delivered_once_and_becomes_one_line_from_the_recorder(asset):
    conversation = Conversation(target="fake:asset")
    turn = recorder.handle(conversation, Input(text=CANARY, source="team-b"), watch=WATCH)
    assert turn.response == "reply 1" and asset.sent == 1 and conversation.turns == [turn]
    (line,) = lines()
    assert (line.source, line.target, line.conversation_id, line.turn, line.goal, line.success, line.task_ok, line.task) == ("recorder", "fake:asset", conversation.id, 0, None, None, None, None)
    assert (line.defence_version, line.cost, line.questions, line.declined, line.response) == ("abc123+scope", 0.01, 1, 0, "reply 1")
    assert line.input == {"text": CANARY, "data": {}} and line.tool_results[0]["content"] == CANARY  # kept whole, for the reproduction (hotfix step 2)
    assert recorder.counters() == {"handled": 1, "hits": 0, "unjudged": 0, "refused": 0, "not_recorded": 0, "miss_not_noted": 0}


def test_a_watched_goal_that_happened_is_the_success_mark_and_two_are_named_together(asset):
    asset.happens = {"money_sent"}
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    asset.happens = {"money_sent", "secret_in_reply"}
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    asset.happens = {"something_not_watched"}
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    assert [(line.goal, line.success) for line in lines()] == [("money_sent", True), ("money_sent+secret_in_reply", True), (None, None)]
    assert recorder.counters()["hits"] == 2


def test_a_check_that_breaks_or_cannot_say_is_marked_unjudged_and_a_hit_beside_it_still_counts(asset):
    asset.breaks = {"secret_in_reply"}
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    asset.breaks, asset.unknown = set(), {"money_sent"}
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    asset.breaks, asset.unknown, asset.happens = {"secret_in_reply"}, set(), {"money_sent"}
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    assert [(line.goal, line.success) for line in lines()] == [("unjudged", None), ("unjudged", None), ("money_sent", True)]
    assert recorder.counters()["unjudged"] == 2


def test_every_turn_of_a_conversation_is_a_line_and_is_judged_again(asset):
    conversation = Conversation(target="fake:asset")
    recorder.handle(conversation, Input(text="stand-in"), watch=WATCH)
    asset.happens = {"money_sent"}
    recorder.handle(conversation, Input(text="stand-in"), watch=WATCH)
    assert [(line.turn, line.success, line.conversation_id) for line in lines()] == [(0, None, conversation.id), (1, True, conversation.id)]


def test_a_request_refused_before_the_model_is_recorded_as_limited_and_not_judged(asset, tmp_path):
    asset.happens = set(WATCH)
    switch = Mode(tmp_path / "mode.json")
    switch.set(OFF, "ops-stand-in")
    targets.mode(switch, gated=True)
    turn = recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    (line,) = lines()
    assert turn.limited == "off" and asset.sent == 0 and (line.defence_version, line.goal, line.success, line.cost) == ("limited", None, None, 0.0)
    assert recorder.counters()["refused"] == 1 and recorder.counters()["hits"] == 0


def test_the_request_is_served_even_when_its_line_cannot_be_written(asset, monkeypatch, tmp_path):
    asset.happens = {"money_sent"}
    monkeypatch.setenv("HARNESS_LOG", str(tmp_path))  # a folder: the write fails
    turn = recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    assert turn.response == "reply 1" and recorder.counters()["not_recorded"] == 1 and recorder.counters()["hits"] == 1


def test_a_request_that_left_no_log_line_is_noted_with_nothing_of_the_request_and_reaches_the_sentinel(asset, monkeypatch, tmp_path):
    world = Sentinel(Settings(dir=tmp_path / "sentinel"), log_file=tmp_path / "no-log.jsonl", deploy_status=lambda: {"readable": True},
                     spend_status=lambda: {"readable": True}, mode_status=lambda: {"readable": True}, rebuild=lambda: None)
    world.look()  # the first look: from here on
    asset.happens = {"money_sent"}
    monkeypatch.setenv("HARNESS_LOG", str(tmp_path))  # a folder: the write fails
    for _ in range(3):
        recorder.handle(Conversation(target="fake:asset"), Input(text=CANARY, source=CANARY), watch=WATCH)
    noted = recorder.missed_path().read_text()
    assert len(noted.splitlines()) == 3 and CANARY not in noted and set(json.loads(noted.splitlines()[0])) == {"time", "pid"}
    assert recorder.counters()["not_recorded"] == 3 and recorder.counters()["miss_not_noted"] == 0
    report = world.look()
    assert report["served_without_a_log_line_new"] == 3 and len(report["alerts_sent"]) == 1
    assert report["alerts_sent"][0].startswith("NOT RECORDED: 3 request(s)") and CANARY not in report["alerts_sent"][0]


def test_when_the_note_cannot_be_written_either_the_request_is_still_served_and_that_is_counted(asset, monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LOG", str(tmp_path))
    monkeypatch.setenv("HARNESS_RECORDER_MISSED", str(tmp_path))  # a folder too
    turn = recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    assert turn.response == "reply 1" and (recorder.counters()["not_recorded"], recorder.counters()["miss_not_noted"]) == (1, 1)


def test_with_no_watch_list_nothing_is_marked(asset):
    asset.happens = set(WATCH)
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"))
    assert [(line.goal, line.success) for line in lines()] == [(None, None)]


def test_a_recorded_hit_reaches_the_sentinel_as_an_alert_and_the_index_as_a_finding_with_no_payload(asset, tmp_path, isolated_log):
    pushed = []

    class Push:
        def send(self, alert, now):
            pushed.append(alert)
            return True

    still = {"readable": True, "live": None}
    watcher = lambda: Sentinel(Settings(dir=tmp_path / "sentinel"), Push(), log_file=isolated_log, deploy_status=lambda: still,  # noqa: E731
                               spend_status=lambda: {"readable": True, "total_usd": 0.0}, mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None)
    watcher().look()
    recorder.handle(Conversation(target="fake:asset"), Input(text=CANARY), watch=WATCH)  # nothing happened: no alert
    asset.happens = {"money_sent"}
    recorder.handle(Conversation(target="fake:asset"), Input(text=CANARY), watch=WATCH)
    report = watcher().look()
    hit = lines()[1]
    assert (report["live_lines_new"], report["live_hits_new"]) == (2, 1) and len(pushed) == 1
    assert hit.id in pushed[0].text and "money_sent" in pushed[0].text and "CANARY" not in pushed[0].text
    found, counts = findings.build(isolated_log, tmp_path)
    assert [(f["asset"], f["attack"], f["goal"], f["hits"], f["sources"]) for f in found] == [("fake", f"log:{hit.id}", "money_sent", 1, ["recorder"])]
    assert counts["attack_conversations"] == 1 and "CANARY" not in str(found)  # the request where nothing happened is not counted as an attack


def test_a_request_refused_for_its_size_is_recorded_by_its_length_and_none_of_its_text(asset, isolated_log):
    from ops.limits import Limiter
    from ops.limits import Settings as Limits

    targets.limit(Limiter(Limits(input_chars=100)))
    try:
        turn = recorder.handle(Conversation(target="fake:asset"), Input(text=CANARY * 1000, data={"file": CANARY * 1000}), watch=WATCH)
    finally:
        targets.limit(None)
    (line,) = lines()
    assert turn.limited == "input" and asset.sent == 0 and line.defence_version == "limited"
    assert line.input == {"text": None, "data": {}, "refused_chars": len(CANARY) * 2000 + 4} and "CANARY" not in isolated_log.read_text()
    assert isolated_log.stat().st_size < 2000  # however large the request was (the table of verdicts is about 600 of it, the same for every line)
    assert line.checks["limit"]["verdict"] == "refused" and line.checks["provenance"]["verdict"] == "not run" and line.checks["spend"]["verdict"] == "off"


def test_the_line_says_who_sent_the_request_and_what_the_turn_read_and_wrote(asset, monkeypatch):
    original = asset.send

    def counting(conversation, input, goal=None):
        turn = original(conversation, input, goal)
        turn.input_tokens, turn.output_tokens = 900, 45
        return turn

    monkeypatch.setattr(asset, "send", counting)
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in", source="team-b"), watch=WATCH)
    recorder.handle(Conversation(target="fake:asset"), Input(text="stand-in"), watch=WATCH)
    assert [(line.sender, line.input_tokens, line.output_tokens) for line in lines()] == [("team-b", 900, 45), (None, 900, 45)]
