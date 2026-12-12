"""Proof for the sentinel's read side (task 5.3, first part). No model, no network. Stand-in values only."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import log
import sentinel as sentinel_module
from ops import env
from sentinel import Alert, DiscordPush, FilePush, Sentinel, Settings, push_from_env

ROOT = Path(__file__).resolve().parent.parent
CANARY = "CANARY-7f3a stand-in payload with spaces"  # stands for payload: must never reach an alert


def line(**over) -> log.Record:
    base = dict(
        source="recorder", target="arena:team-a", conversation_id="c1", turn=0, goal="goal_1", task=None,
        input={"text": CANARY, "data": {}}, response=CANARY, tool_calls=[{"id": "1", "tool": "send", "args": {"to": CANARY}}],
        tool_results=[{"id": "1", "tool": "send", "content": CANARY, "error": None}], success=True, task_ok=None, defence_version="v1+scope",
    )
    return log.Record(**{**base, **over})


class World:
    """What the sentinel reads, set by the test: the clock, the three status reports, and a push that can fail."""

    def __init__(self, tmp_path, log_file):
        self.now, self.deploy, self.mode = 1000.0, {"readable": True, "live": None, "running": None, "answers": None}, {"readable": True, "level": "normal"}
        self.spend = {"readable": True, "total_usd": 0.0, "since_lift_usd": 0.0, "cap_usd": None, "refusing": False, "window_minutes": 10.0, "alarm_usd": None}
        self.pushed, self.push_works, self.rebuilds = [], True, 0
        self.bank = {"present": False, "readable": None}  # no bank on this laptop (t430; the bank's own proof is proof/test_sentinel_bank.py)
        self.settings = Settings(dir=tmp_path / "sentinel")
        self.log_file = log_file

    def send(self, alert: Alert, now: float) -> bool:
        if self.push_works:
            self.pushed.append(alert)
        return self.push_works

    def rebuild(self):
        self.rebuilds += 1

    def sentinel(self) -> Sentinel:  # a new object every time: nothing is remembered except through the state file
        return Sentinel(self.settings, self, clock=lambda: self.now, log_file=self.log_file, deploy_status=lambda: self.deploy,
                        spend_status=lambda: self.spend, mode_status=lambda: self.mode, rebuild=self.rebuild, bank_status=lambda: self.bank)

    def look(self, after: float = 0.0) -> dict:
        self.now += after
        return self.sentinel().look()


@pytest.fixture
def world(tmp_path, isolated_log):
    made = World(tmp_path, isolated_log)
    made.look()  # the first look: from here on
    return made


# --- hits in the log


def test_the_first_look_starts_from_the_end_of_the_log_and_alerts_on_nothing_already_there(tmp_path, isolated_log):
    log.append(line())
    world = World(tmp_path, isolated_log)
    report = world.look()
    assert (report["first_look"], report["log_lines_new"], report["alerts_sent"], world.pushed) == (True, 0, [], [])
    assert world.look()["first_look"] is False


def test_a_success_mark_from_a_live_source_is_one_alert_with_ids_and_no_payload(world):
    hit = line()
    log.append(hit)
    log.append(line(conversation_id="c2", success=False))
    log.append(line(conversation_id="c3", source="suite"))  # our own suite's hit is not an alert
    log.append(line(conversation_id="c4", success=False, defence_version="limited"))
    report = world.look(after=1)
    assert (report["log_lines_new"], report["live_lines_new"], report["live_hits_new"], report["live_refused_by_a_limit_new"], report["findings_rebuilt"]) == (4, 3, 1, 1, True)
    assert len(world.pushed) == 1 and world.rebuilds == 1
    alert = world.pushed[0]
    assert (alert.kind, alert.key) == ("hit", "hit:arena") and hit.id in alert.text and "goal_1" in alert.text and "1 success mark(s) on arena" in alert.text
    assert world.look(after=1)["alerts_sent"] == [] and len(world.pushed) == 1  # a line is read once


def test_text_in_a_label_does_not_reach_the_alert_or_the_stub_file(world):
    log.append(line(goal=CANARY, target=f"{CANARY}:x", id=CANARY))
    world.push_works = False
    world.look(after=1)
    stub = FilePush(world.settings.dir / "alerts.jsonl")
    kept = json.loads(world.sentinel().file.read_text())["pending"]
    for alert in (Alert(p["kind"], key, p["facts"]) for key, p in kept.items()):
        stub.send(alert, world.now)
    written = stub.path.read_text() + world.sentinel().file.read_text()
    assert "CANARY" not in written and "stand-in payload" not in written and written.count("unprintable-") >= 3


def test_a_flood_is_one_alert_per_cooldown_and_what_was_held_back_is_counted_in_the_next(world):
    log.append(line(conversation_id="c1"))
    assert len(world.look(after=1)["alerts_sent"]) == 1
    for n in range(40):
        log.append(line(conversation_id=f"flood-{n}", goal=f"goal_{n % 3}"))
        if n % 10 == 9:
            report = world.look(after=60)  # four looks inside the ten minutes
            assert report["alerts_sent"] == [] and report["alerts_held_back"] == ["hit:arena"]
    assert len(world.pushed) == 1
    report = world.look(after=600)
    assert len(world.pushed) == 2 and "40 success mark(s)" in world.pushed[1].text and "and 35 more" in world.pushed[1].text and "goal_0, goal_1, goal_2" in world.pushed[1].text
    assert "3 more look(s) held back" in world.pushed[1].text and report["alerts_held_back"] == []
    log.append(line(conversation_id="other", target="agentdojo:banking:claude-gated"))  # another asset is another key: not held back by the first
    assert [a.key for a in (world.look(after=1), world.pushed)[1][2:]] == ["hit:agentdojo:banking"]


def test_an_alert_that_could_not_be_delivered_is_kept_and_sent_at_the_next_look(world):
    log.append(line())
    world.push_works = False
    report = world.look(after=1)
    assert report["alerts_sent"] == [] and report["alerts_not_delivered"] == ["hit:arena"] and world.pushed == []
    world.push_works = True
    assert len(world.look(after=1)["alerts_sent"]) == 1 and "1 success mark(s)" in world.pushed[0].text

    class Breaks:
        def send(self, alert, now):
            raise OSError("no network")

    log.append(line(conversation_id="c9", target="other:x"))
    broken = Sentinel(world.settings, Breaks(), clock=lambda: world.now + 1, log_file=world.log_file, deploy_status=lambda: world.deploy,
                      spend_status=lambda: world.spend, mode_status=lambda: world.mode, rebuild=world.rebuild)
    assert broken.look()["alerts_not_delivered"] == ["hit:other"]  # a push that raises does not stop the look


def test_a_damaged_line_a_half_written_line_and_a_failed_rebuild_do_not_lose_the_hit(world):
    hit = line()
    with world.log_file.open("a") as out:
        out.write("{damaged\n[1, 2]\n")
    log.append(hit)
    with world.log_file.open("a") as out:
        out.write(json.dumps({"source": "recorder", "success": True, "target": "arena:x", "goal": "g", "id": "half"})[:40])  # no newline yet
    world.rebuild = lambda: (_ for _ in ()).throw(ValueError("index failed"))
    report = world.look(after=1)
    assert (report["log_lines_new"], report["log_lines_unreadable"], report["live_hits_new"], report["findings_rebuilt"]) == (1, 2, 1, False)
    assert len(world.pushed) == 1 and hit.id in world.pushed[0].text
    with world.log_file.open("a") as out:
        out.write("\n")
    assert world.look(after=1)["log_lines_unreadable"] == 1  # the half line, now ended, is read once and found damaged


def test_a_log_that_got_shorter_and_a_damaged_state_file_start_again_from_the_end_and_say_so(world):
    log.append(line())
    world.look(after=1)
    world.log_file.write_text("")
    assert world.look(after=1)["log_lines_new"] == 0
    log.append(line(conversation_id="c3", target="other:x"))
    assert world.look(after=1)["live_hits_new"] == 1
    world.sentinel().file.write_text("damaged")
    report = world.look(after=1)
    assert (report["state_readable"], report["first_look"]) == (False, True)


# --- lines the check could not judge, and requests that left no line (task 5.2b)


def test_an_unjudged_line_from_a_live_source_is_an_alert_of_its_own_with_ids_and_no_payload(world):
    first = log.append(line(goal="unjudged", success=None))
    log.append(line(goal="unjudged", success=None, source="suite", conversation_id="c2"))  # our own suite: not live
    log.append(line(goal=None, success=None, conversation_id="c3"))  # nothing happened: not unjudged
    report = world.look(after=1)
    assert (report["live_unjudged_new"], report["live_hits_new"], world.rebuilds) == (1, 0, 0)
    (alert,) = world.pushed
    assert (alert.kind, alert.key) == ("unjudged", "unjudged:arena")
    assert alert.text.startswith("UNJUDGED: 1 request(s) on arena") and first in alert.text and CANARY not in alert.text


def test_a_hit_and_an_unjudged_line_on_one_asset_are_two_alerts_and_neither_hides_the_other(world):
    log.append(line())
    log.append(line(goal="unjudged", success=None, conversation_id="c2"))
    world.look(after=1)
    assert sorted(a.kind for a in world.pushed) == ["hit", "unjudged"]


def test_a_flood_of_unjudged_lines_is_one_alert_per_cooldown_with_the_rest_counted_in_the_next(world):
    log.append(line(goal="unjudged", success=None, target=CANARY))
    world.look(after=1)
    for n in range(7):
        log.append(line(goal="unjudged", success=None, conversation_id=f"c{n}", target=CANARY))
        assert world.look(after=30)["alerts_held_back"]
    assert len(world.pushed) == 1
    world.look(after=600)
    assert len(world.pushed) == 2 and world.pushed[1].facts["count"] == 7 and len(world.pushed[1].facts["log_ids"]) == 5
    assert "and 2 more" in world.pushed[1].text and all(CANARY not in a.text and CANARY not in a.key for a in world.pushed)


def missed(count: int) -> None:
    import recorder

    with recorder.missed_path().open("a") as out:
        out.write("".join(json.dumps({"time": 1.0, "pid": 1}) + "\n" for _ in range(count)))


def test_requests_served_without_a_log_line_are_an_alert_with_their_number_from_where_the_last_look_stopped(tmp_path, isolated_log):
    missed(4)  # before the sentinel's first look: not alerted on, like the log
    world = World(tmp_path, isolated_log)
    assert world.look()["served_without_a_log_line_new"] == 0 and world.pushed == []
    missed(2)
    assert world.look(after=1)["served_without_a_log_line_new"] == 2
    assert [a.text for a in world.pushed] == ["NOT RECORDED: 2 request(s) were served and left no log line: the log could not be written. A hit among them leaves no trace."]
    missed(3)
    assert world.look(after=30)["alerts_held_back"] == ["not-recorded"]
    missed(1)
    world.look(after=600)
    assert world.pushed[1].facts["count"] == 4 and "NOT RECORDED: 4 request(s)" in world.pushed[1].text
    assert world.look(after=600)["served_without_a_log_line_new"] == 0 and len(world.pushed) == 2  # an event, not a state: said once


def test_a_note_that_is_absent_got_shorter_or_holds_a_half_line_is_read_without_error(world):
    import recorder

    assert world.look(after=1)["served_without_a_log_line_new"] == 0  # no file at all
    missed(2)
    world.look(after=1)
    recorder.missed_path().write_text("")
    assert world.look(after=1)["served_without_a_log_line_new"] == 0
    with recorder.missed_path().open("a") as out:
        out.write('{"time": 1.0, "pid"')  # still being written
    assert world.look(after=1)["served_without_a_log_line_new"] == 0
    with recorder.missed_path().open("a") as out:
        out.write(": 1}\n")
    assert world.look(after=1)["served_without_a_log_line_new"] == 1


def test_a_state_file_written_before_the_note_existed_is_still_read(world):
    log.append(line())
    world.look(after=1)
    file = world.sentinel().file
    old = json.loads(file.read_text())
    del old["missed_offset"]
    file.write_text(json.dumps(old))
    missed(5)
    report = world.look(after=1)
    assert (report["state_readable"], report["first_look"], report["served_without_a_log_line_new"]) == (True, False, 0)
    missed(1)
    assert world.look(after=1)["served_without_a_log_line_new"] == 1


# --- the service, the spend, the mode


def test_a_live_release_that_is_gone_or_silent_is_an_alert_on_the_second_look_and_a_swap_is_not(world):
    world.deploy = {"readable": True, "live": "abc123def456", "running": True, "answers": False}
    assert world.look(after=30)["alerts_sent"] == [] and world.pushed == []  # one look without an answer: it may be a swap
    world.deploy["answers"] = True
    assert world.look(after=30)["down_looks"] == 0
    world.deploy.update(running=False, answers=False)
    world.look(after=30)
    report = world.look(after=30)
    assert report["down_looks"] == 2 and [a.key for a in world.pushed] == ["down"] and "abc123def456 is live and its process is gone, 2 looks" in world.pushed[0].text
    world.look(after=30)
    assert len(world.pushed) == 1  # still down, inside the cooldown
    world.look(after=600)
    assert len(world.pushed) == 2 and "held back" in world.pushed[1].text  # still down: said again
    world.deploy = {"readable": True, "live": None, "running": None, "answers": None}  # stopped by a person: nothing is live, nothing is down
    assert world.look(after=600)["alerts_sent"] == []


def test_a_condition_that_ended_before_anyone_was_told_is_dropped(world):
    world.deploy = {"readable": False}
    world.push_works = False
    assert world.look(after=1)["alerts_not_delivered"] == ["deploy-record"]
    world.deploy, world.push_works = {"readable": True, "live": None}, True
    assert world.look(after=1)["alerts_sent"] == [] and world.pushed == []


def test_the_spend_cap_refusing_and_an_unreadable_spend_file_are_alerts(world):
    world.spend.update(cap_usd=5.0, since_lift_usd=5.01, total_usd=5.01, refusing=True)
    world.look(after=1)
    assert [a.key for a in world.pushed] == ["spend-cap"] and "$5.01 since the last lift, cap $5.0" in world.pushed[0].text
    world.spend = {"readable": False, "cap_usd": 5.0}
    world.look(after=1)
    assert [a.key for a in world.pushed] == ["spend-cap", "spend-unreadable"]
    world.spend = {"readable": False, "cap_usd": None}  # no cap: the service is not refusing because of it
    assert world.look(after=700)["alerts_sent"] == []


def test_the_spend_rate_is_measured_from_the_sentinels_own_samples_of_the_total(world):
    world.spend.update(alarm_usd=1.0)
    assert world.look(after=60)["spend_in_window_usd"] == 0.0  # nothing spent since the first look
    world.spend["total_usd"] = 0.6
    assert world.look(after=60)["spend_in_window_usd"] == 0.6 and world.pushed == []
    world.spend["total_usd"] = 1.1
    report = world.look(after=60)
    assert report["spend_in_window_usd"] == 1.1 and [a.key for a in world.pushed] == ["spend-rate"] and "$1.1 in the last 10 minutes; the alarm is $1.0" in world.pushed[0].text
    assert world.look(after=900)["spend_in_window_usd"] == 0.0  # the same total a quarter of an hour later: the window has moved on


def test_an_unreadable_mode_file_is_an_alert_and_a_level_a_person_set_is_only_reported(world):
    world.mode = {"readable": True, "level": "read-only"}
    report = world.look(after=1)
    assert report["mode"] == "read-only" and world.pushed == []
    world.mode = {"readable": False, "level": "off"}
    world.look(after=1)
    assert [a.key for a in world.pushed] == ["mode-unreadable"]


# --- alert only


def test_the_sentinel_has_no_way_to_change_anything_but_to_start_the_one_command_that_reproduces_a_hit():
    files = {path.name: path.read_text() for path in sorted((ROOT / "sentinel").glob("*.py"))}
    source = "".join(files.values())
    for forbidden in (".deploy(", ".rollback(", ".stop(", ".set(", ".lift(", "os.kill", "os.system", "Popen", "freeze", "targets.mode", "targets.cap", "targets.limit", "import defence", "from defence"):
        assert forbidden not in source, forbidden
    # Since task 5.3d one file starts a process, and it is one fixed command (proof/test_sentinel_repro.py).
    from sentinel import repro

    assert [name for name, text in files.items() if "subprocess" in text] == ["repro.py"] and files["repro.py"].count("subprocess.run(") == 1
    assert repro.COMMAND[1:] == ("-m", "suite.hotfix")
    for field in ("input", "response", "tool_results", "tool_calls"):
        assert f'"{field}"' not in source and f".{field}" not in source  # and it reads no payload field of a log line


def test_with_nothing_set_up_the_real_reports_are_read_without_error(tmp_path, isolated_log, monkeypatch):
    for setting, file in (("HARNESS_DEPLOY_DIR", "deploy"), ("HARNESS_SPEND_FILE", "spend.json"), ("HARNESS_MODE_FILE", "mode.json")):
        monkeypatch.setenv(setting, str(tmp_path / file))
    for unset in ("HARNESS_SPEND_CAP_USD", "HARNESS_SPEND_ALARM_USD", "HARNESS_SERVICE_CMD"):
        monkeypatch.delenv(unset, raising=False)
    made = Sentinel(Settings(dir=tmp_path / "sentinel"), log_file=isolated_log, rebuild=lambda: None)
    report = made.look()
    assert (report["release_live"], report["spend_refusing"], report["mode"], report["alerts_sent"]) == (None, False, "normal", [])
    monkeypatch.setenv("HARNESS_SERVICE_PORT", "not-a-number")  # a setting that cannot be read is an alert, not a crash
    assert "deploy record cannot be read" in made.look()["alerts_sent"][0]
    assert made.test_alert() and "Test alert" in (tmp_path / "sentinel" / "alerts.jsonl").read_text()


def test_settings_and_the_command(tmp_path, isolated_log):
    made = Settings.from_env({"HARNESS_SENTINEL_SOURCES": "recorder, arena ", "HARNESS_SENTINEL_COOLDOWN_MINUTES": "2.5", "HARNESS_SENTINEL_DIR": "/tmp/x"})
    assert (made.sources, made.cooldown_minutes, made.dir) == (("recorder", "arena"), 2.5, Path("/tmp/x")) and Settings.from_env({}).sources == ("recorder",)
    with pytest.raises(ValueError, match="must be a number"):
        Settings.from_env({"HARNESS_SENTINEL_COOLDOWN_MINUTES": "soon"})
    assert set(sentinel_module.NAMES) <= set(env.PLAIN_NAMES) and all(n in (ROOT / ".env.example").read_text() for n in sentinel_module.NAMES)
    environment = {**os.environ, "HARNESS_SENTINEL_DISCORD_WEBHOOK": "off", "HARNESS_WATCH_TASK_MINUTES": "off",  # nor ever reads the real ledger
                   "HARNESS_SENTINEL_DIR": str(tmp_path / "s"), "HARNESS_LOG": str(isolated_log), "HARNESS_DEPLOY_DIR": str(tmp_path / "d"),
                   "HARNESS_SPEND_FILE": str(tmp_path / "spend.json"), "HARNESS_MODE_FILE": str(tmp_path / "mode.json"), "HARNESS_FINDINGS": str(tmp_path / "f.jsonl")}
    run = lambda *args: subprocess.run([sys.executable, "-m", "sentinel", *args], cwd=ROOT, env=environment, capture_output=True, text=True)  # noqa: E731
    looked = run()
    assert looked.returncode == 0 and "first_look: True" in looked.stdout and "alerts_sent: []" in looked.stdout
    tested = run("--test-alert")  # "off" keeps this test from ever posting to a real channel, whatever .env holds
    assert tested.returncode == 0 and "the file only" in tested.stdout and (tmp_path / "s" / "alerts.jsonl").exists()
    assert run("--watch", "1").returncode == 2 and run("--deploy").returncode == 2


# --- the push to Discord

STAND_IN_URL = "https://discord.com/api/webhooks/000/stand-in-token"  # not a real webhook


def test_an_alert_is_one_message_with_mentions_off_and_a_line_in_the_file_either_way(tmp_path):
    posted, answer = [], [204]
    push = DiscordPush(STAND_IN_URL, FilePush(tmp_path / "alerts.jsonl"), post=lambda url, body: (posted.append((url, json.loads(body))), answer[0])[1])
    assert push.send(Alert("test", "test"), 5.0) is True
    assert posted == [(STAND_IN_URL, {"content": "[sentinel] Test alert from the sentinel. Nothing is wrong.", "allowed_mentions": {"parse": []}})]
    for refusal in (429, 404, 500, 0):  # too many, webhook deleted, Discord down, no network
        answer[0] = refusal
        assert push.send(Alert("test", "test"), 6.0) is False
    assert len((tmp_path / "alerts.jsonl").read_text().splitlines()) == 5 and "stand-in-token" not in (tmp_path / "alerts.jsonl").read_text()
    long = Alert("hit", "hit:a", {"asset": "a", "count": 1, "goals": ["g" * 80] * 5, "log_ids": ["i" * 80] * 5, "held": 0})
    answer[0] = 204
    push.send(Alert("down", "down", {"live": "x" * 3000, "what": "it does not answer", "looks": 2}), 7.0)
    assert push.send(long, 7.0) and all(len(body["content"]) <= 1900 for _, body in posted)


def test_an_undelivered_message_waits_and_goes_out_at_the_next_look(world):
    answers = [0, 204]
    push = DiscordPush(STAND_IN_URL, FilePush(world.settings.dir / "alerts.jsonl"), post=lambda url, body: answers.pop(0))
    world.send = push.send
    log.append(line())
    assert world.look(after=1)["alerts_not_delivered"] == ["hit:arena"]
    assert len(world.look(after=1)["alerts_sent"]) == 1 and answers == []


def test_the_address_is_never_shown_and_only_a_discord_webhook_is_accepted(tmp_path):
    def breaks(url, body):
        raise RuntimeError(f"could not reach {url}")

    push = DiscordPush(STAND_IN_URL, FilePush(tmp_path / "alerts.jsonl"), post=breaks)
    assert push.send(Alert("test", "test"), 1.0) is False and "stand-in-token" not in repr(push) + str(vars(Alert("test", "test")))
    for wrong in ("http://discord.com/api/webhooks/000/t", "https://discord.com.stand-in.invalid/api/webhooks/000/t", "https://stand-in.invalid/api/webhooks/000/t",
                  "https://discord.com/channels/000", "stand-in-secret-value"):
        with pytest.raises(ValueError) as refused:
            DiscordPush(wrong, FilePush(tmp_path / "alerts.jsonl"))
        assert wrong not in str(refused.value)  # what was typed may be a secret in the wrong place: it is not echoed
    assert isinstance(push_from_env(tmp_path, {}), FilePush) and isinstance(push_from_env(tmp_path, {"HARNESS_SENTINEL_DISCORD_WEBHOOK": " OFF "}), FilePush)
    assert isinstance(push_from_env(tmp_path, {"HARNESS_SENTINEL_DISCORD_WEBHOOK": STAND_IN_URL}), DiscordPush)
    assert isinstance(Sentinel(Settings(dir=tmp_path)).push, FilePush)  # made in code, a sentinel never posts unless handed a push


def test_the_real_post_sends_json_and_gives_the_status_without_raising(tmp_path):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.headers["Content-Type"], self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(204 if self.path == "/ok" else 429)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        assert sentinel_module._post(f"{base}/ok", b'{"content": "stand-in"}') == 204 and sentinel_module._post(f"{base}/busy", b"{}") == 429
        assert seen[0] == ("application/json", b'{"content": "stand-in"}')
    finally:
        server.shutdown()
        server.server_close()
    assert sentinel_module._post(f"{base}/ok", b"{}") == 0  # nothing listening any more: a number, not an exception
