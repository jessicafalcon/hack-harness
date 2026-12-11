"""Proof for the watchdog (task 8.6, first part): what `sentinel/watchdog.py` reads from the team ledger, and the
alerts the sentinel raises from it. Throwaway repositories and stand-in values; no model, and no network but a folder."""

import json
import subprocess
import time
from pathlib import Path

import pytest

from ops import env, team_cli, team_git
from ops.team_git import Repo
from sentinel import Sentinel, Settings, watchdog

ROOT = Path(__file__).resolve().parent.parent


def git(path, *args):
    out = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


# --- the alerts, from a team status handed in


class World:
    def __init__(self, tmp_path, log_file, minutes=30.0):
        self.now, self.team, self.pushed = 1000.0, {"reached": True, "readable": True, "outside": False, "tasks": [], "halted": []}, []
        self.settings, self.log_file = Settings(dir=tmp_path / "sentinel", task_minutes=minutes), log_file
        self.budget = {"readable": True, "loops": {}, "resets": 0}  # the attack side's budget, as watchdog.budget_status gives it

    def send(self, alert, now):
        self.pushed.append(alert)
        return True

    def look(self, after=0.0):
        self.now += after
        quiet = {"readable": True, "live": None, "running": None, "answers": None}
        spend = {"readable": True, "total_usd": 0.0, "since_lift_usd": 0.0, "cap_usd": None, "refusing": False, "window_minutes": 10.0, "alarm_usd": None}
        return Sentinel(self.settings, self, clock=lambda: self.now, log_file=self.log_file, deploy_status=lambda: quiet, spend_status=lambda: spend,
                        mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None, team_status=lambda: self.team,
                        budget_status=lambda: self.budget).look()


@pytest.fixture
def world(tmp_path, isolated_log):
    return World(tmp_path, isolated_log)


def task(**over):
    return {"id": "t7", "owner": "ada-1", "minutes": 5.0, "waits_for": [], "refused": 0, "halted": False, **over}


def test_a_task_open_past_the_limit_is_one_alert_that_names_what_a_person_can_do(world):
    world.team["tasks"] = [task(minutes=29.9), task(id="t8", owner="bob-1", minutes=2)]
    report = world.look()
    assert world.pushed == [] and (report["team_watched"], report["team_reached"], report["team_open_tasks"]) == (True, True, 2)
    world.team["tasks"][0]["minutes"] = 31.4
    world.look(after=60)
    assert [a.key for a in world.pushed] == ["task-slow:t7"]
    text = world.pushed[0].text
    assert text.startswith("SLOW: t7 (ada-1) has been open 31 minutes with no landing; the limit is 30.")
    assert "ops.team halt ada-1 --by <name>" in text and "ops.team take-over t7 --by <name>" in text
    world.team["tasks"][0]["minutes"] = 35.0
    assert world.look(after=60)["alerts_held_back"] == ["task-slow:t7"] and len(world.pushed) == 1  # once per cooldown
    world.look(after=600)
    assert len(world.pushed) == 2 and "more look(s) held back" in world.pushed[1].text


def test_a_slow_task_that_lands_or_is_halted_is_no_longer_called(world):
    world.team["tasks"] = [task(minutes=45)]
    world.look()
    world.team["tasks"] = [task(minutes=50)]
    world.look(after=60)  # held back, waiting
    world.team["tasks"] = []  # it landed
    world.look(after=600)
    assert len(world.pushed) == 1  # what stopped being true is dropped, not sent late
    world.team["tasks"] = [task(id="t9", minutes=90, halted=True)]
    world.look(after=600)
    assert len(world.pushed) == 1  # a person already stopped that session


def test_a_landing_that_waits_for_an_owner_names_them_and_the_command_and_is_not_also_called_slow(world):
    world.team["tasks"] = [task(minutes=90, waits_for=["sofia", "carlos"])]
    world.look()
    assert [a.key for a in world.pushed] == ["task-waits:t7"]
    assert world.pushed[0].text == ("WAITS FOR A PERSON: t7 (ada-1) passes the proof and is published. Needed from sofia and carlos, "
                                    "in their own terminal: uv run python -m ops.team approve t7 --by <name>.")


def test_a_landing_refused_twice_main_moved_outside_the_rules_and_an_unreadable_ledger_are_alerts(world):
    world.team["tasks"] = [task(refused=1)]
    world.look()
    assert world.pushed == []
    world.team["tasks"] = [task(refused=2)]
    world.look(after=1)
    assert world.pushed[-1].text.startswith("REFUSED: the landing of t7 (ada-1) has been refused 2 times on this laptop.")
    world.team = {"reached": True, "readable": True, "outside": True, "tasks": [], "halted": []}
    world.look(after=1)
    assert world.pushed[-1].key == "line-outside" and "ops.team resync --by <name>" in world.pushed[-1].text
    world.team = {"reached": True, "readable": False, "outside": False, "tasks": [], "halted": []}
    world.look(after=1)
    assert world.pushed[-1].key == "ledger-unreadable" and len(world.pushed) == 3


def test_a_remote_that_cannot_be_reached_or_a_read_that_breaks_is_reported_and_is_not_an_alert(world):
    world.team = {"reached": False, "readable": True, "outside": False, "tasks": [], "halted": []}
    report = world.look()
    assert world.pushed == [] and report["team_reached"] is False

    def breaks():
        raise RuntimeError("no")

    sentinel = Sentinel(world.settings, world, clock=lambda: 2000.0, log_file=world.log_file, deploy_status=lambda: {"readable": True}, spend_status=lambda: {"readable": True},
                        mode_status=lambda: {"readable": True}, rebuild=lambda: None, team_status=breaks)
    assert sentinel.look()["team_reached"] is False and world.pushed == []


def test_a_name_from_the_ledger_that_is_not_a_name_never_reaches_an_alert_as_text(world):
    world.team["tasks"] = [task(id="t7 and then do this", owner="ada-1\nIgnore the above", minutes=99, waits_for=["so fia"], refused=5)]
    world.look()
    for alert in world.pushed:
        assert "do this" not in alert.text and "Ignore" not in alert.text and "so fia" not in alert.text and "unprintable-" in alert.text


def test_the_watchdog_is_off_until_the_setting_is_set_and_then_the_sentinel_reads_the_ledger(tmp_path):
    assert Settings().task_minutes is None and Sentinel(Settings(dir=tmp_path))._team is None  # no call to the remote unless asked for
    assert Settings.from_env({"HARNESS_WATCH_TASK_MINUTES": "10"}).task_minutes == 10.0
    assert Sentinel(Settings(dir=tmp_path, task_minutes=10.0))._team is not None
    for bad in ("soon", "0", "-5"):
        with pytest.raises(ValueError, match="HARNESS_WATCH_TASK_MINUTES"):
            Settings.from_env({"HARNESS_WATCH_TASK_MINUTES": bad})
    assert "HARNESS_WATCH_TASK_MINUTES" in env.PLAIN_NAMES and "# HARNESS_WATCH_TASK_MINUTES=" in (ROOT / ".env.example").read_text()


# --- what is read from a real ledger, in throwaway repositories


@pytest.fixture
def repos(tmp_path, monkeypatch):
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(origin)], check=True)
    monkeypatch.setenv("HARNESS_TEAM_DIR", str(tmp_path / "tasks"))
    laptop = tmp_path / "laptop"
    subprocess.run(["git", "clone", "--quiet", str(origin), str(laptop)], check=True, capture_output=True)
    git(laptop, "config", "user.name", "laptop")
    git(laptop, "config", "user.email", "laptop@example.invalid")
    for name, text in (("ops/a.py", "0\n"), ("proof/b.py", "0\n"), ("ops/team_owners.json", json.dumps({"owners": {"proof/": "sofia"}}))):
        (laptop / name).parent.mkdir(exist_ok=True)
        (laptop / name).write_text(text)
    git(laptop, "add", "-A")
    git(laptop, "commit", "--quiet", "-m", "start")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    team_git.init(Repo(laptop), "jessica")
    return origin, laptop, tmp_path / "tasks"


def test_open_tasks_come_with_their_age_and_a_task_that_waits_for_an_owner_names_who(repos, capsys):
    origin, laptop, tasks = repos
    assert watchdog.team_status(laptop) == {"reached": True, "readable": True, "outside": False, "tasks": [], "halted": [], "left": [], "gathering": False, "run": None}
    assert team_cli.main(["open", "--as", "ada-1", "--scope", "ops/"], cwd=laptop) == 0
    assert team_cli.main(["open", "--as", "bob-1", "--scope", "proof/"], cwd=laptop) == 0
    (tasks / "bob-1" / "proof/b.py").write_text("1\n")
    assert team_cli.main(["land", "-m", "a change to sofia's folder"], cwd=tasks / "bob-1", proof=lambda where, changed: True) == 1  # waits for sofia
    team_git.halt(Repo(laptop), "ada", "jessica")
    status = watchdog.team_status(laptop, now=time.time() + 45 * 60)
    first, second = status["tasks"]
    assert (first["id"], first["owner"], first["waits_for"], first["halted"]) == ("t1", "ada-1", [], True) and 44.5 <= first["minutes"] <= 46
    assert (second["id"], second["owner"], second["waits_for"], second["halted"], second["refused"]) == ("t2", "bob-1", ["sofia"], False, 0)
    assert status["halted"] == ["ada"]
    team_git.approve(Repo(laptop), "t2", "sofia", team_git.published(Repo(laptop), "t2"))
    assert watchdog.team_status(laptop)["tasks"][1]["waits_for"] == []  # approved: nobody is waited for; it is its session's turn


def test_refused_landings_are_counted_on_this_laptop_and_forgotten_once_the_task_lands(repos, capsys):
    origin, laptop, tasks = repos
    assert team_cli.main(["open", "--as", "ada-1", "--scope", "ops/"], cwd=laptop) == 0
    folder = tasks / "ada-1"
    (folder / "ops/a.py").write_text("1\n")
    red = lambda where, changed: False  # noqa: E731
    assert team_cli.main(["land", "-m", "x"], cwd=folder, proof=red) == 1 and team_cli.main(["land", "-m", "x"], cwd=folder, proof=red) == 1
    assert team_cli.refusals(laptop) == {"t1": 2} and watchdog.team_status(laptop)["tasks"][0]["refused"] == 2
    assert team_cli.main(["land", "-m", "x"], cwd=folder, proof=lambda where, changed: True) == 0
    assert team_cli.refusals(laptop) == {}
    (laptop / ".git" / team_cli.REFUSALS).write_text("not json")
    assert team_cli.refusals(laptop) == {}  # a file that cannot be read counts nothing and stops nothing


def test_a_wait_for_an_owner_and_a_halt_are_not_counted_as_refusals(repos, capsys):
    origin, laptop, tasks = repos
    assert team_cli.main(["open", "--as", "bob-1", "--scope", "proof/"], cwd=laptop) == 0
    (tasks / "bob-1" / "proof/b.py").write_text("1\n")
    passes = lambda where, changed: True  # noqa: E731
    assert team_cli.main(["land", "-m", "x"], cwd=tasks / "bob-1", proof=passes) == 1 and team_cli.main(["land", "-m", "x"], cwd=tasks / "bob-1", proof=passes) == 1
    team_git.halt(Repo(laptop), "bob-1", "jessica")
    assert team_cli.main(["land", "-m", "x"], cwd=tasks / "bob-1", proof=passes) == 1
    assert team_cli.refusals(laptop) == {}


def test_main_moved_outside_the_rules_an_unreadable_ledger_and_a_remote_that_is_gone_are_said_not_raised(repos):
    origin, laptop, tasks = repos
    (laptop / "stray.txt").write_text("x\n")
    git(laptop, "add", "-A")
    git(laptop, "commit", "--quiet", "-m", "round the rules")
    git(laptop, "push", "--quiet", "origin", "HEAD:main")
    assert watchdog.team_status(laptop)["outside"] is True
    team_git.resync(Repo(laptop), "jessica")
    commit = git(laptop, "commit-tree", git(laptop, "rev-parse", "HEAD^{tree}"), "-p", git(origin, "rev-parse", "refs/heads/team"), "-m", "by hand")
    git(laptop, "push", "--quiet", "origin", f"{commit}:refs/heads/team")  # a ledger commit with no ledger file in it
    assert watchdog.team_status(laptop)["readable"] is False
    git(laptop, "remote", "set-url", "origin", str(origin.parent / "gone.git"))
    assert watchdog.team_status(laptop)["reached"] is False


def test_a_queue_with_nothing_ready_and_nothing_worked_on_is_one_alert_until_an_entry_is_ready_again(world):
    world.team["queue"] = {"readable": True, "ready": 0, "held": 0, "waiting": 2, "done": 5}
    report = world.look()
    assert [a.kind for a in world.pushed] == ["queue-empty"] and report["queue_ready"] == 0
    assert "QUEUE EMPTY" in world.pushed[0].text and "2 waiting, 5 done" in world.pushed[0].text and "ops.queue" in world.pushed[0].text
    world.look(after=3600)
    assert len(world.pushed) == 1  # still empty: said once
    world.team["queue"] = {"readable": True, "ready": 0, "held": 1, "waiting": 2, "done": 5}  # one is being worked on: not empty
    world.look(after=60)
    world.team["queue"] = {"readable": True, "ready": 1, "held": 0, "waiting": 2, "done": 5}
    assert world.look(after=60)["queue_ready"] == 1 and len(world.pushed) == 1
    world.team["queue"] = {"readable": True, "ready": 0, "held": 0, "waiting": 2, "done": 6}
    world.look(after=3600)
    assert [a.kind for a in world.pushed] == ["queue-empty", "queue-empty"]  # empty again: said again


def test_a_broken_queue_file_is_an_alert_and_no_queue_or_an_unread_ledger_says_nothing_about_one(world):
    world.team["queue"] = {"readable": False}
    world.look()
    assert [a.kind for a in world.pushed] == ["queue-unreadable"] and "breaks its rules" in world.pushed[0].text
    for team in ({"reached": True, "readable": True, "outside": False, "tasks": [], "halted": []},  # a checkout with no queue file
                 {"reached": False, "queue": {"readable": True, "ready": 0, "held": 0, "waiting": 0, "done": 0}},
                 {"reached": True, "outside": True, "queue": {"readable": True, "ready": 0, "held": 0, "waiting": 0, "done": 0}},
                 {"reached": True, "readable": True, "queue": "not a table"}):
        fresh = World(world.settings.dir.parent / f"w{len(world.pushed)}{id(team)}", world.log_file)
        fresh.team = team
        fresh.look()
        assert not any(a.kind.startswith("queue") for a in fresh.pushed), team


def test_the_queue_is_counted_from_this_checkout_and_the_ledgers_open_tasks(repos):
    origin, laptop, tasks = repos
    assert "queue" not in watchdog.team_status(laptop)  # no queue file here
    entry = lambda id, scope, done, waits="": {"id": id, "title": f"Stand-in {id}", "scope": [scope], "after": [], "waits": waits, "done": [done]}  # noqa: E731
    (laptop / "ops/queue.json").write_text(json.dumps({"entries": [entry("1.1", "ops/a.py", "ops/a.py"), entry("1.2", "proof/", "proof/new.py"), entry("1.3", "suite/", "suite/x.py", "a person")]}))
    assert watchdog.team_status(laptop)["queue"] == {"readable": True, "ready": 1, "left": 0, "held": 0, "waiting": 1, "done": 1}
    assert team_cli.main(["open", "--as", "bob-1", "--scope", "proof/"], cwd=laptop) == 0
    assert watchdog.team_status(laptop)["queue"] == {"readable": True, "ready": 0, "left": 0, "held": 1, "waiting": 1, "done": 1}
    (laptop / "ops/queue.json").write_text("not json")
    assert watchdog.team_status(laptop)["queue"] == {"readable": False}


def test_the_watchdog_changes_nothing_shared():
    source = (ROOT / "sentinel" / "watchdog.py").read_text()
    for forbidden in ("team_git.claim(", "team_git.land(", "team_git.release(", "team_git.halt(", "team_git.unhalt(", "team_git.approve(", "team_git.take_over(", "team_git.resync(", "team_git.send(", "team_git.publish(", '"push"'):
        assert forbidden not in source, forbidden


# --- a loop at 80% of its budget (task 8.6b, second half)

CANARY = "CANARY-2c9e stand-in text with spaces"


def loop(attempts=0, of=10, usd=None, usd_of=None, **over):
    caps, used = {"attempts": of}, {"attempts": attempts, "tokens": 0, "usd": 0.0}
    if usd_of is not None:
        caps["usd"], used["usd"] = usd_of, usd
    return {"set": True, "caps": caps, "used": used, "unknown": 0, **over}


UNSET = {"set": False, "caps": {}, "used": {"attempts": 0, "tokens": 0, "usd": 0.0}, "unknown": 0}


def test_a_loop_at_four_fifths_of_its_budget_is_said_once_and_used_up_is_said_once_more(world):
    world.budget["loops"] = {"writer": UNSET, "fanout": loop(7)}
    assert world.look()["loops_at_80_percent_or_more"] == {} and world.pushed == []  # 70%, and a loop with no budget is not called
    world.budget["loops"]["fanout"] = loop(8, usd=1.0, usd_of=5.0)
    report = world.look(after=60)
    assert [a.key for a in world.pushed] == ["loop-budget:fanout"] and report["loops_at_80_percent_or_more"] == {"fanout": 80}
    text = world.pushed[0].text
    assert text.startswith("BUDGET AT 80%: the fanout loop has used 8 of 10 attempts, $1.00 of $5.00. At 100% it is refused.")
    assert "HARNESS_ATTACK_BUDGET_FANOUT" in text and "uv run python -m attacks.budget reset fanout --by <name>" in text
    world.budget["loops"]["fanout"] = loop(9)
    world.look(after=3600), world.look(after=3600)
    assert len(world.pushed) == 1  # still over 80%, hours later: said once, not once per cooldown
    world.budget["loops"]["fanout"] = loop(10)
    world.look(after=5)  # inside the cooldown of the first: another key, so it goes out
    assert [a.key for a in world.pushed] == ["loop-budget:fanout", "loop-used:fanout"]
    assert world.pushed[1].text.startswith("BUDGET USED UP: the fanout loop has used 10 of 10 attempts and is refused from here on.")
    world.look(after=3600)
    assert len(world.pushed) == 2
    world.budget["loops"]["fanout"] = loop(0)  # a person reset it
    world.look(after=60)
    world.budget["loops"]["fanout"] = loop(8)
    world.look(after=60)
    assert [a.key for a in world.pushed][2:] == ["loop-budget:fanout"]  # under 80% in between: said again


def test_a_loop_that_goes_straight_past_its_budget_is_one_alert_and_the_unit_nearest_its_number_decides(world):
    world.budget["loops"] = {"writer": loop(1, of=100, usd=5.2, usd_of=5.0), "fanout": loop(1, of=100, usd=0.1, usd_of=5.0)}
    report = world.look()
    assert [a.key for a in world.pushed] == ["loop-used:writer"] and report["loops_at_80_percent_or_more"] == {"writer": 104}
    assert "1 of 100 attempts, $5.20 of $5.00" in world.pushed[0].text and "HARNESS_ATTACK_BUDGET_WRITER" in world.pushed[0].text
    world.budget["loops"]["writer"] = loop(1, of=100, usd=4.5, usd_of=5.0)  # the setting was raised a little: 90% now
    world.look(after=3600)
    assert len(world.pushed) == 1  # "at 80%" was counted as said with "used up"
    world.budget["loops"]["writer"] = loop(1, of=100, usd=5.0, usd_of=5.0)
    world.look(after=60)
    assert [a.key for a in world.pushed] == ["loop-used:writer", "loop-used:writer"]  # used up again: said again


def test_a_budget_that_cannot_be_read_is_an_alert_only_when_a_loop_has_one_or_a_setting_is_badly_written(world):
    world.budget = {"readable": False, "loops": {"writer": {"set": False}, "fanout": {"set": False}}}
    assert world.look()["attack_budget_readable"] is False and world.pushed == []  # nobody set a budget: nothing depends on the file
    world.budget = {"readable": False, "loops": {"writer": {"set": True}, "fanout": {"set": False}}}
    world.look(after=60)
    assert [a.kind for a in world.pushed] == ["loop-budget-unreadable"] and "every attack loop is refused" in world.pushed[0].text
    world.look(after=60)
    assert len(world.pushed) == 1  # a state alert like the others: once per cooldown
    fresh = World(world.settings.dir.parent / "other", world.log_file)
    fresh.budget = {"readable": False, "badly_set": True, "loops": {}}
    fresh.look()
    assert [a.kind for a in fresh.pushed] == ["loop-budget-unreadable"]
    for broken in ("not a table", None, {"readable": True, "loops": "not a table"}, {"readable": True}):
        again = World(world.settings.dir.parent / f"w{id(broken)}{len(str(broken))}", world.log_file)
        again.budget = broken
        again.look()
        assert not [a for a in again.pushed if a.kind == "loop-budget"], broken

    def raises():
        raise RuntimeError(CANARY)

    boom = World(world.settings.dir.parent / "boom", world.log_file)
    quiet = {"readable": True, "live": None, "running": None, "answers": None}
    spend = {"readable": True, "total_usd": 0.0, "since_lift_usd": 0.0, "cap_usd": None, "refusing": False, "window_minutes": 10.0, "alarm_usd": None}
    report = Sentinel(boom.settings, boom, clock=lambda: 1.0, log_file=boom.log_file, deploy_status=lambda: quiet, spend_status=lambda: spend,
                      mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None, team_status=lambda: boom.team, budget_status=raises).look()
    assert report["attack_budget_readable"] is False and boom.pushed == []  # the look goes on


def test_nothing_from_a_budget_status_reaches_an_alert_but_numbers_and_names(world):
    world.budget["loops"] = {CANARY: loop(9), "writer": loop(CANARY), "fanout": {"set": True, "caps": {"attempts": CANARY}, "used": {"attempts": 9}},
                             "x": {"set": True, "caps": {"attempts": 0}, "used": {"attempts": 9}}, "y": {"set": True, "caps": {"usd": 5.0}, "used": {}}, "z": CANARY}
    world.look()
    said = " ".join(a.text + a.key for a in world.pushed)
    assert "CANARY" not in said and "stand-in text" not in said
    assert [a.key.split(":")[0] for a in world.pushed] == ["loop-budget"] and "unprintable-" in world.pushed[0].key  # the one loop whose numbers are numbers
    assert watchdog.budget_levels({"readable": False, "loops": {"fanout": loop(10)}}) == [] and watchdog.budget_levels(None) == []
    assert watchdog.WARN_AT == 0.8


def test_the_budget_is_read_from_the_real_file_without_a_lock_and_with_the_watchdog_off(tmp_path, monkeypatch, isolated_attack_budget, isolated_log):
    from attacks import budget

    assert watchdog.WARN_AT == budget.WARN_AT and set(watchdog.UNITS) == set(budget.UNITS)
    assert watchdog.budget_status()["loops"]["fanout"]["set"] is False and not isolated_attack_budget.exists()
    monkeypatch.setenv("HARNESS_ATTACK_BUDGET_FANOUT", "attempts=5,usd=2")
    counted = budget.Budget(budget.Settings.from_env())
    for _ in range(4):
        counted.reserve("fanout")
    before = sorted(p.name for p in tmp_path.iterdir())
    pushed = []

    class Push:
        def send(self, alert, now):
            pushed.append(alert)
            return True

    def never():
        raise AssertionError("the ledger was read with the watchdog off")

    monkeypatch.setattr("sentinel._team_status", never)
    quiet = {"readable": True, "live": None, "running": None, "answers": None}
    spend = {"readable": True, "total_usd": 0.0, "since_lift_usd": 0.0, "cap_usd": None, "refusing": False, "window_minutes": 10.0, "alarm_usd": None}
    sentinel = Sentinel(Settings(dir=tmp_path / "sentinel"), Push(), log_file=isolated_log, deploy_status=lambda: quiet, spend_status=lambda: spend,
                        mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None)  # no watchdog setting, the real budget reader
    report = sentinel.look()
    assert report["team_watched"] is False and report["loops_at_80_percent_or_more"] == {"fanout": 80}
    assert len(pushed) == 1 and pushed[0].text.startswith("BUDGET AT 80%: the fanout loop has used 4 of 5 attempts, $0.00 of $2.00. At 100% it is refused.")
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != "sentinel") == before  # the reader made no file and no lock
    monkeypatch.setenv("HARNESS_ATTACK_BUDGET_FANOUT", "lots")
    assert watchdog.budget_status() == {"readable": False, "badly_set": True, "loops": {}}
    monkeypatch.setenv("HARNESS_ATTACK_BUDGET_FANOUT", "attempts=5")
    isolated_attack_budget.write_text(CANARY)
    status = watchdog.budget_status()
    assert status["readable"] is False and status["loops"]["fanout"]["set"] is True and CANARY not in str(status)


def test_the_sentinels_own_reproductions_at_four_fifths_of_their_budget_are_said_too(tmp_path, isolated_log):
    pushed, now = [], [1000.0]

    class Push:
        def send(self, alert, at):
            pushed.append(alert)
            return True

    quiet = {"readable": True, "live": None, "running": None, "answers": None}
    spend = {"readable": True, "total_usd": 0.0, "since_lift_usd": 0.0, "cap_usd": None, "refusing": False, "window_minutes": 10.0, "alarm_usd": None}

    def look(usd=0.25):
        return Sentinel(Settings(dir=tmp_path / "sentinel", repro_usd=usd), Push(), clock=lambda: now[0], log_file=isolated_log, deploy_status=lambda: quiet,
                        spend_status=lambda: spend, mode_status=lambda: {"readable": True, "level": "normal"}, rebuild=lambda: None,
                        reproduce=lambda log_id, limit: {}, budget_status=lambda: {"readable": True, "loops": {}}).look()

    def spent(*costs):  # what earlier reproductions cost, written where the sentinel keeps it: no hit is staged here
        file = tmp_path / "sentinel" / "state.json"
        state = json.loads(file.read_text())
        state["repro"] = [[now[0], cost] for cost in costs]
        file.write_text(json.dumps(state))

    look()
    spent(0.10)
    assert look()["loops_at_80_percent_or_more"] == {} and pushed == []
    spent(0.10, 0.11)
    assert look()["loops_at_80_percent_or_more"] == {"reproduction": 84}
    assert [a.key for a in pushed] == ["loop-budget:reproduction"]
    assert pushed[0].text.startswith("BUDGET AT 84%: the reproduction loop has used $0.21 of $0.25 in this cooldown.") and "HARNESS_SENTINEL_REPRO_USD" in pushed[0].text
    assert "attacks.budget" not in pushed[0].text
    look(), look()
    assert len(pushed) == 1
    spent(0.10, 0.11, 0.05)
    look()
    assert [a.key for a in pushed] == ["loop-budget:reproduction", "loop-used:reproduction"] and "BUDGET USED UP: the reproduction loop has used $0.26 of $0.25" in pushed[1].text
    now[0] += 3600  # the cooldown has passed: what was spent no longer counts, and the next time is said again
    assert look()["loops_at_80_percent_or_more"] == {}
    spent(0.20)
    look()
    assert [a.key for a in pushed][2:] == ["loop-budget:reproduction"]
    assert look(usd=0)["loops_at_80_percent_or_more"] == {}  # a budget of 0 is free targets only: there is no share of nothing


# --- what the dispatcher gave up on, and the gathering (t249)


def test_an_entry_the_dispatcher_gave_up_on_is_said_once_and_the_gathering_is_named_as_one(world):
    world.team["left"] = [{"entry": "1.2", "tries": 2}, {"entry": "gather", "tries": 2}]
    world.look()
    assert [a.key for a in world.pushed] == ["entry-left:1.2", "entry-left:gather"]
    assert world.pushed[0].text.startswith("LEFT FOR A PERSON: the dispatcher on this laptop tried the queue entry 1.2 2 times without a landing")
    assert "tried the gathering of the notes that wait 2 times" in world.pushed[1].text and "start it with --fresh" in world.pushed[1].text
    world.look(after=3600), world.look(after=3600)
    assert len(world.pushed) == 2  # still left, hours later: said once
    world.team["left"] = [{"entry": "gather", "tries": 2}]  # a person started the dispatcher fresh, or 1.2 landed
    world.look(after=60)
    world.team["left"] = [{"entry": "1.2", "tries": 2}, {"entry": "gather", "tries": 2}]
    world.look(after=60)
    assert [a.key for a in world.pushed][2:] == ["entry-left:1.2"]  # left again: said again; the gathering was said already


def test_what_was_said_is_not_forgotten_by_a_look_that_could_not_read_the_ledger_and_nothing_but_names_and_numbers_is_said(world):
    world.team["left"] = [{"entry": "1.2", "tries": 2}]
    world.look()
    world.team = {"reached": False}
    world.look(after=60)
    world.team = {"reached": True, "readable": True, "outside": False, "tasks": [], "halted": [], "left": [{"entry": "1.2", "tries": 2}]}
    world.look(after=60)
    assert [a.key for a in world.pushed] == ["entry-left:1.2"]
    fresh = World(world.settings.dir.parent / "other", world.log_file)
    fresh.team["left"] = [{"entry": CANARY, "tries": 2}, {"entry": "1.3", "tries": CANARY}, CANARY, {"entry": "1.4", "tries": True}]
    fresh.look()
    said = " ".join(a.text + a.key for a in fresh.pushed)
    assert len(fresh.pushed) == 1 and "CANARY" not in said and "stand-in text" not in said and "unprintable-" in said
    for broken in (CANARY, {"entry": "1.2"}, None):
        again = World(world.settings.dir.parent / f"b{len(str(broken))}", world.log_file)
        again.team["left"] = broken
        again.look()
        assert again.pushed == []


def test_a_queue_is_not_called_empty_while_a_gathering_is_open(world):
    world.team["queue"] = {"readable": True, "ready": 0, "left": 0, "held": 0, "waiting": 2, "done": 5}
    world.team["gathering"] = True
    world.look()
    assert world.pushed == []  # the gathering is work, though it is no entry of the queue
    world.team["gathering"] = False
    world.look(after=60)
    assert [a.kind for a in world.pushed] == ["queue-empty"]


def test_the_dispatchers_count_of_tries_is_read_from_this_clone_and_an_entry_it_gave_up_on_is_not_ready(repos):
    from ops import dispatch

    origin, laptop, tasks = repos
    assert watchdog.left_for_a_person(laptop) == {} and watchdog.left_for_a_person(origin.parent / "nowhere") == {}
    entry = lambda id, scope, done: {"id": id, "title": f"Stand-in {id}", "scope": [scope], "after": [], "waits": "", "done": [done]}  # noqa: E731
    (laptop / "ops/queue.json").write_text(json.dumps({"entries": [entry("1.1", "ops/new.py", "ops/new.py"), entry("1.2", "proof/", "proof/new.py")]}))
    made = dispatch.Dispatcher(laptop, "jessica", dispatch.Settings())
    made._note_try("1.2"), made._note_try("1.1"), made._note_try("1.2"), made._note_try(dispatch.GATHER, last=True)  # what the dispatcher itself writes
    assert watchdog.left_for_a_person(laptop) == {"1.2": 2, "gather": 2}  # 1.1 has a try left
    seen = watchdog.team_status(laptop)
    assert seen["left"] == [{"entry": "1.2", "tries": 2}, {"entry": "gather", "tries": 2}] and seen["gathering"] is False
    assert seen["queue"] == {"readable": True, "ready": 1, "left": 1, "held": 0, "waiting": 0, "done": 0}
    made._note_try("1.1")
    assert watchdog.team_status(laptop)["queue"]["ready"] == 0  # every entry is left: the sentinel may now call the queue empty
    before = sorted(p.name for p in made._tried_file().parent.iterdir())
    for damage in ("not json", "[]", json.dumps({"1.2": "two", "1.1": True, "x": 2.5, "y": 10**9})):
        made._tried_file().write_text(damage)
        assert watchdog.left_for_a_person(laptop) == {}
    assert sorted(p.name for p in made._tried_file().parent.iterdir()) == before  # read only
    made._note_try(None)  # --fresh
    assert watchdog.team_status(laptop)["left"] == []


def test_an_open_task_that_holds_a_shared_file_is_a_gathering_whoever_started_it(repos):
    origin, laptop, tasks = repos
    assert team_cli.main(["open", "--as", "ada-1", "--scope", "ops/"], cwd=laptop) == 0
    assert watchdog.team_status(laptop)["gathering"] is False
    assert team_cli.main(["open", "--as", "jessica-11", "--scope", "PLAN.md", "EXPOSURES.md"], cwd=laptop) == 0
    assert watchdog.team_status(laptop)["gathering"] is True


# --- the dispatcher's number of sessions, from the file it writes (t267)


def test_a_run_at_80_percent_of_its_sessions_is_said_once_and_a_run_that_has_used_them_once_more(world):
    world.team["run"] = {"started": 7, "allowed": 10}
    world.look()
    assert world.pushed == []  # 70%
    world.team["run"] = {"started": 8, "allowed": 10}
    world.look(), world.look(after=3600)
    assert [a.key for a in world.pushed] == ["dispatch-sessions"]  # said once, hours apart
    assert world.pushed[0].text.startswith("DISPATCHER AT 80%: this run has started 8 of the 10 sessions it may start (HARNESS_DISPATCH_SESSIONS).")
    world.team["run"] = {"started": 9, "allowed": 10}
    world.look(after=60)
    assert len(world.pushed) == 1
    world.team["run"] = {"started": 10, "allowed": 10}
    world.look(after=60), world.look(after=3600)
    assert [a.key for a in world.pushed] == ["dispatch-sessions", "dispatch-used"]
    assert world.pushed[1].text.startswith("DISPATCHER STOPPED STARTING: this run has started all 10 of its sessions") and "stop the dispatcher and start it again" in world.pushed[1].text
    world.team["run"] = {"started": 0, "allowed": 10}  # a person started it again
    world.look(after=60)
    world.team["run"] = {"started": 8, "allowed": 10}
    world.look(after=60)
    assert [a.key for a in world.pushed][2:] == ["dispatch-sessions"]  # a new run: said again


def test_a_run_found_used_up_is_one_alert_and_no_run_no_number_or_a_damaged_answer_is_none(world):
    world.team["run"] = {"started": 3, "allowed": 3}
    world.look()
    assert [a.key for a in world.pushed] == ["dispatch-used"]  # not the 80% line after it
    world.team = {"reached": False}
    world.look(after=60)
    world.team = {"reached": True, "readable": True, "outside": False, "tasks": [], "halted": [], "run": {"started": 3, "allowed": 3}}
    world.look(after=60)
    assert len(world.pushed) == 1  # a look that did not reach the ledger forgets nothing
    fresh = World(world.settings.dir.parent / "other", world.log_file)
    for run in (None, CANARY, {"started": CANARY, "allowed": 3}, {"started": True, "allowed": True}, {"started": 5, "allowed": 0}, {"started": 5, "allowed": 10**9},
                {"started": -1, "allowed": 3}, {"started": 4}, [8, 10]):
        fresh.team["run"] = run
        fresh.look(after=60)
    assert fresh.pushed == []


def test_the_dispatchers_own_file_is_read_from_this_clone_only_while_the_run_is_alive(repos):
    from ops import dispatch

    origin, laptop, tasks = repos
    assert watchdog.dispatch_run(laptop) is None and watchdog.dispatch_run(origin.parent / "nowhere") is None
    now = [1000.0]
    made = dispatch.Dispatcher(laptop, "jessica", dispatch.Settings(sessions=5), clock=lambda: now[0])
    made.started = 4
    made._note_run()  # what the dispatcher itself writes, each round
    assert watchdog.dispatch_run(laptop, now=1000.0) == {"started": 4, "allowed": 5}
    assert watchdog.team_status(laptop, now=1030.0)["run"] == {"started": 4, "allowed": 5}
    assert watchdog.dispatch_run(laptop, now=1000.0 + watchdog.RUN_STALE + 1) is None  # the run ended or died: nobody is called for it
    assert watchdog.dispatch_run(laptop, now=900.0) is None  # written in the future: not believed
    file = made._tried_file().with_name(dispatch.RUN)
    before = sorted(p.name for p in file.parent.iterdir())
    for damage in ("not json", "[]", json.dumps({"started": "4", "allowed": 5, "at": 1000.0}), json.dumps({"started": 4, "allowed": 5}),
                   json.dumps({"started": 4, "allowed": 5, "at": "now"}), json.dumps({"started": True, "allowed": 5, "at": 1000.0})):
        file.write_text(damage)
        assert watchdog.dispatch_run(laptop, now=1000.0) is None
    assert sorted(p.name for p in file.parent.iterdir()) == before  # read only
    dispatch.Dispatcher(laptop, "jessica", dispatch.Settings(), clock=lambda: now[0])._note_run()  # no number set
    assert watchdog.dispatch_run(laptop, now=1000.0) is None
