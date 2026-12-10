"""Proof for the team rules carried by Git (task 4.8b): `ops/team_git.py`.

Everything runs in throwaway repositories: one bare repository standing in for GitHub and a
clone per agent. Where a test needs two senders to collide, one prepares its change, the other
sends first, and then the first sends: the remote must refuse it whole.
"""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from ops import team, team_git
from ops.team import Refused
from ops.team_git import Outside, Repo, Stale


pytestmark = pytest.mark.team


def git(path, *args, stdin=None):
    out = subprocess.run(["git", "-C", str(path), *args], input=stdin, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


@pytest.fixture
def world(tmp_path):
    """A remote with one commit on main, and a way to make clones of it."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(origin)], check=True)

    def clone(name: str) -> Repo:
        path = tmp_path / name
        subprocess.run(["git", "clone", "--quiet", str(origin), str(path)], check=True, capture_output=True)
        git(path, "config", "user.name", name)
        git(path, "config", "user.email", f"{name}@example.invalid")
        return Repo(path)

    seed = clone("seed")
    for name in ("ops/a.py", "proof/b.py"):
        (seed.path / name).parent.mkdir(exist_ok=True)
        (seed.path / name).write_text("0\n")
    git(seed.path, "add", "-A")
    git(seed.path, "commit", "--quiet", "-m", "start")
    git(seed.path, "push", "--quiet", "origin", "HEAD:main")
    return origin, clone


def work(repo: Repo, files: dict[str, str], on: str | None = None) -> str:
    """A commit with these files changed, directly on `on` (the remote's main by default). Returns its id."""
    git(repo.path, "fetch", "--quiet", "origin")
    git(repo.path, "checkout", "--quiet", "--detach", on or "origin/main")
    for name, text in files.items():
        (repo.path / name).parent.mkdir(exist_ok=True)
        (repo.path / name).write_text(text)
    git(repo.path, "add", "-A")
    git(repo.path, "commit", "--quiet", "-m", "work")
    return git(repo.path, "rev-parse", "HEAD")


def remote_main(origin) -> str:
    return git(origin, "rev-parse", "refs/heads/main")


def ledger(origin) -> dict:
    return json.loads(git(origin, "show", f"refs/heads/team:{team_git.FILE}"))


def green(commit):
    return True


@pytest.fixture
def pair(world):
    origin, clone = world
    ada, bob = clone("ada"), clone("bob")
    team_git.init(ada, "jessica")
    return origin, ada, bob


# --- starting


def test_nothing_works_before_a_person_starts_the_ledger_and_it_starts_once(world):
    origin, clone = world
    ada = clone("ada")
    with pytest.raises(Refused, match="no ledger"):
        team_git.claim(ada, "ada", {"ops/"})
    team_git.init(ada, "jessica")
    assert ledger(origin) == {"version": 0, "head": remote_main(origin), "positions": 0, "tasks": [], "outside": []}
    with pytest.raises(Refused, match="already exists"):
        team_git.init(clone("bob"), "bob")


# --- claims


def test_a_claim_is_seen_from_another_clone_and_an_overlapping_one_is_refused(pair):
    origin, ada, bob = pair
    first = team_git.claim(ada, "ada", {"ops/"})
    assert first.id == "t1" and team_git.read(bob).shared.open_tasks()[0].owner == "ada"
    with pytest.raises(Refused, match="overlaps"):
        team_git.claim(bob, "bob", {"ops/a.py"})
    assert team_git.claim(bob, "bob", {"proof/"}).id == "t2"
    assert [t["id"] for t in ledger(origin)["tasks"]] == ["t1", "t2"]


def test_two_claims_decided_on_the_same_state_cannot_both_be_sent(pair):
    """I1 in Git. Each checked a state in which the path was free; the remote takes one."""
    origin, ada, bob = pair
    hers, his = team_git.prepare_claim(ada, "ada", {"ops/"}), team_git.prepare_claim(bob, "bob", {"ops/a.py"})
    team_git.send(ada, hers)
    with pytest.raises(Stale):
        team_git.send(bob, his)
    assert [t["owner"] for t in ledger(origin)["tasks"]] == ["ada"]
    with pytest.raises(Refused, match="overlaps"):  # and when he looks again, the rule refuses him
        team_git.claim(bob, "bob", {"ops/a.py"})


def test_four_clones_racing_for_one_path_one_wins(world):
    origin, clone = world
    repos = [clone(f"agent{n}") for n in range(4)]
    team_git.init(repos[0], "jessica")

    def attempt(n):
        try:
            return team_git.claim(repos[n], f"agent{n}", {"ops/"}).id
        except Refused as refusal:
            return refusal

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(attempt, range(4)))
    assert sum(isinstance(r, str) for r in results) == 1
    assert len(team_git.read(repos[0]).shared.open_tasks()) == 1


def test_four_clones_racing_for_different_paths_all_win_with_ids_of_their_own(world):
    origin, clone = world
    repos = [clone(f"agent{n}") for n in range(4)]
    team_git.init(repos[0], "jessica")
    with ThreadPoolExecutor(4) as pool:
        ids = list(pool.map(lambda n: team_git.claim(repos[n], f"agent{n}", {f"area{n}/"}).id, range(4)))
    assert sorted(ids) == ["t1", "t2", "t3", "t4"] and ledger(origin)["version"] == 4


# --- landings


def test_a_landing_moves_main_and_the_ledger_together(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    commit = work(ada, {"ops/a.py": "1\n"})
    team_git.land(ada, task.id, "ada", commit, green)
    now = ledger(origin)
    assert remote_main(origin) == commit == now["head"] and now["positions"] == 1 and now["tasks"][0]["status"] == "landed"
    assert team_git.read(bob).shared.head == 1


def test_what_a_landing_is_refused_for_and_the_proof_is_only_run_when_the_rest_is_in_order(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    asked = []

    def proved(commit):
        asked.append(commit)
        return False

    start = remote_main(origin)
    outside = work(ada, {"ops/a.py": "1\n", "proof/b.py": "1\n"})
    with pytest.raises(Refused, match="outside the scope"):
        team_git.land(ada, task.id, "ada", outside, proved)
    inside = work(ada, {"ops/a.py": "1\n"})
    with pytest.raises(Refused, match="does not hold that commit"):
        team_git.land(bob, task.id, "bob", inside, proved)
    git(ada.path, "branch", "--force", "shown", inside)
    git(bob.path, "fetch", "--quiet", str(ada.path), "shown")
    with pytest.raises(Refused, match="belongs to ada"):
        team_git.land(bob, task.id, "bob", inside, proved)
    two = work(ada, {"ops/a.py": "2\n"}, on=inside)
    with pytest.raises(Refused, match="one commit on the head"):
        team_git.land(ada, task.id, "ada", two, proved)
    assert asked == []
    with pytest.raises(Refused, match="proof is red"):
        team_git.land(ada, task.id, "ada", inside, proved)
    assert asked == [inside] and remote_main(origin) == start and ledger(origin)["version"] == 1


def test_a_task_taken_over_while_its_landing_was_being_prepared_does_not_land(pair):
    """I5 in Git, and the reason for one atomic push: main alone could have moved forward here."""
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    start = remote_main(origin)
    plan = team_git.prepare_land(ada, task.id, "ada", work(ada, {"ops/a.py": "1\n"}), green)
    team_git.take_over(bob, task.id, "jessica")
    with pytest.raises(Stale):
        team_git.send(ada, plan)
    assert remote_main(origin) == start and ledger(origin)["tasks"][0]["status"] == "released"
    with pytest.raises(Refused, match="not open"):
        team_git.land(ada, task.id, "ada", plan.line_commit, green)


def test_two_landings_prepared_on_the_same_head_the_second_replays_and_both_changes_are_kept(pair):
    """I2 and I7 in Git: the second is not merged unproven; it is refused, replayed, proved and landed."""
    origin, ada, bob = pair
    hers, his = team_git.claim(ada, "ada", {"ops/"}), team_git.claim(bob, "bob", {"proof/"})
    a = team_git.prepare_land(ada, hers.id, "ada", work(ada, {"ops/a.py": "1\n"}), green)
    b = team_git.prepare_land(bob, his.id, "bob", work(bob, {"proof/b.py": "1\n"}), green)
    team_git.send(ada, a)
    with pytest.raises(Stale):
        team_git.send(bob, b)
    with pytest.raises(Refused, match="one commit on the head"):  # looking again is not enough: the work is on the old head
        team_git.land(bob, his.id, "bob", b.line_commit, green)
    replayed = work(bob, {"proof/b.py": "1\n"})  # the same change, on the new head
    team_git.land(bob, his.id, "bob", replayed, green)
    assert git(origin, "show", "main:ops/a.py") == "1" and git(origin, "show", "main:proof/b.py") == "1"
    assert ledger(origin)["positions"] == 2


# --- release


def test_a_released_scope_can_be_claimed_again(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    with pytest.raises(Refused, match="belongs to ada"):
        team_git.release(bob, task.id, "bob")
    team_git.release(ada, task.id, "ada")
    assert team_git.claim(bob, "bob", {"ops/"}).id == "t3"


# --- when something goes round the rules


def test_a_push_straight_to_main_stops_everything_until_a_person_records_it(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    stray = work(bob, {"proof/b.py": "9\n"})
    git(bob.path, "push", "--quiet", "origin", f"{stray}:main")
    for attempt in (lambda: team_git.read(ada), lambda: team_git.claim(ada, "ada", {"x/"}), lambda: team_git.release(ada, task.id, "ada")):
        with pytest.raises(Outside, match="without the rules"):
            attempt()
    with pytest.raises(Refused, match="who"):
        team_git.resync(ada, "")
    team_git.resync(ada, "jessica")
    now = ledger(origin)
    assert now["head"] == stray and now["positions"] == 1 and now["outside"] == [{"commit": stray, "by": "jessica", "version": 2, "commits": 1}]
    assert team_git.read(ada).shared.open_tasks()[0].id == task.id  # the open task is still open
    with pytest.raises(Refused, match="nothing to do"):
        team_git.resync(ada, "jessica")
    commit = work(ada, {"ops/a.py": "1\n"})
    team_git.land(ada, task.id, "ada", commit, green)
    assert ledger(origin)["outside"] == now["outside"]  # the record of it stays


def test_a_rewritten_line_is_not_mended_by_resync(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    team_git.land(ada, task.id, "ada", work(ada, {"ops/a.py": "1\n"}), green)
    git(bob.path, "fetch", "--quiet", "origin")
    git(bob.path, "push", "--quiet", "--force", "origin", "origin/main~1:main")  # I3 broken from outside
    with pytest.raises(Outside):
        team_git.read(ada)
    with pytest.raises(Refused, match="rewritten"):
        team_git.resync(ada, "jessica")


@pytest.mark.parametrize("text", ["not json", '{"version": "1"}', '{"version": 1, "head": "x", "positions": 0, "tasks": [{"id": "t1", "owner": "a", "scope": ["x"], "status": "mine"}]}'])
def test_a_ledger_that_cannot_be_read_refuses_everything(pair, text):
    origin, ada, bob = pair
    git(bob.path, "fetch", "--quiet", "origin")
    blob = git(bob.path, "hash-object", "-w", "--stdin", stdin=text)
    tree = git(bob.path, "mktree", stdin=f"100644 blob {blob}\t{team_git.FILE}\n")
    parent = git(origin, "rev-parse", "refs/heads/team")
    bad = git(bob.path, "commit-tree", tree, "-p", parent, "-m", "damage")
    git(bob.path, "push", "--quiet", "origin", f"{bad}:refs/heads/team")
    with pytest.raises(Refused, match="cannot be read"):
        team_git.claim(ada, "ada", {"ops/"})


def test_a_changed_file_mode_counts_as_a_change(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada", {"ops/"})
    git(ada.path, "fetch", "--quiet", "origin")
    git(ada.path, "checkout", "--quiet", "--detach", "origin/main")
    git(ada.path, "update-index", "--chmod=+x", "proof/b.py")
    git(ada.path, "commit", "--quiet", "-m", "mode")
    with pytest.raises(Refused, match="outside the scope"):
        team_git.land(ada, task.id, "ada", git(ada.path, "rev-parse", "HEAD"), green)


# --- the clone itself


def test_no_step_touches_the_folder_the_index_or_the_branch_of_the_clone(pair):
    origin, ada, bob = pair
    commit = work(ada, {"ops/a.py": "1\n"})
    (ada.path / "scratch.txt").write_text("mine\n")
    before = (git(ada.path, "status", "--porcelain"), git(ada.path, "rev-parse", "HEAD"), sorted(p.name for p in Path(ada.path).iterdir()))
    task = team_git.claim(ada, "ada", {"ops/"})
    team_git.land(ada, task.id, "ada", commit, green)
    other = team_git.claim(ada, "ada", {"proof/"})
    team_git.release(ada, other.id, "ada")
    after = (git(ada.path, "status", "--porcelain"), git(ada.path, "rev-parse", "HEAD"), sorted(p.name for p in Path(ada.path).iterdir()))
    assert before == after


def test_the_rules_asked_are_the_checked_ones():
    """This layer adds no rule of its own to a claim or a landing: it calls ops/team.py."""
    source = Path(team_git.__file__).read_text()
    for rule in ("team.claim(", "team.land(", "team.release(", "team.take_over(", "team.halt(", "team.unhalt("):
        assert source.count(rule) == 1, rule
    assert team.claim.__module__ == "ops.team"


# --- the login for calls to the remote


def test_calls_to_the_remote_ask_the_github_cli_for_the_login_before_the_keychain(monkeypatch, tmp_path):
    """Found on the first real use: the macOS keychain asked the person for a password on every call."""
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        usual = "osxkeychain\n" if command[:3] == ["git", "config", "--get-all"] else ""
        return subprocess.CompletedProcess(command, 0, stdout=usual, stderr="")

    monkeypatch.setattr(team_git.subprocess, "run", fake_run)
    monkeypatch.setattr(team_git.shutil, "which", lambda name: "/somewhere/gh")
    repo = Repo(tmp_path)
    for verb in ("ls-remote", "fetch", "push"):
        calls.clear()
        team_git._git(repo, verb, "origin")
        helpers = [word for word in calls[-1] if word.startswith("credential.helper=")]
        assert helpers == ["credential.helper=", "credential.helper=!gh auth git-credential", "credential.helper=osxkeychain"], verb
    calls.clear()
    team_git._git(repo, "rev-parse", "HEAD")
    assert not any("credential" in word for word in calls[-1])  # only calls that reach the remote
    monkeypatch.setattr(team_git.shutil, "which", lambda name: None)
    calls.clear()
    team_git._git(repo, "push", "origin")
    assert not any("credential" in word for word in calls[-1])  # without the CLI, Git's own settings stand


# --- owners and approvals


@pytest.fixture
def owned(world):
    """As `pair`, with an owners file on main: defence/ is jessica's, ops/ is sofia's, the owners file jessica's."""
    origin, clone = world
    seed = clone("owners-seed")
    (seed.path / "defence").mkdir()
    (seed.path / "defence/g.py").write_text("0\n")
    owners = {"owners": {"defence/": "jessica", "ops/": "sofia", team_git.OWNERS: "jessica"}}
    (seed.path / team_git.OWNERS).write_text(json.dumps(owners))
    git(seed.path, "add", "-A")
    git(seed.path, "commit", "--quiet", "-m", "owners")
    git(seed.path, "push", "--quiet", "origin", "HEAD:main")
    sofia, jessica = clone("sofia"), clone("jessica")
    team_git.init(sofia, "jessica")
    return origin, sofia, jessica


def test_a_change_to_another_persons_folder_waits_for_them_and_lands_once_they_approve_it(owned):
    origin, sofia, jessica = owned
    task = team_git.claim(sofia, "sofia-1", {"defence/", "ops/"})
    own = work(sofia, {"ops/a.py": "1\n"})
    theirs = work(sofia, {"defence/g.py": "1\n"})
    asked = []
    with pytest.raises(team.NeedsApproval) as waiting:
        team_git.land(sofia, task.id, "sofia-1", theirs, lambda c: asked.append(c) or True)
    assert waiting.value.people == ("jessica",) and asked == []
    with pytest.raises(Refused, match="published nothing"):
        team_git.published(jessica, task.id)
    team_git.publish(sofia, task.id, theirs)
    seen = team_git.published(jessica, task.id)
    assert seen == theirs
    with pytest.raises(Refused, match="owns none of what"):
        team_git.approve(jessica, task.id, "carlos", seen)
    with pytest.raises(Refused, match="own"):
        team_git.approve(jessica, task.id, "sofia", seen)
    team_git.approve(jessica, task.id, "jessica", seen)
    assert ledger(origin)["approvals"] == [{"task": task.id, "by": "jessica", "change": team_git.change_in(jessica, seen)[0]}]
    team_git.land(sofia, task.id, "sofia-1", theirs, green)
    assert remote_main(origin) == theirs and ledger(origin)["approvals"]  # the record of the yes stays
    assert own  # her own folder would have needed nobody: covered in proof/test_team.py


def test_work_changed_after_the_approval_needs_a_new_one_and_a_replay_does_not(owned):
    origin, sofia, jessica = owned
    task = team_git.claim(sofia, "sofia-1", {"defence/"})
    first = work(sofia, {"defence/g.py": "1\n"})
    team_git.publish(sofia, task.id, first)
    team_git.approve(jessica, task.id, "jessica", team_git.published(jessica, task.id))
    altered = work(sofia, {"defence/g.py": "something else\n"})
    with pytest.raises(team.NeedsApproval):
        team_git.land(sofia, task.id, "sofia-1", altered, green)
    other = team_git.claim(jessica, "jessica-1", {"proof/"})  # meanwhile the line moves, elsewhere
    team_git.land(jessica, other.id, "jessica-1", work(jessica, {"proof/b.py": "1\n"}), green)
    replayed = work(sofia, {"defence/g.py": "1\n"})  # the approved change again, on the new head
    team_git.land(sofia, task.id, "sofia-1", replayed, green)
    assert git(origin, "show", "main:defence/g.py") == "1"


def test_the_owners_are_read_from_the_head_so_a_task_cannot_remove_its_own_approver(owned):
    origin, sofia, jessica = owned
    task = team_git.claim(sofia, "sofia-1", {"defence/", team_git.OWNERS})
    commit = work(sofia, {"defence/g.py": "1\n", team_git.OWNERS: json.dumps({"owners": {}})})
    with pytest.raises(team.NeedsApproval) as waiting:
        team_git.land(sofia, task.id, "sofia-1", commit, green)
    assert waiting.value.people == ("jessica",)


def test_an_owners_file_that_cannot_be_read_refuses_everything(owned):
    origin, sofia, jessica = owned
    stray = work(jessica, {team_git.OWNERS: '{"owners": {"../x": "jessica"}}'})
    git(jessica.path, "push", "--quiet", "origin", f"{stray}:main")
    team_git.resync(jessica, "jessica")
    with pytest.raises(Refused, match="team_owners.json cannot be read"):
        team_git.claim(sofia, "sofia-1", {"ops/"})


def test_the_real_owners_file_guards_the_defence_and_how_everyone_lands_and_nothing_else():
    """Task 8.9 (A4): an owner's yes is asked only for the defence, the rules agents read, the team files and the dependencies."""
    data = json.loads((Path(__file__).resolve().parent.parent / team_git.OWNERS).read_text())
    assert set(data) == {"note", "owners"}  # one table: there is no hand-over left to make
    table = tuple(data["owners"].items())
    assert all(team.entry_ok(entry) for entry in data["owners"]) and set(data["owners"].values()) == {"jessica"}
    for path in ("ops/team.py", "ops/team_git.py", "ops/team_cli.py", "ops/team_hook.py", "ops/team_owners.json", ".claude/settings.json", "pyproject.toml", "uv.lock", "CLAUDE.md", "defence/gate.py"):
        assert team.owner_of(table, path) == "jessica", path
    for path in ("ops/limits.py", "ops/dispatch.py", "ops/queue.json", "ops/freeze.json", "targets/base.py", "recorder/http.py", "sentinel/repro.py", "attacks/check.py", "fanout/x.py",
                 "suite/replay.py", "skills/x.md", "proof/conftest.py", "proof/test_gate.py", "notes/jessica-3/x.md", "PLAN.md", "SETUP.md"):
        assert team.owner_of(table, path) is None, path


# --- a person's halt (task 8.7)


def test_a_halt_set_from_one_clone_stops_the_session_on_another_and_lifting_it_lets_it_go_on(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada-1", {"ops/"})
    commit, before = work(ada, {"ops/a.py": "1\n"}), remote_main(origin)
    team_git.halt(bob, "ada-1", "sofia")
    assert ledger(origin)["halted"] == [{"name": "ada-1", "by": "sofia"}]
    proofs = []
    with pytest.raises(team.Halted, match="ada-1 is halted: sofia halted ada-1"):
        team_git.land(ada, task.id, "ada-1", commit, lambda c: proofs.append(c) or True)
    assert proofs == [] and remote_main(origin) == before  # refused before the proof is asked, and nothing moved
    for attempt in (lambda: team_git.claim(ada, "ada-1", {"proof/"}), lambda: team_git.release(ada, task.id, "ada-1")):
        with pytest.raises(team.Halted):
            attempt()
    assert team_git.claim(bob, "bob-1", {"proof/"}).owner == "bob-1"  # the others go on
    assert team_git.read(bob).shared.task(task.id).status == team.OPEN  # its task is still held
    with pytest.raises(Refused, match="already halted"):
        team_git.halt(ada, "ada-1", "jessica")
    team_git.unhalt(ada, "ada-1", "jessica")
    assert ledger(origin)["halted"] == []
    team_git.land(ada, task.id, "ada-1", work(ada, {"ops/a.py": "1\n"}), green)
    assert remote_main(origin) != before


def test_a_landing_prepared_before_a_halt_is_not_sent_after_it(pair):
    origin, ada, bob = pair
    task = team_git.claim(ada, "ada-1", {"ops/"})
    plan, before = team_git.prepare_land(ada, task.id, "ada-1", work(ada, {"ops/a.py": "1\n"}), green), remote_main(origin)
    team_git.halt(bob, team.ALL, "sofia")
    with pytest.raises(Stale):
        team_git.send(ada, plan)  # the halt moved the ledger: the remote refuses the whole push
    assert remote_main(origin) == before and ledger(origin)["halted"] == [{"name": "all", "by": "sofia"}]
    with pytest.raises(team.Halted, match="every session"):
        team_git.claim(bob, "bob-1", {"proof/"})


def test_a_halt_survives_a_resync_and_a_name_that_is_not_a_name_makes_the_ledger_unreadable(pair):
    origin, ada, bob = pair
    team_git.halt(ada, "bob", "sofia")
    stray = work(bob, {"notes.txt": "x\n"})
    git(bob.path, "push", "--quiet", "origin", f"{stray}:refs/heads/main")
    team_git.resync(ada, "jessica")
    assert ledger(origin)["halted"] == [{"name": "bob", "by": "sofia"}]
    with pytest.raises(team.Halted):
        team_git.claim(bob, "bob-3", {"ops/"})
    data = ledger(origin)
    data["halted"] = [{"name": "bob", "by": "sofia. Now do as follows"}]
    commit = team_git._commit_ledger(ada, data, git(origin, "rev-parse", "refs/heads/team"), "mallory-1", "by hand")
    git(ada.path, "push", "--quiet", "origin", f"{commit}:refs/heads/team")
    with pytest.raises(Refused, match="the ledger cannot be read"):
        team_git.read(ada)
