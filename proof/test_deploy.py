"""Proof for deploy and rollback (task 4.3). No model, no network beyond this machine: a stand-in
service in a throwaway repository, on ports nothing else holds."""

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

from ops import deploy as deploy_module
from ops import env
from ops.deploy import Deployer, Refused, Settings, free_port, stand_in_commit, stand_in_repo

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo(tmp_path):
    return stand_in_repo(tmp_path / "repo")


@pytest.fixture
def deployer(tmp_path, repo):
    settings = Settings(command=[sys.executable, "service.py"], port=free_port(), trial_port=free_port(), wait=3.0, dir=tmp_path / "deploy", repo=repo, line="main")
    made = Deployer(settings, clock=lambda: 7000.0)
    yield made
    state = made.read()
    for entry in [*(state["history"] if state else []), *([state["live"]] if state and state["live"] else [])]:
        made._stop(entry)
    for child in made._children.values():
        if child.poll() is None:
            child.kill()


def says(deployer, port=None) -> str:
    """What the service on the real port answers: its version, a space, the commit it was started as."""
    with urllib.request.urlopen(f"http://127.0.0.1:{port or deployer.s.port}/", timeout=2) as reply:
        return reply.read().decode()


# --- deploy


def test_a_deploy_starts_the_commit_from_a_folder_of_its_own_and_records_who_and_when(deployer, repo):
    one = stand_in_commit(repo, "one")
    (repo / "service.py").write_text("raise SystemExit('half-done work in the working folder')")  # not committed: never what runs
    result = deployer.deploy(by=" ops-stand-in ")
    assert (result.did, result.commit, result.was, result.downtime) == ("deployed", one, None, 0.0)
    assert says(deployer) == f"one {one}"
    live = json.loads(deployer.file.read_text())["live"]
    assert (live["commit"], live["by"], live["time"], live["how"]) == (one, "ops-stand-in", 7000.0, "deploy")
    assert deployer.status() | {"set_at": None} == {"readable": True, "live": one[:12], "running": True, "answers": True, "set_by": "ops-stand-in",
                                                     "set_at": None, "how": "deploy", "rollback_goes_to": None, "withdrawn": []}


def test_a_second_deploy_replaces_the_first_and_the_same_commit_again_changes_nothing(deployer, repo):
    one, two = stand_in_commit(repo, "one"), stand_in_commit(repo, "two")
    deployer.deploy(one, by="ops-stand-in")
    first = json.loads(deployer.file.read_text())["live"]
    result = deployer.deploy(two, by="ops-stand-in")
    assert (result.did, result.was) == ("deployed", one) and result.downtime > 0 and says(deployer) == f"two {two}"
    assert not deployer._alive(first) and deployer.status()["rollback_goes_to"] == one[:12]
    held = deployer.file.read_text()
    assert deployer.deploy(two, by="ops-stand-in").did == "already live" and deployer.file.read_text() == held


def test_only_a_commit_on_the_line_is_deployed(deployer, repo):
    one = stand_in_commit(repo, "one")
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "side"], check=True)
    side = stand_in_commit(repo, "not landed")
    deployer.deploy(one, by="ops-stand-in")
    with pytest.raises(Refused, match="is not on main"):
        deployer.deploy(side, by="ops-stand-in")
    with pytest.raises(Refused, match="no such commit"):
        deployer.deploy("0" * 40, by="ops-stand-in")
    assert says(deployer) == f"one {one}"


@pytest.mark.parametrize("fault", ["exits", "silent"])
def test_a_release_that_does_not_start_is_refused_in_the_trial_and_the_live_one_is_never_stopped(deployer, repo, fault):
    deployer.s.wait = 1.0
    deployer.deploy(stand_in_commit(repo, "one"), by="ops-stand-in")
    before = json.loads(deployer.file.read_text())
    broken = stand_in_commit(repo, "broken", fault)
    with pytest.raises(Refused, match="the trial"):
        deployer.deploy(broken, by="ops-stand-in")
    assert json.loads(deployer.file.read_text()) == before and deployer._alive(before["live"]) and says(deployer).startswith("one ")
    assert deployer._port_free(deployer.s.trial_port, patience=0)  # and nothing of the broken one is left running


def test_a_release_that_passes_the_trial_and_fails_on_the_real_port_brings_the_old_one_back(deployer, repo, monkeypatch):
    monkeypatch.setenv("STAND_IN_BREAKS_ON", str(deployer.s.port))
    one = stand_in_commit(repo, "one")
    deployer.deploy(one, by="ops-stand-in")
    two = stand_in_commit(repo, "two", "real port only")
    with pytest.raises(Refused, match="The old release .* is running again"):
        deployer.deploy(two, by="ops-stand-in")
    status = deployer.status()
    assert (status["live"], status["running"], status["answers"], status["rollback_goes_to"]) == (one[:12], True, True, None) and says(deployer) == f"one {one}"


def test_a_port_held_by_something_else_refuses_the_deploy_instead_of_taking_its_answer_for_ours(deployer, repo, monkeypatch):
    monkeypatch.setattr(deploy_module, "PORT_WAIT", 0.2)
    one = stand_in_commit(repo, "one")
    stranger = subprocess.Popen([sys.executable, "service.py"], cwd=repo, env={**os.environ, "PORT": str(deployer.s.trial_port)})
    try:
        while deployer._port_free(deployer.s.trial_port, patience=0):  # until the stranger is listening
            assert stranger.poll() is None
        with pytest.raises(Refused, match="held by a process this command did not start"):
            deployer.deploy(one, by="ops-stand-in")
        assert deployer.status()["live"] is None
    finally:
        stranger.kill()
        stranger.wait()


# --- rollback


def test_a_rollback_goes_to_the_release_before_and_a_second_one_does_not_come_back_to_the_bad_one(deployer, repo):
    one, two, three = (stand_in_commit(repo, name) for name in ("one", "two", "three"))
    for commit in (one, two, three):
        deployer.deploy(commit, by="ops-stand-in")
    result = deployer.rollback(by="second-person")
    assert (result.did, result.commit, result.was) == ("rolled back", two, three) and says(deployer) == f"two {two}"
    live = json.loads(deployer.file.read_text())["live"]
    assert (live["by"], live["how"]) == ("second-person", "rollback") and deployer.status()["withdrawn"] == [three[:12]]
    assert deployer.rollback(by="second-person").commit == one and says(deployer) == f"one {one}"  # not back to three
    assert deployer.status()["withdrawn"] == [three[:12], two[:12]]
    with pytest.raises(Refused, match="no earlier release"):
        deployer.rollback(by="second-person")
    assert says(deployer) == f"one {one}"


def test_a_withdrawn_release_is_not_deployed_again_unless_someone_says_so(deployer, repo):
    one, two = stand_in_commit(repo, "one"), stand_in_commit(repo, "two")
    deployer.deploy(one, by="ops-stand-in")
    deployer.deploy(two, by="ops-stand-in")
    deployer.rollback(by="ops-stand-in")
    with pytest.raises(Refused, match="was rolled back from"):
        deployer.deploy(two, by="ops-stand-in")
    assert says(deployer) == f"one {one}"
    deployer.deploy(two, by="lead-stand-in", again=True)
    assert says(deployer) == f"two {two}" and deployer.status()["withdrawn"] == []


def test_a_rollback_to_a_named_release_only_goes_where_the_service_has_been(deployer, repo):
    one, two, three, never = (stand_in_commit(repo, name) for name in ("one", "two", "three", "never live"))
    for commit in (one, two, three):
        deployer.deploy(commit, by="ops-stand-in")
    with pytest.raises(Refused, match="has not been live here"):
        deployer.rollback(by="ops-stand-in", to=never[:10])
    assert deployer.rollback(by="ops-stand-in", to=one[:10]).commit == one and says(deployer) == f"one {one}"


def test_a_rollback_with_nothing_live_or_nothing_before_changes_nothing(deployer, repo):
    with pytest.raises(Refused, match="nothing is live"):
        deployer.rollback(by="ops-stand-in")
    deployer.deploy(stand_in_commit(repo, "one"), by="ops-stand-in")
    with pytest.raises(Refused, match="no earlier release"):
        deployer.rollback(by="ops-stand-in")
    assert says(deployer).startswith("one ")


def test_a_rollback_whose_release_no_longer_starts_says_that_nothing_is_running(deployer, repo, monkeypatch):
    monkeypatch.setenv("STAND_IN_BREAKS_ON", "none")
    one = stand_in_commit(repo, "one", "real port only")
    deployer.deploy(one, by="ops-stand-in")
    deployer.deploy(stand_in_commit(repo, "two"), by="ops-stand-in")
    monkeypatch.setenv("STAND_IN_BREAKS_ON", str(deployer.s.port))  # what was fine then does not start now
    with pytest.raises(Refused, match="NOTHING IS RUNNING NOW"):
        deployer.rollback(by="ops-stand-in")
    status = deployer.status()
    assert (status["live"], status["running"]) == (None, None) and deployer._port_free(deployer.s.port, patience=0)


# --- the release folder, the record, the process


def test_a_release_folder_altered_after_it_was_made_is_made_again_from_the_commit(deployer, repo):
    one, two = stand_in_commit(repo, "one"), stand_in_commit(repo, "two")
    deployer.deploy(one, by="ops-stand-in")
    deployer.deploy(two, by="ops-stand-in")
    kept = deployer._folder(one)
    (kept / "service.py").write_text("raise SystemExit('altered')")
    (kept / "cache.tmp").write_text("an extra file is not looked at")
    assert not deployer._intact(kept, one)
    deployer.rollback(by="ops-stand-in")
    assert says(deployer) == f"one {one}" and deployer._intact(kept, one)


def test_the_spend_total_the_mode_and_the_log_are_this_checkouts_for_every_release_and_keys_come_by_the_environment(deployer, repo, monkeypatch):
    monkeypatch.delenv("HARNESS_SPEND_FILE", raising=False)
    monkeypatch.delenv("HARNESS_MODE_FILE", raising=False)
    monkeypatch.setenv("HARNESS_LOG", "/somewhere/set/by/a/person.jsonl")
    monkeypatch.setenv("STAND_IN_SETTING", "stand-in-value")
    (repo / "service.py").write_text("import json, os\nopen(os.environ['OUT'], 'w').write(json.dumps(dict(os.environ)))\n")
    monkeypatch.setenv("OUT", str(deployer.s.dir.parent / "seen.json"))
    deployer.s.dir.mkdir(parents=True)
    child = deployer._start("c" * 40, repo, 1)
    deployer._children[child["pid"]].wait()
    seen = json.loads((deployer.s.dir.parent / "seen.json").read_text())
    assert (seen["PORT"], seen["HARNESS_RELEASE"], seen["STAND_IN_SETTING"]) == ("1", "c" * 40, "stand-in-value") and "VIRTUAL_ENV" not in seen
    assert seen["HARNESS_SPEND_FILE"] == str(ROOT / "state" / "spend.json") and seen["HARNESS_MODE_FILE"] == str(ROOT / "state" / "mode.json")
    assert seen["HARNESS_LOG"] == "/somewhere/set/by/a/person.jsonl"  # a value a person set wins
    assert seen["HARNESS_RECORDER_MISSED"].endswith("recorder_missed.jsonl")  # the same note of missed lines for every release


def test_a_damaged_record_refuses_every_step_and_says_so(deployer, repo):
    one = stand_in_commit(repo, "one")
    deployer.deploy(one, by="ops-stand-in")
    good = deployer.file.read_text()
    for damage in ("damaged", json.dumps({"live": {"commit": one}, "history": [], "withdrawn": []})):
        deployer.file.write_text(damage)
        assert deployer.status()["readable"] is False
        for step in (lambda: deployer.deploy(one, by="x"), lambda: deployer.rollback(by="x"), lambda: deployer.stop(by="x")):
            with pytest.raises(Refused, match="is damaged"):
                step()
    deployer.file.write_text(good)
    assert says(deployer) == f"one {one}"  # and the service was left alone


def test_a_process_is_the_same_one_only_if_it_started_at_the_same_moment(deployer):
    mine = {"pid": os.getpid(), "started": deploy_module._born(os.getpid())}
    assert deployer._alive(mine) and not deployer._alive({**mine, "started": "Thu Jan  1 00:00:00 1970"})  # another process that got the number
    assert not deployer._alive(None) and not deployer._alive({"pid": 0, "started": None})
    deployer._stop({**mine, "started": "Thu Jan  1 00:00:00 1970"})  # and it is not sent a signal: this test is still running


def test_stop_ends_the_service_and_a_deploy_afterwards_starts_it_again(deployer, repo):
    one = stand_in_commit(repo, "one")
    deployer.deploy(one, by="ops-stand-in")
    assert deployer.stop(by="ops-stand-in").was == one and deployer._port_free(deployer.s.port, patience=0) and deployer.status()["live"] is None
    assert deployer.deploy(one, by="ops-stand-in").did == "deployed" and says(deployer) == f"one {one}"


def test_two_steps_at_once_on_one_machine_are_refused_and_each_needs_a_name(deployer, repo):
    one = stand_in_commit(repo, "one")
    held = deployer._locked()
    with pytest.raises(Refused, match="another deploy or rollback"):
        Deployer(deployer.s).deploy(one, by="ops-stand-in")
    held.close()
    for step in (lambda: deployer.deploy(one, by=" "), lambda: deployer.rollback(by=""), lambda: deployer.stop(by="")):
        with pytest.raises(Refused, match="say who"):
            step()
    deployer.s.command = []
    with pytest.raises(Refused, match="HARNESS_SERVICE_CMD is not set"):
        deployer.deploy(one, by="ops-stand-in")


# --- settings and the command


def test_settings_come_from_the_environment_and_are_listed_for_ops_env():
    made = Settings.from_env({"HARNESS_SERVICE_CMD": "uv run python -m stand_in --flag 'two words'", "HARNESS_SERVICE_PORT": "9100", "HARNESS_SERVICE_WAIT": "12.5", "HARNESS_DEPLOY_DIR": "/tmp/x"})
    assert (made.command, made.port, made.trial_port, made.wait, made.dir) == (["uv", "run", "python", "-m", "stand_in", "--flag", "two words"], 9100, 9101, 12.5, Path("/tmp/x"))
    assert Settings.from_env({}).command == [] and Settings.from_env({}).line == "origin/main"
    with pytest.raises(ValueError, match="cannot be read"):
        Settings.from_env({"HARNESS_SERVICE_PORT": "eighty"})
    with pytest.raises(ValueError, match="must differ"):
        Settings.from_env({"HARNESS_SERVICE_PORT": "9100", "HARNESS_SERVICE_TRIAL_PORT": "9100"})
    assert set(deploy_module.NAMES) <= set(env.PLAIN_NAMES)
    assert all(name in (ROOT / ".env.example").read_text() for name in deploy_module.NAMES)


@pytest.mark.parametrize("step", [["deploy", "--by", "a-script"], ["rollback", "--by", "a-script"], ["stop", "--by", "a-script"]])
def test_the_command_refuses_a_deploy_a_rollback_and_a_stop_from_a_script(tmp_path, step):
    environment = {**os.environ, "HARNESS_DEPLOY_DIR": str(tmp_path / "deploy"), "HARNESS_SERVICE_CMD": "true"}
    done = subprocess.run([sys.executable, "-m", "ops.deploy", *step], cwd=ROOT, env=environment, capture_output=True, text=True)
    assert done.returncode == 1 and "a person in their own terminal" in done.stdout and not (tmp_path / "deploy").exists()


def test_the_command_shows_the_status_to_anyone_and_explains_itself_when_misused(tmp_path):
    environment = {**os.environ, "HARNESS_DEPLOY_DIR": str(tmp_path / "deploy")}
    shown = subprocess.run([sys.executable, "-m", "ops.deploy"], cwd=ROOT, env=environment, capture_output=True, text=True)
    assert shown.returncode == 0 and "live: None" in shown.stdout and "rollback_goes_to: None" in shown.stdout
    for wrong in (["deploy"], ["rollback", "--by"], ["deploy", "a", "b", "--by", "x"], ["restart", "--by", "x"]):
        assert subprocess.run([sys.executable, "-m", "ops.deploy", *wrong], cwd=ROOT, env=environment, capture_output=True, text=True).returncode == 2


def test_the_drill_runs_the_whole_sequence_on_a_stand_in(capsys):
    assert deploy_module.drill(rounds=1) == 0
    out = capsys.readouterr().out
    assert "refused 1 of 1 times, the live one kept answering" in out and "rollback  x1" in out
