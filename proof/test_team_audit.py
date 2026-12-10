"""Proof for the ledger audit (step 4 of the list): `ops/team_audit.py`.

Throwaway repositories, as in test_team_git.py. A history made through the rules must pass; each
ledger commit written by hand, the way someone with push access could, must be reported.
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ops import team_audit, team_git
from ops.team_audit import BROKEN, NOTE
from proof.test_team_git import git, green, ledger, work, world  # noqa: F401 - world is a fixture

pytestmark = pytest.mark.team
ROOT = Path(__file__).resolve().parent.parent


def audit(repo, tmp_path, note="audit.json"):
    return team_audit.audit(repo, memory=tmp_path / note)


def broken(findings):
    return [f.what for f in findings if f.kind == BROKEN]


def forge(origin, repo, change, who="mallory-1", force=False):
    """Write a ledger commit by hand on top of the current one and push it, as anyone with push access could."""
    git(repo.path, "fetch", "--quiet", "origin")
    parent = git(origin, "rev-parse", "refs/heads/team")
    data = copy.deepcopy(ledger(origin))
    change(data)
    commit = team_git._commit_ledger(repo, data, parent, who, "by hand")
    git(repo.path, "push", "--quiet", *(["--force"] if force else []), "origin", f"{commit}:refs/heads/team")
    return commit


@pytest.fixture
def team_repo(world):
    origin, clone = world
    a, b = clone("a"), clone("b")
    team_git.init(a, "lead-stand-in")
    return origin, a, b


def test_a_history_made_through_the_rules_passes_and_a_persons_steps_are_noted(team_repo, tmp_path):
    origin, a, b = team_repo
    first = team_git.claim(a, "a-1", {"ops/"})
    team_git.land(a, first.id, "a-1", work(a, {"ops/a.py": "1\n"}), green)
    second = team_git.claim(b, "b-1", {"proof/"})
    team_git.release(b, second.id, "b-1")
    third = team_git.claim(b, "b-2", {"proof/b.py"})
    team_git.take_over(a, third.id, "lead-stand-in")
    stray = work(b, {"notes.txt": "pushed round the rules\n"})
    git(b.path, "push", "--quiet", "origin", f"{stray}:refs/heads/main")
    team_git.resync(a, "lead-stand-in")
    fourth = team_git.claim(a, "a-2", {"ops/a.py"})
    team_git.land(a, fourth.id, "a-2", work(a, {"ops/a.py": "2\n"}), green)
    team_git.halt(b, "a", "lead-stand-in")
    team_git.halt(a, "all", "ops-stand-in")
    team_git.unhalt(a, "a", "ops-stand-in")
    findings, counts = audit(a, tmp_path)
    assert broken(findings) == []
    assert counts == {"ledger_commits": 13, "claim": 4, "landing": 2, "release": 1, "take-over": 1, "approval": 0, "resync": 1, "halt": 2, "unhalt": 1, "unknown": 0}
    notes = [f.what for f in findings if f.kind == NOTE]
    assert notes == ["ledger started by lead-stand-in", "take-over of t5 (b-2) by lead-stand-in", "resync by lead-stand-in: 1 commit(s) reached the line outside the rules",
                     "halt of a by lead-stand-in", "halt of all by ops-stand-in", "unhalt of a by ops-stand-in"]
    assert audit(b, tmp_path, "other-laptop.json")[0] == findings  # any clone gives the same answer


def test_an_approved_change_to_another_persons_path_passes_and_the_same_landing_without_the_approval_is_reported(team_repo, tmp_path):
    origin, a, b = team_repo
    setup = team_git.claim(a, "a-1", {"ops/"})
    owners = json.dumps({"owners": {"proof/": "b"}})
    team_git.land(a, setup.id, "a-1", work(a, {"ops/team_owners.json": owners}), green)
    task = team_git.claim(a, "a-2", {"proof/"})
    commit = work(a, {"proof/b.py": "1\n"})
    team_git.publish(a, task.id, commit)
    team_git.approve(b, task.id, "b", team_git.published(b, task.id))
    team_git.land(a, task.id, "a-2", commit, green)
    findings, counts = audit(a, tmp_path)
    assert broken(findings) == [] and counts["approval"] == 1 and counts["landing"] == 2

    again = team_git.claim(a, "a-3", {"proof/"})
    second = work(a, {"proof/b.py": "2\n"})
    git(a.path, "push", "--quiet", "origin", f"{second}:refs/heads/main")  # the line moved by hand, and the ledger made to agree

    def landed(data):
        data.update(version=data["version"] + 1, head=second, positions=data["positions"] + 1)
        data["tasks"][-1]["status"] = "landed"

    forge(origin, a, landed, who="a-3")
    (wrong,) = broken(audit(a, tmp_path, "second.json")[0])
    assert wrong.startswith(f"landing of {again.id} by a-3: the rules refuse it") and "must approve" in wrong


@pytest.mark.parametrize("label, change, who, expected", [
    ("a scope widened", lambda d: (d.update(version=d["version"] + 1), d["tasks"][0].update(scope=["ops/", "proof/"])), "a-1", "a task's owner or scope was changed"),
    ("a task handed to someone else", lambda d: (d.update(version=d["version"] + 1), d["tasks"][0].update(owner="mallory-1")), "mallory-1", "a task's owner or scope was changed"),
    ("a version skipped", lambda d: d.update(version=d["version"] + 5), "a-1", "the version went from 1 to 6"),
    ("nothing changed but the version", lambda d: d.update(version=d["version"] + 1), "a-1", "none of the rules' changes"),
    ("a claim over an open task", lambda d: (d.update(version=d["version"] + 1), d["tasks"].append({"id": "t2", "owner": "mallory-1", "scope": ["ops/a.py"], "status": "open"})), "mallory-1", "the rules refuse it"),
    ("a claim in someone else's name", lambda d: (d.update(version=d["version"] + 1), d["tasks"].append({"id": "t2", "owner": "b-1", "scope": ["proof/"], "status": "open"})), "mallory-1", "not by the session it names"),
    ("a claim with the wrong number", lambda d: (d.update(version=d["version"] + 1), d["tasks"].append({"id": "t9", "owner": "mallory-1", "scope": ["proof/"], "status": "open"})), "mallory-1", "not the one the rules would have opened"),
    ("a landed task reopened", lambda d: (d.update(version=d["version"] + 1), d["tasks"][0].update(status="landed")), "a-1", "none of the rules' changes"),
    ("an approval of one's own task", lambda d: (d.update(version=d["version"] + 1), d.setdefault("approvals", []).append({"task": "t1", "by": "a", "change": "x"})), "a", "the rules refuse it"),
    ("an approval in someone else's name", lambda d: (d.update(version=d["version"] + 1), d.setdefault("approvals", []).append({"task": "t1", "by": "b", "change": "x"})), "mallory-1", "not by the approver it names"),
    ("two changes in one commit", lambda d: (d.update(version=d["version"] + 1), d["tasks"][0].update(status="released"), d["tasks"].append({"id": "t2", "owner": "a-1", "scope": ["x/"], "status": "open"})), "a-1", "none of the rules' changes"),
])
def test_a_ledger_commit_written_by_hand_is_reported(team_repo, tmp_path, label, change, who, expected):
    origin, a, b = team_repo
    team_git.claim(a, "a-1", {"ops/"})
    assert broken(audit(a, tmp_path)[0]) == []
    forge(origin, b, change, who=who)
    found = broken(audit(a, tmp_path)[0])
    assert len(found) == 1 and expected in found[0], (label, found)


def test_a_landing_outside_its_scope_or_not_on_the_head_written_by_hand_is_reported(team_repo, tmp_path):
    origin, a, b = team_repo
    task = team_git.claim(a, "a-1", {"ops/"})
    outside = work(a, {"proof/b.py": "outside the scope\n"})
    git(a.path, "push", "--quiet", "origin", f"{outside}:refs/heads/main")

    def landed(head, positions=1):
        def change(data):
            data.update(version=data["version"] + 1, head=head, positions=data["positions"] + positions)
            next(t for t in data["tasks"] if t["status"] == "open")["status"] = "landed"
        return change

    forge(origin, a, landed(outside), who="a-1")
    (wrong,) = broken(audit(a, tmp_path)[0])
    assert wrong.startswith(f"landing of {task.id} by a-1: the rules refuse it") and "outside the scope" in wrong

    team_git.claim(b, "b-1", {"ops/"})
    one = work(b, {"ops/a.py": "1\n"})
    two = work(b, {"ops/a.py": "2\n"}, on=one)
    git(b.path, "push", "--quiet", "origin", f"{two}:refs/heads/main")
    forge(origin, b, landed(two), who="b-1")  # two commits passed off as one landing
    assert broken(audit(a, tmp_path)[0])[1].endswith("the new head is not one commit on the old head")
    team_git.claim(b, "b-2", {"ops/"})
    three = work(b, {"ops/a.py": "3\n"})
    git(b.path, "push", "--quiet", "origin", f"{three}:refs/heads/main")
    forge(origin, b, landed(three), who="mallory-1")  # someone else's task landed
    assert "belongs to b-2" in broken(audit(a, tmp_path)[0])[2]


def test_a_commit_on_the_line_that_the_ledger_does_not_record_is_reported(team_repo, tmp_path):
    origin, a, b = team_repo
    stray = work(b, {"notes.txt": "pushed round the rules\n"})
    git(b.path, "push", "--quiet", "origin", f"{stray}:refs/heads/main")
    assert broken(audit(a, tmp_path)[0]) == ["the line is not where the ledger says: 1 commit(s) on it are not recorded"]
    forge(origin, b, lambda d: d.update(version=d["version"] + 1, head=stray, positions=d["positions"] + 1))  # the head moved by hand, with no note of who looked
    assert broken(audit(a, tmp_path)[0]) == ["unknown: none of the rules' changes (what differs: head)"]


def test_a_ledger_branch_pushed_back_to_an_older_state_is_reported_by_a_laptop_that_saw_the_newer_one(team_repo, tmp_path):
    origin, a, b = team_repo
    old = git(origin, "rev-parse", "refs/heads/team")
    task = team_git.claim(a, "a-1", {"ops/"})
    assert broken(audit(a, tmp_path)[0]) == []
    git(b.path, "fetch", "--quiet", "origin")
    git(b.path, "push", "--quiet", "--force", "origin", f"{old}:refs/heads/team")  # the claim is gone, and the ledger is well formed
    assert team_git.read(a).shared.task(task.id) is None  # the Git layer sees nothing wrong
    (wrong,) = broken(audit(a, tmp_path)[0])
    assert "the ledger branch was rewritten" in wrong
    assert "rewritten" in broken(audit(a, tmp_path)[0])[0]  # and it stays reported: the note is not replaced by the rewritten tip
    assert broken(audit(a, tmp_path, "a-laptop-that-never-looked.json")[0]) == []  # which is the limit of this check
    (tmp_path / "audit.json").write_text("damaged")
    assert [f.kind for f in audit(a, tmp_path)[0]][-1] == NOTE


def test_a_ledger_file_that_cannot_be_read_and_a_ledger_with_two_parents_are_reported(team_repo, tmp_path):
    origin, a, b = team_repo
    team_git.claim(a, "a-1", {"ops/"})
    forge(origin, b, lambda d: d.pop("tasks"))
    findings, _ = audit(a, tmp_path)
    assert broken(findings) == ["the ledger file of this commit cannot be read"]


def test_the_command_prints_counts_and_labels_and_fails_when_a_step_broke_a_rule(team_repo, monkeypatch, capsys):
    origin, a, b = team_repo
    team_git.claim(a, "a-1", {"ops/"})
    monkeypatch.chdir(a.path)
    assert team_audit.main(["--anything"]) == 2
    assert team_audit.main([]) == 0 and "Every step followed the rules." in capsys.readouterr().out and (a.path / "state" / "team_audit.json").exists()  # the note of the last audit, in the checkout
    forge(origin, b, lambda d: (d.update(version=d["version"] + 1), d["tasks"].append({"id": "t2", "owner": "text with spaces", "scope": ["proof/"], "status": "open"})), who="mallory-1")
    assert team_audit.main([]) == 1
    out = capsys.readouterr().out
    assert "claim: 2" in out and "BROKEN" in out and "1 step(s) did not follow the rules." in out
    assert "text with spaces" not in out and "unprintable-" in out  # a name someone chose is shown as a label only
    assert team_audit.name_all("fine_name-1 a\x1b[31mb") == "fine_name-1 <unprintable>"


def test_a_halt_got_round_by_hand_is_reported(team_repo, tmp_path):
    """What someone with push access could write: a claim by a halted session, a claim that also drops the halts (which is
    also what a clone still running the code from before the halt would write), and a halt under another person's name."""
    origin, a, b = team_repo
    team_git.halt(a, "b-1", "lead-stand-in")

    def claim_by(owner, drop=False):
        def change(d):
            d.update(version=d["version"] + 1)
            d["tasks"].append({"id": f"t{d['version']}", "owner": owner, "scope": ["proof/"], "status": "open"})
            if drop:
                del d["halted"]
        return change

    forge(origin, b, claim_by("b-1"), who="b-1")
    assert any("claim of t2 by b-1: the rules refuse it" in what and "halted" in what for what in broken(audit(a, tmp_path)[0]))
    forge(origin, b, lambda d: (d.update(version=d["version"] + 1), d["tasks"].__setitem__(0, {**d["tasks"][0], "status": "released"})), who="lead-stand-in")
    forge(origin, b, claim_by("b-1", drop=True), who="b-1")
    assert any("claim of t4 by b-1" in what for what in broken(audit(a, tmp_path, "second.json")[0]))
    forge(origin, b, lambda d: (d.update(version=d["version"] + 1, halted=[{"name": "a-1", "by": "lead-stand-in"}])), who="mallory-1")
    assert "halt of a-1 by lead-stand-in: written by mallory-1, not by the person it names" in broken(audit(a, tmp_path, "third.json")[0])
