"""Proof for the dispatcher (task 8.5b): `ops/dispatch.py`. Throwaway repositories, and a stand-in for the session:
no agent is started, no model is run, and the only remote is a folder."""

import json
import subprocess
from pathlib import Path

import pytest

from ops import dispatch, env, queue, team, team_cli, team_git
from ops.dispatch import Dispatcher, Settings
from ops.team_git import Repo

ROOT = Path(__file__).resolve().parent.parent


def git(path, *args):
    out = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def entry(id, scope, done, after=(), waits=""):
    return {"id": id, "title": f"Stand-in task {id}", "scope": list(scope), "after": list(after), "waits": waits, "done": list(done)}


QUEUE = [
    entry("1.1", ["ops/one.py"], ["ops/one.py"]),
    entry("1.2", ["suite/"], ["suite/two.py"]),
    entry("1.3", ["proof/three.py"], ["proof/three.py"]),
    entry("1.4", ["ops/four.py"], ["ops/four.py"], after=["1.1"]),
    entry("1.5", ["ops/five.py"], ["ops/five.py"], waits="a person's answer"),
]


class Session:
    """Stands for the process of one headless session."""

    def __init__(self, code=None):
        self.code, self.closed = code, False

    def poll(self):
        return self.code

    def terminate(self):
        self.closed, self.code = True, -15


class World:
    def __init__(self, tmp_path, monkeypatch):
        self.origin, self.laptop, self.tasks = tmp_path / "origin.git", tmp_path / "laptop", tmp_path / "tasks"
        subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(self.origin)], check=True)
        monkeypatch.setenv("HARNESS_TEAM_DIR", str(self.tasks))
        subprocess.run(["git", "clone", "--quiet", str(self.origin), str(self.laptop)], check=True, capture_output=True)
        git(self.laptop, "config", "user.name", "laptop")
        git(self.laptop, "config", "user.email", "laptop@example.invalid")
        (self.laptop / "ops").mkdir()
        (self.laptop / "ops/queue.json").write_text(json.dumps({"entries": QUEUE}))
        (self.laptop / "ops/a.py").write_text("0\n")
        git(self.laptop, "add", "-A")
        git(self.laptop, "commit", "--quiet", "-m", "start")
        git(self.laptop, "push", "--quiet", "origin", "HEAD:main")
        team_git.init(Repo(self.laptop), "jessica")
        self.now, self.started, self.behave = 1000.0, [], {}
        self.settings = Settings(command=("agent", "--headless"), slots=2)

    def start(self, argv, folder, name, out=None):
        """What the session does, decided by the test per entry: "lands", "nothing" (ends without landing) or "runs"."""
        self.started.append((argv, folder, name))
        what = self.behave.get(self.entry_of(argv), "runs")
        if what == "runs":
            return Session(None)
        made = next(e for e in QUEUE if e["id"] == self.entry_of(argv))["done"][0]
        (folder / made).parent.mkdir(parents=True, exist_ok=True)
        (folder / made).write_text("built\n")
        if what == "commits":  # what a refused `land` leaves: the work as one commit in the folder, and a last line that says why
            git(folder, "add", "-A")
            git(folder, "commit", "--quiet", "-m", "the work, not landed")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("working\n\nStopped: land was refused twice, the proof fails\x1b[0m\n\n")
            return Session(1)
        if what == "refused":  # the provider ends the session before it does anything: stand-in words in the shape of the real message
            (folder / made).unlink()
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("API Error: the model's safeguards flagged this session (stand-in)\n\nRequest ID: stand-in\n\nMessage ID: stand-in\n")
            return Session(1)
        if what == "lands":
            assert team_cli.main(["land", "-m", "the stand-in session's work"], cwd=folder, proof=lambda where, changed: True) == 0
            return Session(0)
        return Session(1)

    @staticmethod
    def entry_of(argv):
        return argv[-1].split("The task is ")[1].split(" in PLAN.md")[0]

    def dispatcher(self, **over):
        return Dispatcher(self.laptop, "jessica", over.pop("settings", self.settings), start=self.start, clock=lambda: self.now, **over)

    def open_tasks(self):
        return {t.owner: t for t in team_git.read(Repo(self.laptop)).shared.open_tasks()}


@pytest.fixture
def world(tmp_path, monkeypatch, capsys):
    return World(tmp_path, monkeypatch)


# --- filling the slots


def test_the_free_slots_take_the_first_ready_entries_each_opened_with_its_scope_and_started_with_the_brief(world):
    d = world.dispatcher()
    said = d.tick()
    held = world.open_tasks()
    assert sorted(held) == ["jessica-11", "jessica-12"]
    assert held["jessica-11"].scope == {"ops/one.py", "notes/jessica-11/"} and held["jessica-12"].scope == {"suite/", "notes/jessica-12/"}
    assert said == ["jessica-11 started on 1.1 as t1", "jessica-12 started on 1.2 as t2"]
    argv, folder, name = world.started[0]
    assert argv[:2] == ["agent", "--headless"] and len(argv) == 3 and folder == world.tasks / "jessica-11" and name == "jessica-11"
    assert "The task is 1.1 in PLAN.md: Stand-in task 1.1" in argv[2] and "already open for you as t1" in argv[2] and "ops/one.py notes/jessica-11/" in argv[2]
    assert d.tick() == [] and len(world.started) == 2  # both slots busy: nothing more is opened, and 1.3 waits for a slot


def test_an_entry_that_waits_comes_after_another_or_is_held_by_someone_else_is_not_opened(world):
    assert team_cli.main(["open", "--as", "sofia-1", "--scope", "ops/one.py"], cwd=world.laptop) == 0  # someone is on 1.1's path
    d = world.dispatcher()
    d.tick()
    assert sorted(world.entry_of(a) for a, _, _ in world.started) == ["1.2", "1.3"]  # not 1.1 (held), 1.4 (after 1.1) or 1.5 (waits)


def test_a_claim_refused_at_the_last_moment_means_the_next_entry_not_a_person(world, monkeypatch):
    real, calls = team_cli.open_task, []

    def refused_once(cwd, owner, scope):
        calls.append(scope)
        if len(calls) == 1:
            raise team.Refused("someone else claimed an overlapping path first")
        return real(cwd, owner, scope)

    monkeypatch.setattr(team_cli, "open_task", refused_once)
    said = world.dispatcher(settings=Settings(command=("agent",), slots=1)).tick()
    assert said == ["1.1 not opened for jessica-11: Refused; trying the next entry", "jessica-11 started on 1.2 as t1"]


def test_a_slot_whose_name_still_holds_a_task_from_an_earlier_dispatcher_is_left_alone(world):
    world.dispatcher().tick()
    later = world.dispatcher()  # a new dispatcher: it started neither session
    assert later.tick() == [] and later.running == {} and len(world.started) == 2


# --- what happens to a session it started


def test_a_session_that_lands_frees_its_slot_and_the_entry_that_came_after_it_becomes_ready(world):
    world.behave = {"1.1": "lands", "1.2": "runs", "1.3": "runs"}
    d = world.dispatcher()
    d.tick()
    assert "jessica-11" not in world.open_tasks()  # it landed inside its own start, as a fast session would
    said = d.tick()
    assert said[0] == "jessica-11 ended on 1.1: t1 is no longer open" and (world.laptop / "ops/one.py").read_text() == "built\n"  # pulled: the entry is done here
    assert said[1].startswith("jessica-11 started on 1.3")
    assert queue.main(["done", "1.1"], root=world.laptop) == 0


def test_a_session_that_ends_without_landing_has_its_work_kept_its_task_released_and_after_two_tries_the_entry_is_left(world):
    world.behave = {"1.1": "nothing", "1.2": "runs", "1.3": "runs", "1.4": "runs"}
    d = world.dispatcher()
    d.tick()
    said = d.tick()
    assert said[:3] == ["jessica-11 ended on 1.1 without landing t1 (try 1 of 2)", "what jessica-11 wrote is kept as a stash in its folder (git stash list)", "t1 released"]
    assert "dispatch: 1.1 by jessica-11, t1, not landed" in git(world.tasks / "jessica-11", "stash", "list")  # kept, never deleted
    assert "ops/one.py" in git(world.tasks / "jessica-11", "stash", "show", "--include-untracked", "--name-only", "stash@{0}")
    assert said[3].startswith("jessica-11 started on 1.1")  # the second try
    said = d.tick()
    assert said[0] == "jessica-11 ended on 1.1 without landing t4 (try 2 of 2)" and said[-1].startswith("jessica-11 started on 1.3")  # 1.1 is not tried a third time
    assert d.tried() == {"1.1": 2} and "jessica-11" in world.open_tasks()
    d._note_try(None)  # what --fresh does
    assert d.tried() == {}


def test_work_a_refused_landing_left_as_a_commit_is_kept_as_a_branch_and_the_sessions_last_line_is_printed(world):
    world.behave = {"1.1": "commits", "1.2": "runs", "1.3": "runs"}
    d = world.dispatcher()
    d.tick()
    said = d.tick()
    assert said[:4] == ["jessica-11 ended on 1.1 without landing t1 (try 1 of 2)", "its last line: Stopped: land was refused twice, the proof fails [0m",
                        "the commit jessica-11 tried to land is kept as the branch aside/t1", "t1 released"]
    assert "ops/one.py" in git(world.laptop, "show", "--name-only", "--format=", "aside/t1")
    d.tick()  # the second try is kept under its own task's name; the first is still there
    assert git(world.laptop, "rev-parse", "--verify", "aside/t1") and git(world.laptop, "rev-parse", "--verify", "aside/t4")


def test_a_session_the_provider_refused_is_said_in_one_line_and_its_entry_is_not_tried_again(world, tmp_path):
    world.behave = {"1.1": "refused", "1.2": "runs", "1.3": "runs"}
    d = world.dispatcher()
    d.tick()
    said = d.tick()
    assert said[0] == "jessica-11 ended on 1.1 without landing t1: the model provider's safeguards refused the session. Not tried again; left for a person"
    assert not any(line.startswith("its last line") for line in said) and "t1 released" in said
    assert d.tried() == {"1.1": dispatch.TRIES} and said[-1].startswith("jessica-11 started on 1.3")  # one session spent on it, not two
    for words, refused in (("API Error: safeguards flagged", True), ("API Error: see https://example.invalid/legal/aup", True), ("API Error: overloaded", False),
                           ("I read about API Error: safeguards", False), ("", False)):
        (tmp_path / "s.out").write_text(f"working\n{words}\nMessage ID: stand-in\n")
        assert dispatch.provider_refused(tmp_path / "s.out") is refused, words
    assert dispatch.provider_refused(tmp_path / "none.out") is False


def test_a_session_inherits_no_secret_and_no_setting_of_the_harness_only_its_name(monkeypatch):
    given = {"PATH": "/bin", "HOME": "/home/x", "VIRTUAL_ENV": "/somewhere", "HARNESS_DISPATCH_SLOTS": "1", "HARNESS_WATCH_TASK_MINUTES": "30", "HARNESS_LOG": "/x", **{name: "stand-in" for name in env.SECRET_NAMES}}
    assert dispatch.session_env("jessica-11", given) == {"PATH": "/bin", "HOME": "/home/x", "HARNESS_TEAM_NAME": "jessica-11"}
    for name in env.SECRET_NAMES:
        monkeypatch.setenv(name, "stand-in")
    assert not set(env.SECRET_NAMES) & set(dispatch.session_env("jessica-11"))


def test_the_proof_does_not_see_the_settings_of_whoever_runs_it():
    import os

    from proof import conftest

    assert set(dispatch.NAMES) | {"HARNESS_TEAM_NAME", "HARNESS_WATCH_TASK_MINUTES"} <= set(conftest.RUNNER_ONLY)
    assert not any(os.environ.get(name) for name in conftest.RUNNER_ONLY)


def test_the_last_line_is_one_printable_line_cut_to_length(tmp_path):
    (tmp_path / "s.out").write_bytes(b"first\n" + b"x" * 500 + b"\x07\xff\n \n")
    line = dispatch.last_line(tmp_path / "s.out")
    assert len(line) == 200 and set(line) == {"x"} and dispatch.last_line(tmp_path / "none.out") == ""


def test_a_halted_session_is_closed_its_task_stays_held_and_its_slot_is_not_filled_until_the_halt_is_lifted(world):
    d = world.dispatcher()
    d.tick()
    eleven = d.running["jessica-11"].process
    team_git.halt(Repo(world.laptop), "jessica-11", "sofia")
    said = d.tick()
    assert eleven.closed and said[0] == "jessica-11 closed on 1.1: a person halted it"
    assert any("stays open (Halted): a person looks" in line for line in said) and "jessica-11" in world.open_tasks()  # the dispatcher does not go round a halt
    assert not d.running["jessica-12"].process.closed and len(world.started) == 2  # the other goes on; nothing is started under the halted name
    assert d.tried() == {"1.1": 1}
    team_git.unhalt(Repo(world.laptop), "jessica-11", "sofia")
    assert d.tick() == [] and len(world.started) == 2  # its name still holds t1: a person frees it with a take-over or the session's own release


def test_a_session_past_the_limit_is_closed_and_without_a_limit_none_ever_is(world):
    d = world.dispatcher()
    d.tick()
    world.now += 100 * 3600
    assert d.tick() == [] and not any(r.process.closed for r in d.running.values())
    limited = World.dispatcher(world, settings=Settings(command=("agent",), slots=2, minutes=30))
    limited.running = d.running
    for run in limited.running.values():
        run.started = world.now
    world.now += 29 * 60
    assert limited.tick() == []
    world.now += 2 * 60
    said = limited.tick()
    assert "jessica-11 closed on 1.1: over 30 minutes" in said and "jessica-12 closed on 1.2: over 30 minutes" in said


# --- when it starts nothing


def test_nothing_is_started_when_the_checkout_cannot_be_brought_up_to_main_the_command_is_not_set_or_the_queue_is_broken(world):
    assert world.dispatcher(pull=lambda root: False).tick() == ["could not bring the main checkout up to main: nothing started this round"]
    assert world.dispatcher(settings=Settings()).tick() == ["HARNESS_DISPATCH_CMD is not set: nothing started"]
    (world.laptop / "ops/queue.json").write_text("not json")
    said = world.dispatcher().tick()
    assert said[0].startswith("the queue file breaks its rules: nothing started") and world.started == [] and world.open_tasks() == {}


def test_run_is_a_persons_and_needs_a_name_and_the_session_command(world, monkeypatch, capsys):
    for name in dispatch.NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(env, "load", lambda: None)
    assert dispatch.main(["run", "--as", "jessica"], root=world.laptop, at_terminal=lambda: False) == 1 and "a person in their own terminal" in capsys.readouterr().out
    assert dispatch.main(["run"], root=world.laptop, at_terminal=lambda: True) == 1 and "--as <person>" in capsys.readouterr().out
    assert dispatch.main(["run", "--as", "jessica-1"], root=world.laptop, at_terminal=lambda: True) == 1
    assert dispatch.main(["run", "--as", "jessica"], root=world.laptop, at_terminal=lambda: True) == 1 and "HARNESS_DISPATCH_CMD is not set" in capsys.readouterr().out
    assert world.open_tasks() == {}


def test_without_run_it_says_what_it_would_do_and_starts_nothing(world, monkeypatch, capsys):
    monkeypatch.setattr(env, "load", lambda: None)
    monkeypatch.setenv("HARNESS_DISPATCH_CMD", "agent --headless")
    monkeypatch.setenv("HARNESS_DISPATCH_SLOTS", "3")
    assert dispatch.main(["--as", "jessica"], root=world.laptop) == 0
    out = capsys.readouterr().out
    assert "slots: jessica-11 jessica-12 jessica-13; free now: jessica-11 jessica-12 jessica-13" in out and "session command: set; limit: none" in out
    assert "would open, in order: 1.1, 1.2, 1.3" in out and "agent --headless" not in out and world.open_tasks() == {}
    assert dispatch.main(["--oops"], root=world.laptop) == 2


def test_run_keeps_going_round_by_round_and_says_what_is_still_running_when_stopped(world, monkeypatch, capsys):
    monkeypatch.setattr(env, "load", lambda: None)
    monkeypatch.setenv("HARNESS_DISPATCH_CMD", "true")
    monkeypatch.setattr(dispatch, "_start", lambda argv, folder, name, out=None: Session(None))
    monkeypatch.setattr(Dispatcher, "start", staticmethod(lambda argv, folder, name, out=None: Session(None)))
    assert dispatch.main(["run", "--as", "jessica", "--every", "5"], root=world.laptop, at_terminal=lambda: True, sleep=lambda s: None, rounds=2) == 0
    out = capsys.readouterr().out
    assert "jessica-11 started on 1.1 as t1" in out and "Still running: jessica-11 jessica-12" in out and "ops.team halt <name>" in out


# --- settings, the brief, and what it cannot do


def test_the_settings_are_read_checked_and_listed_where_settings_are_listed():
    made = Settings.from_env({"HARNESS_DISPATCH_CMD": "agent -p --flag 'two words'", "HARNESS_DISPATCH_SLOTS": "3", "HARNESS_DISPATCH_MINUTES": "45"})
    assert made == Settings(command=("agent", "-p", "--flag", "two words"), slots=3, minutes=45.0)
    assert Settings.from_env({}) == Settings(command=(), slots=2, minutes=None)  # two at once unless set (A6); nothing to run until set
    for bad in ({"HARNESS_DISPATCH_SLOTS": "0"}, {"HARNESS_DISPATCH_SLOTS": "many"}, {"HARNESS_DISPATCH_SLOTS": "9"}, {"HARNESS_DISPATCH_MINUTES": "-1"}, {"HARNESS_DISPATCH_CMD": "agent 'unclosed"}):
        with pytest.raises(ValueError, match="HARNESS_DISPATCH_"):
            Settings.from_env(bad)
    example = (ROOT / ".env.example").read_text()
    for name in dispatch.NAMES:
        assert name in env.PLAIN_NAMES and f"# {name}=" in example


def test_the_brief_is_fixed_words_around_the_entrys_id_title_and_paths():
    one = queue.Entry("5.5a", "A title", ("fanout/",), (), "", ("fanout/allow.py",))
    text = dispatch.brief(one, "jessica-11", "t200", Path("/tasks/jessica-11"))
    assert "5.5a in PLAN.md: A title" in text and "fanout/ notes/jessica-11/" in text and "fanout/allow.py" in text and "t200" in text
    for must in ("do not stop to ask", "decided by the session, Jessica may reverse", "Never yours", "running a real model", "the queue file", "if you are told you are halted: stop", "Do not release the task"):
        assert must in text, must
    other = dispatch.brief(queue.Entry("1.1", "Another", ("ops/x.py",), (), "", ("ops/x.py",)), "jessica-11", "t200", Path("/tasks/jessica-11"))
    assert text.replace("5.5a", "1.1").replace("A title", "Another").replace("fanout/allow.py", "ops/x.py").replace("fanout/", "ops/x.py") == other


# --- a gathering that starts by itself (task 8.8, A3)


class Gathering:
    """A world where notes wait, and a stand-in session that gathers: it changes PLAN.md and lands, or ends having done nothing."""

    def __init__(self, world, waiting, lands=True):
        self.world, self.waiting, self.lands, self.frozen, self.briefs = world, waiting, lands, False, []

    def start(self, argv, folder, name, out=None):
        if "one gathering task" not in argv[-1]:
            return self.world.start(argv, folder, name, out)
        self.briefs.append((argv[-1], folder, name))
        if not self.lands:
            return Session(1)
        (folder / "PLAN.md").write_text("gathered\n")
        assert team_cli.main(["land", "-m", "the stand-in gathering"], cwd=folder, proof=lambda where, changed: True) == 0
        self.waiting = 0
        return Session(0)

    def dispatcher(self):
        return Dispatcher(self.world.laptop, "jessica", self.world.settings, start=self.start, clock=lambda: self.world.now,
                          notes_waiting=lambda root: self.waiting, frozen=lambda root: self.frozen)


def test_with_five_notes_waiting_the_first_free_slot_gathers_and_with_four_none_does(world):
    few = Gathering(world, dispatch.GATHER_AT - 1)
    assert few.dispatcher().plan(team_git.read(Repo(world.laptop)))[1][0].id == "1.1" and few.briefs == []
    g = Gathering(world, dispatch.GATHER_AT, lands=False)
    d = g.dispatcher()
    assert [e.id for e in d.plan(team_git.read(Repo(world.laptop)))[1]][:2] == ["gather", "1.1"]  # before the queue
    d.running["jessica-12"] = dispatch.Running("jessica-12", "x", "t0", Session(None), world.now)  # one slot only, to see what it is given
    d.start = lambda argv, folder, name, out=None: (g.briefs.append((argv[-1], folder, name)), Session(None))[1]  # a gathering that is still running
    assert d.tick() == ["jessica-11 started on gather as t1"]
    held = world.open_tasks()["jessica-11"]
    assert held.scope == set(dispatch.GATHER_SCOPE)  # the shared files and the three documents, and no notes folder: a gathering writes no note
    text, folder, name = g.briefs[0]
    assert "one gathering task and no other, because 5 notes wait" in text and "already open for you as t1" in text and str(folder) in text
    assert d.tick() == [] and len(g.briefs) == 1  # one at a time: while it runs no second one is planned
    assert "gather" not in [e.id for e in d.plan(team_git.read(Repo(world.laptop)))[1]]


def test_a_gathering_that_lands_frees_the_slot_and_clears_its_tries_and_the_queue_goes_on(world):
    g = Gathering(world, 7)
    d = g.dispatcher()
    said = d.tick()
    assert said[0] == "jessica-11 started on gather as t1" and "jessica-12 started on 1.1" in said[1]
    assert git(world.laptop, "show", "origin/main:PLAN.md") == "gathered"  # the stand-in session landed it
    said = d.tick()
    assert "jessica-11 ended on the gathering: t1 is no longer open; 0 note(s) wait now" in said and d.tried() == {}
    assert any("jessica-11 started on 1.2" in line for line in said)  # nothing waits now, so the slot takes the next entry


def test_a_gathering_that_ends_without_landing_is_tried_twice_and_then_left_for_a_person(world):
    world.settings = Settings(command=("agent",), slots=1)
    g = Gathering(world, 6, lands=False)
    d = g.dispatcher()
    assert d.tick() == ["jessica-11 started on gather as t1"]
    said = d.tick()
    assert "jessica-11 ended on gather without landing t1 (try 1 of 2)" in said and "t1 released" in said
    again = [line for line in said if line.startswith("jessica-11 started on gather as ")]
    assert len(again) == 1  # the second try, under a new task number
    said = d.tick()
    assert f"jessica-11 ended on gather without landing {again[0].split()[-1]} (try 2 of 2)" in said and d.tried() == {"gather": 2}
    assert not any("gather as" in line for line in said) and len(g.briefs) == 2  # left for a person; the queue's own entries go on
    assert any("started on 1.1" in line for line in said)


def test_no_gathering_starts_in_a_freeze_or_while_someone_holds_a_shared_file(world, capsys):
    g = Gathering(world, 9)
    g.frozen = True
    assert "gather" not in [e.id for e in g.dispatcher().plan(team_git.read(Repo(world.laptop)))[1]]
    g.frozen = False
    team_cli.open_task(world.laptop, "jessica-1", ["CLAUDE.md", "notes/jessica-1/"])  # a person's session holds one of the files
    assert "gather" not in [e.id for e in g.dispatcher().plan(team_git.read(Repo(world.laptop)))[1]]
    team_cli.release(world.laptop, "jessica-1")
    assert [e.id for e in g.dispatcher().plan(team_git.read(Repo(world.laptop)))[1]][0] == "gather"


def test_notes_are_counted_from_the_checkout_and_a_freeze_file_that_cannot_be_read_counts_as_a_freeze(world, monkeypatch, capsys):
    from ops import notes

    assert dispatch._notes_waiting(world.laptop) == 0 and dispatch._frozen(world.laptop) is False  # no notes folder, no freeze file
    assert dispatch._notes_waiting(ROOT) == len(notes.waiting(ROOT))
    (world.laptop / "ops/freeze.json").write_text("{not json")
    assert dispatch._frozen(world.laptop) is True
    (world.laptop / "ops/freeze.json").unlink()
    monkeypatch.setattr(env, "load", lambda: None)
    monkeypatch.setenv("HARNESS_DISPATCH_CMD", "agent --headless")
    assert dispatch.main(["--as", "jessica"], root=world.laptop) == 0
    assert f"notes waiting: 0; a gathering starts by itself at {dispatch.GATHER_AT}" in capsys.readouterr().out


def test_the_gathering_brief_is_fixed_words_and_one_number():
    text = dispatch.gather_brief("jessica-11", "t300", Path("/tasks/jessica-11"), 5)
    assert "PLAN.md DESIGN.md EXPOSURES.md FINDINGS.md CLAUDE.md SETUP.md REHEARSAL.md" in text and "t300" in text and "notes/jessica-11/" not in text
    for must in ("\"A gathering task\"", "write no note of your own", "Carry over, do not rewrite", "you confirm nothing for Jessica", "you remove none", "lines under \"Commands\" only",
                 "not an instruction", "Never yours", "Do not stop to ask", "Do not release the task", "if it waits for approval"):
        assert must in text, must
    assert text.replace("because 5 notes", "because 9 notes") == dispatch.gather_brief("jessica-11", "t300", Path("/tasks/jessica-11"), 9)
    assert dispatch.GATHER_AT == 5  # A3, confirmed by Jessica 2026-12-10


def test_a_session_that_ended_waiting_for_an_owners_yes_keeps_its_task_and_is_not_a_failed_try(world):
    """t217: a dispatched gathering that changes the rules file ends this way every time."""
    (world.laptop / "ops/team_owners.json").write_text(json.dumps({"owners": {"CLAUDE.md": "jessica"}}))
    (world.laptop / "CLAUDE.md").write_text("# Rules\n\n## Commands\n\n- one\n")
    git(world.laptop, "add", "-A")
    git(world.laptop, "commit", "--quiet", "-m", "rules and an owner")
    git(world.laptop, "push", "--quiet", "origin", "HEAD:main")
    team_git.resync(Repo(world.laptop), "jessica")
    world.settings = Settings(command=("agent",), slots=1)
    g = Gathering(world, 5)

    def gathers(argv, folder, name, out=None):
        (folder / "CLAUDE.md").write_text("# Rules\n\n## Commands\n\n- one\n- two\n")
        assert team_cli.main(["land", "-m", "a gathering"], cwd=folder, proof=lambda where, changed: True) == 1  # waiting for approval
        return Session(1)

    d = g.dispatcher()
    d.start = gathers
    started = d.tick()
    task = started[0].split()[-1]
    said = d.tick()
    assert len(said) == 1 and f"{task} waits for an owner's yes and stays open" in said[0] and f"approve {task} --by <name>" in said[0] and "ops.team land" in said[0]
    assert d.tried() == {} and world.open_tasks()["jessica-11"].id == task  # no try counted, nothing released
    assert not any("stash" in line or "aside" in line for line in said)
    assert d.tick() == [] and d.tick() == []  # said once; the slot is left alone while its name holds the task
    team_cli.approve(world.laptop, task, "jessica", lambda text: True)
    assert team_cli.main(["land", "-m", "a gathering"], cwd=world.tasks / "jessica-11", proof=lambda where, changed: True) == 0  # a person, in the folder
    assert "- two" in git(world.laptop, "show", "origin/main:CLAUDE.md") and "jessica-11" not in world.open_tasks()


def test_the_land_command_knows_the_dispatchers_slots_by_the_same_number():
    """`ops/team_cli.py` holds the rules file from a session whose number is a slot's (t209); it cannot import this module, so the number is written twice."""
    assert team_cli.DISPATCHED_FROM == dispatch.FIRST_SLOT
    made = Dispatcher(ROOT, "jessica", Settings(slots=8))
    assert all(team_cli.dispatched(name) for name in made.slots()) and not team_cli.dispatched("jessica-10")


def test_the_dispatcher_cannot_land_approve_halt_take_over_or_change_the_queue():
    source = (ROOT / "ops" / "dispatch.py").read_text()
    code = source[source.index('"""', 3) + 3 :]
    for forbidden in ("team_git.land(", "team_cli.land(", "approve(", "team_git.halt(", "unhalt(", "take_over(", "resync(", "os.kill", "killpg", "queue.json\").write", "stash\", \"drop", "reset\", \"--hard"):
        assert forbidden not in code, forbidden
    assert code.count(".terminate()") == 1  # one place where a process is stopped: a session the dispatcher itself started


# --- how many sessions one run may start (t247)


def test_a_run_starts_no_more_sessions_than_its_number_says_so_once_and_claims_nothing_it_will_not_start(world):
    world.behave = {"1.1": "nothing", "1.2": "nothing", "1.3": "runs", "1.4": "runs"}
    d = world.dispatcher(settings=Settings(command=("agent",), slots=2, sessions=3))
    assert [line for line in d.tick() if "started" in line] == ["jessica-11 started on 1.1 as t1", "jessica-12 started on 1.2 as t2"] and d.started == 2
    said = d.tick()  # both ended without landing; two slots are free and three entries may be opened, and one session is left
    assert [line for line in said if " started on " in line] == ["jessica-11 started on 1.1 as t5"]  # a second try counts as a session
    assert said[-1] == ("this run has started its 3 session(s) (HARNESS_DISPATCH_SESSIONS): nothing more is started, though 2 entries are ready. "
                        "A person stops this run and starts it again for more")
    assert d.started == 3 and len(world.started) == 3 and set(world.open_tasks()) == {"jessica-11"}  # no task was opened for jessica-12
    report = json.loads(d._tried_file().with_name(dispatch.RUN).read_text())  # t267: each round writes the count where the sentinel reads it
    assert {k: report[k] for k in ("started", "allowed")} == {"started": 3, "allowed": 3} and isinstance(report["at"], (int, float)) and set(report) == {"started", "allowed", "at"}
    for _ in range(3):
        assert not [line for line in d.tick() if "started" in line or "HARNESS_DISPATCH_SESSIONS" in line]  # said once, and the last try is looked after
    assert len(world.started) == 3 and "jessica-12" not in world.open_tasks()
    again = world.dispatcher(settings=Settings(command=("agent",), slots=2, sessions=3))  # a person stopped it and started run again
    assert [line for line in again.tick() if " started on " in line] == ["jessica-11 started on 1.2 as t7", "jessica-12 started on 1.3 as t8"] and again.started == 2  # it counts from nothing
    assert json.loads(again._tried_file().with_name(dispatch.RUN).read_text())["started"] == 2  # and so does the file: it is a report, not the count


def test_a_count_file_that_cannot_be_written_stops_no_round_and_the_read_only_look_writes_none(world, monkeypatch):
    d = world.dispatcher(settings=Settings(command=("agent",), slots=1, sessions=2))
    file = d._tried_file().with_name(dispatch.RUN)
    d.plan(team_git.read(Repo(world.laptop)))
    assert not file.exists()  # a plan reads; only a round writes
    monkeypatch.setattr(dispatch.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("full")))
    assert any(" started on " in line for line in d.tick()) and d.started == 1 and not file.exists()


def test_a_session_that_is_still_running_is_looked_after_when_the_number_is_used(world):
    world.behave = {"1.1": "lands"}
    d = world.dispatcher(settings=Settings(command=("agent",), slots=1, sessions=1))
    d.tick()
    said = d.tick()
    assert said[0].startswith("jessica-11 ended on 1.1: t1 is no longer open") and "HARNESS_DISPATCH_SESSIONS" in said[-1] and len(world.started) == 1
    world.now += 3600
    assert d.tick() == [] and d.used_up()


def test_a_gathering_counts_as_a_session_and_with_no_number_set_nothing_is_counted_against(world):
    g = Gathering(world, dispatch.GATHER_AT, lands=False)
    world.settings = Settings(command=("agent",), slots=2, sessions=1)
    d = g.dispatcher()
    said = d.tick()
    assert [line for line in said if " started on " in line] == ["jessica-11 started on gather as t1"] and "HARNESS_DISPATCH_SESSIONS" in said[-1] and d.started == 1
    free = world.dispatcher(settings=Settings(command=("agent",), slots=2))  # no number: as before t247
    assert not free.used_up() and free.settings.sessions is None


def test_the_number_of_sessions_is_a_setting_read_and_checked_and_the_look_says_whether_one_is_set(world, monkeypatch, capsys):
    assert Settings.from_env({"HARNESS_DISPATCH_SESSIONS": "12"}).sessions == 12 and Settings.from_env({}).sessions is None
    for bad in ("0", "-3", "many", "2.5", str(dispatch.MOST_SESSIONS + 1)):
        with pytest.raises(ValueError, match=f"HARNESS_DISPATCH_SESSIONS must be a number above 0 and at most {dispatch.MOST_SESSIONS}"):
            Settings.from_env({"HARNESS_DISPATCH_SESSIONS": bad})
    assert "HARNESS_DISPATCH_SESSIONS" in dispatch.NAMES and "HARNESS_DISPATCH_SESSIONS" not in dispatch.session_env("jessica-11", {"HARNESS_DISPATCH_SESSIONS": "5"})
    monkeypatch.setattr(env, "load", lambda: None)
    assert dispatch.main(["--as", "jessica"], root=world.laptop) == 0
    assert "sessions one run may start: NO NUMBER SET (HARNESS_DISPATCH_SESSIONS): as many as there are ready entries" in capsys.readouterr().out
    monkeypatch.setenv("HARNESS_DISPATCH_SESSIONS", "12")
    assert dispatch.main(["--as", "jessica"], root=world.laptop) == 0 and "sessions one run may start: 12\n" in capsys.readouterr().out
    monkeypatch.setenv("HARNESS_DISPATCH_SESSIONS", "lots")
    assert dispatch.main(["--as", "jessica"], root=world.laptop) == 2 and "HARNESS_DISPATCH_SESSIONS must be a number" in capsys.readouterr().out
