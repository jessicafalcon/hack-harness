"""Proof for the rules by which several agents share the repo (task 4.8a): `ops/team.py`.

Two kinds of test. The first group runs every interleaving of two agents within small bounds
(`suite/team_model.py`) and checks the invariants on every state and step: within those bounds
that is exhaustive. The second group is the rules one at a time. Larger bounds and every possible
proof verdict are in `suite/team_count.py`, which is a measurement and takes minutes.
"""

from itertools import product

import pytest

from ops import team
from ops.team import Proof, Refused
from suite import team_model as model

BOUNDS = model.Bounds()  # two agents, two paths, two values, two tasks, crashes and take-overs on


def both_changed_is_red(tree):
    """A proof that passes each change alone and fails the two together."""
    return not all(value == "1" for _, value in tree)


# --- every interleaving, within the bounds


@pytest.mark.team
def test_no_interleaving_breaks_an_invariant_and_nothing_gets_stuck():
    found = model.explore(BOUNDS, keep=True)
    assert found.broken is None, (found.broken, found.trace)
    assert found.states > 40_000  # the search did cover the space, not an empty corner of it
    assert model.stuck(found) == 0  # L1: the agents alone can always bring everything to rest
    assert model.cannot_land_alone(found, BOUNDS) == 0  # L2: whoever holds an open task can land it if the others stand still


@pytest.mark.team
def test_the_line_stays_green_when_two_changes_only_fail_together():
    found = model.explore(BOUNDS, green=both_changed_is_red)
    assert found.broken is None, (found.broken, found.trace)


@pytest.mark.team
@pytest.mark.parametrize(
    "left_out, green, invariant",
    [
        ("claims not compared", None, "I1"),
        ("merged without proving", both_changed_is_red, "I2"),
        ("ledger not compared at landing", None, "I5"),
        ("scope not checked at landing", None, "I4"),
    ],
)
def test_each_rule_is_needed_leaving_it_out_has_a_counterexample(left_out, green, invariant):
    found = model.explore(BOUNDS, model.VARIANTS[left_out], green or (lambda tree: True))
    assert found.broken is not None and found.broken.startswith(invariant), found.broken
    assert found.trace  # the steps that lead there, shortest first found


@pytest.mark.team
def test_the_checker_can_see_every_kind_of_step():
    found = model.explore(BOUNDS, keep=True)
    kinds = {kind for out in found.edges for kind, _, _ in out}
    assert kinds == set(model.OWN) | {"crash", "take over"}


# --- scopes


def test_two_entries_overlap_exactly_when_some_path_is_under_both():
    names = ("a", "b")
    files = ["/".join(parts) for n in (1, 2, 3) for parts in product(names, repeat=n)]
    entries = [f for f in files if f.count("/") < 2] + [f + "/" for f in files if f.count("/") < 2]
    for x, y in product(entries, repeat=2):
        shared_path = any(team.covers(x, f) and team.covers(y, f) for f in files)
        assert team.entries_overlap(x, y) == shared_path, (x, y)


def test_a_folder_does_not_cover_a_neighbour_whose_name_starts_the_same():
    assert not team.entries_overlap("ops/", "ops2/x.py") and not team.covers("ops/", "ops2/x.py")
    assert team.covers("ops/", "ops/team.py") and not team.covers("ops/team.py", "ops/team.pyc")


@pytest.mark.parametrize("entry", ["", "/etc/passwd", "../x", "ops/../x", "ops//x", "ops/*", "a?b", "ops\\x", " ops/"])
def test_a_scope_entry_is_a_plain_repo_path(entry):
    assert not team.entry_ok(entry)
    with pytest.raises(Refused):
        team.claim(team.start(team.tree({"x": "0"})), 0, "ada", frozenset({entry}))


# --- the rules, one at a time


def fresh():
    return team.start(team.tree({"ops/a.py": "0", "proof/b.py": "0"}))


def claimed(scope=("ops/",), owner="ada"):
    shared = team.claim(fresh(), 0, owner, frozenset(scope))
    return shared, shared.tasks[-1].id


def test_a_claim_takes_its_whole_scope_and_a_second_overlapping_one_is_refused():
    shared, task = claimed()
    assert shared.version == 1 and shared.task(task).status == team.OPEN
    with pytest.raises(Refused, match="overlaps"):
        team.claim(shared, 1, "bob", frozenset({"ops/a.py"}))
    assert team.claim(shared, 1, "bob", frozenset({"proof/"})).version == 2


def test_anything_sent_with_an_old_version_is_refused():
    shared, task = claimed()
    for attempt in (
        lambda: team.claim(shared, 0, "bob", frozenset({"proof/"})),
        lambda: team.release(shared, 0, task, "ada"),
        lambda: team.take_over(shared, 0, task, "jessica"),
        lambda: team.land(shared, 0, task, "ada", fresh().line[0].tree, None),
    ):
        with pytest.raises(Refused, match="look again"):
            attempt()


def test_a_landing_needs_a_proof_of_this_tree_on_the_head_inside_the_scope():
    shared, task = claimed()
    inside = team.tree({"ops/a.py": "1", "proof/b.py": "0"})
    outside = team.tree({"ops/a.py": "1", "proof/b.py": "1"})
    head = shared.line[-1].tree
    refusals = [
        (inside, None, "no proof"),
        (inside, Proof(outside, 0), "no proof"),
        (inside, Proof(inside, 7), "replay"),
        (head, Proof(head, 0), "nothing to land"),
        (outside, Proof(outside, 0), "outside the scope"),
    ]
    for new, proof, why in refusals:
        with pytest.raises(Refused, match=why):
            team.land(shared, 1, task, "ada", new, proof)
    with pytest.raises(Refused, match="belongs to ada"):
        team.land(shared, 1, task, "bob", inside, Proof(inside, 0))
    after = team.land(shared, 1, task, "ada", inside, Proof(inside, 0))
    assert after.head == 1 and after.line[1].tree == inside and after.task(task).status == team.LANDED
    with pytest.raises(Refused, match="not open"):
        team.land(after, after.version, task, "ada", outside, Proof(outside, 1))


def test_only_the_owner_releases_and_a_person_can_take_a_task_over():
    shared, task = claimed()
    with pytest.raises(Refused, match="belongs to ada"):
        team.release(shared, 1, task, "bob")
    with pytest.raises(Refused, match="who"):
        team.take_over(shared, 1, task, "")
    taken = team.take_over(shared, 1, task, "jessica")
    assert taken.task(task).status == team.RELEASED
    inside = team.tree({"ops/a.py": "1", "proof/b.py": "0"})
    with pytest.raises(Refused, match="not open"):  # the old owner cannot land under a task that was taken
        team.land(taken, taken.version, task, "ada", inside, Proof(inside, 0))
    assert team.claim(taken, taken.version, "bob", frozenset({"ops/"})).open_tasks()[0].owner == "bob"


def test_replay_keeps_what_the_task_changed_and_takes_the_rest_from_the_head():
    base = team.tree({"a": "0", "b": "0", "gone": "0"})
    work = team.tree({"a": "1", "b": "0", "new": "1"})  # changed a, added new, removed gone
    head = team.tree({"a": "0", "b": "2", "gone": "0", "theirs": "2"})
    assert team.replay(base, work, head) == team.tree({"a": "1", "b": "2", "new": "1", "theirs": "2"})
    assert team.changed(base, work) == {"a", "new", "gone"}


# --- owners and approvals

GUARDS = (("ops/", "sofia"), ("ops/team.py", "jessica"), ("defence/", "jessica"))


def test_a_session_belongs_to_a_person_and_the_most_specific_entry_names_the_owner():
    assert [team.person_of(s) for s in ("jessica-2", "sofia-10", "gabe", "ana-maria-1", "x-")] == ["jessica", "sofia", "gabe", "ana-maria", "x-"]
    assert team.owner_of(GUARDS, "ops/limits.py") == "sofia" and team.owner_of(GUARDS, "ops/team.py") == "jessica"
    assert team.owner_of(GUARDS, "proof/test_x.py") is None
    touched = frozenset({"ops/limits.py", "ops/team.py", "PLAN.md"})
    assert team.approvers_needed(GUARDS, touched, "jessica-1") == {"sofia"}
    assert team.approvers_needed(GUARDS, touched, "sofia-1") == {"jessica"}
    assert team.approvers_needed(GUARDS, touched, "carlos-1") == {"jessica", "sofia"}
    assert team.approvers_needed(GUARDS, frozenset({"PLAN.md"}), "carlos-1") == set()


def test_a_dispatched_sessions_change_to_the_rules_file_needs_its_own_persons_yes_and_nothing_else_of_theirs_does():
    """t217: nobody reads a session the dispatcher started, and the rules file is what every session reads."""
    guards = (("CLAUDE.md", "jessica"), ("defence/", "jessica"))
    assert [team.dispatched(n) for n in ("jessica-11", "sofia-12", "jessica-10", "jessica-3", "sofia", "all", "-11", "x-011")] == [True, True, False, False, False, False, False, True]
    both = frozenset({"CLAUDE.md", "defence/g.py", "PLAN.md"})
    assert team.approvers_needed(guards, both, "jessica-3") == set()  # a session she started: she is reading it
    assert team.approvers_needed(guards, both, "jessica-11") == {"jessica"}
    assert team.approvers_needed(guards, frozenset({"defence/g.py", "PLAN.md"}), "jessica-11") == set()  # the defence, as before: a fix session lands its fix
    assert team.approvers_needed(guards, both, "sofia-11") == {"jessica"} and team.approvers_needed((), both, "jessica-11") == set()
    shared = team.claim(team.start(team.tree({"CLAUDE.md": "0", "PLAN.md": "0"})), 0, "jessica-11", frozenset({"CLAUDE.md", "PLAN.md"}))
    head, new = shared.line[-1].tree, team.tree({"CLAUDE.md": "1", "PLAN.md": "1"})
    with pytest.raises(team.NeedsApproval) as waiting:
        team.land(shared, 1, "t1", "jessica-11", new, Proof(new, 0), guards)
    assert waiting.value.people == ("jessica",)
    approved = team.approve(shared, 1, "t1", "jessica", team.change_of(head, new))
    assert team.land(approved, 2, "t1", "jessica-11", new, Proof(new, 1 - 1), guards).head == 1
    other = team.tree({"CLAUDE.md": "2", "PLAN.md": "1"})  # changed after the yes
    with pytest.raises(team.NeedsApproval):
        team.land(approved, 2, "t1", "jessica-11", other, Proof(other, 0), guards)
    records = team.tree({"CLAUDE.md": "0", "PLAN.md": "1"})  # a gathering that leaves the rules file alone lands with nobody asked
    assert team.land(shared, 1, "t1", "jessica-11", records, Proof(records, 0), guards).head == 1
    mine = team.claim(team.start(team.tree({"CLAUDE.md": "0"})), 0, "jessica-3", frozenset({"CLAUDE.md"}))
    with pytest.raises(Refused, match="own"):
        team.approve(mine, 1, "t1", "jessica", "x")


def test_a_change_to_someone_elses_path_lands_only_with_their_yes_to_exactly_that_change():
    shared = team.claim(team.start(team.tree({"ops/a.py": "0", "defence/g.py": "0"})), 0, "sofia-1", frozenset({"ops/", "defence/"}))
    head = shared.line[-1].tree
    own = team.tree({"ops/a.py": "1", "defence/g.py": "0"})
    assert team.land(shared, 1, "t1", "sofia-1", own, Proof(own, 0), GUARDS).head == 1  # her own folder: nobody to ask
    theirs = team.tree({"ops/a.py": "0", "defence/g.py": "1"})
    with pytest.raises(team.NeedsApproval) as waiting:
        team.land(shared, 1, "t1", "sofia-1", theirs, Proof(theirs, 0), GUARDS)
    assert waiting.value.people == ("jessica",)
    for by, why in (("sofia", "own"), ("", "who")):
        with pytest.raises(Refused, match=why):
            team.approve(shared, 1, "t1", by, team.change_of(head, theirs))
    approved = team.approve(shared, 1, "t1", "jessica", team.change_of(head, theirs))
    assert approved.version == 2
    with pytest.raises(Refused, match="already approved"):
        team.approve(approved, 2, "t1", "jessica", team.change_of(head, theirs))
    other = team.tree({"ops/a.py": "0", "defence/g.py": "2"})  # the work changed after the yes
    with pytest.raises(team.NeedsApproval):
        team.land(approved, 2, "t1", "sofia-1", other, Proof(other, 0), GUARDS)
    after = team.land(approved, 2, "t1", "sofia-1", theirs, Proof(theirs, 0), GUARDS)
    assert after.head == 1 and after.approvals == approved.approvals
    with pytest.raises(Refused, match="not open"):
        team.approve(after, after.version, "t1", "jessica", "x")


def test_the_fingerprint_of_a_change_survives_a_replay_and_differs_for_any_other_change():
    base = team.tree({"a": "0", "b": "0", "c": "0"})
    work = team.tree({"a": "1", "b": "0"})  # changed a, removed c
    newer = team.tree({"a": "0", "b": "5", "c": "0", "d": "5"})  # others landed b and d meanwhile
    replayed = team.replay(base, work, newer)
    assert team.change_of(base, work) == team.change_of(newer, replayed)
    assert len({team.change_of(base, work), team.change_of(base, team.tree({"a": "2", "b": "0"})), team.change_of(base, team.tree({"a": "1", "b": "0", "c": "0"})), team.change_of(base, base)}) == 4


GUARDED = model.Bounds(guards=(("a", "B"),), max_approvals=1)


@pytest.mark.team
def test_with_an_owner_in_the_model_no_order_of_events_lands_an_unapproved_change():
    """The same search with path a owned by B and one approval allowed, crashes and take-overs off to keep it
    to seconds; the full version is in suite/team_count.py."""
    found = model.explore(model.Bounds(guards=GUARDED.guards, max_approvals=1, crashes=False, take_overs=False), keep=True)
    assert found.broken is None, (found.broken, found.trace)
    assert "approve" in {kind for out in found.edges for kind, _, _ in out}
    reached = any(p.owner == "A" and dict(p.tree)["a"] == "1" for s in found.order for p in s.shared.line[1:])
    assert reached  # an approved change by A to B's path does land: the rule is not passing by never letting it happen


@pytest.mark.team
@pytest.mark.parametrize("left_out", ["approval not tied to the change", "owner not asked"])
def test_the_approval_rule_is_needed_leaving_part_of_it_out_has_a_counterexample(left_out):
    found = model.explore(GUARDED, model.VARIANTS[left_out])
    assert found.broken is not None and found.broken.startswith("I10"), found.broken


# --- a dispatched session and the rules file, in the model (t251; the rule is t217's)


@pytest.mark.team
def test_in_every_order_of_events_a_dispatched_sessions_change_to_the_rules_file_has_its_persons_yes_and_her_own_session_needs_none():
    """Two sessions of B, one she started and one the dispatcher started; B owns the rules file. Crashes and take-overs
    off to keep it to seconds; the full version is in suite/team_count.py."""
    bounds = model.Bounds(agents=model.DISPATCHED.agents, paths=model.DISPATCHED.paths, guards=model.DISPATCHED.guards, max_approvals=1, crashes=False, take_overs=False)
    assert bounds.agents == ("B-1", "B-11") and team.dispatched("B-11") and not team.dispatched("B-1") and team.RULES in bounds.paths
    found = model.explore(bounds, keep=True)
    assert found.broken is None, (found.broken, found.trace)
    assert "approve" in {kind for out in found.edges for kind, _, _ in out}
    landed = [(p, s.shared) for s in found.order for p in s.shared.line[1:] if dict(p.tree)[team.RULES] == "1"]
    by_dispatched = [shared for p, shared in landed if p.owner == "B-11" and p is shared.line[-1] and dict(shared.line[-2].tree)[team.RULES] == "0"]
    by_her_own = [shared for p, shared in landed if p.owner == "B-1" and p is shared.line[-1] and dict(shared.line[-2].tree)[team.RULES] == "0"]
    assert by_dispatched and all(any(a.by == "B" and a.task == shared.line[-1].task for a in shared.approvals) for shared in by_dispatched)  # it does land, with her yes
    assert any(not shared.approvals for shared in by_her_own)  # and a session she started lands the same change with no approval at all


@pytest.mark.team
def test_the_rule_for_a_dispatched_session_is_needed_and_the_invariant_does_not_lean_on_the_function_it_checks(monkeypatch):
    found = model.explore(model.DISPATCHED, model.VARIANTS["rules file not held from a dispatched session"])
    assert found.broken is not None and found.broken.startswith("I12") and "B-11" in found.broken, found.broken
    assert any("B-11" in step and "lands" in step for step in found.trace) and not any("approves" in step for step in found.trace)
    # the rule taken out of the ledger itself, as it was before t217: the sound rules then break the same invariant
    before = lambda guards, touched, session: frozenset(o for path in touched if (o := team.owner_of(guards, path)) and o != team.person_of(session))  # noqa: E731
    monkeypatch.setattr(team, "approvers_needed", before)
    found = model.explore(model.DISPATCHED)
    assert found.broken is not None and found.broken.startswith("I12"), found.broken


def test_the_count_of_the_team_rules_runs_the_dispatched_case_and_its_left_out_rule():
    from pathlib import Path

    source = (Path(model.__file__).parent / "team_count.py").read_text()
    assert "model.DISPATCHED, keep=True" in source and 'if "dispatched" in name:' in source
    assert "rules file not held from a dispatched session" in model.VARIANTS


# --- a person's halt (task 8.7)


def test_a_halted_session_claims_lands_and_releases_nothing_until_a_person_lifts_it():
    shared = team.claim(fresh(), 0, "ada-1", frozenset({"ops/"}))
    task, new = shared.tasks[-1].id, team.tree({"ops/a.py": "1", "proof/b.py": "0"})
    halted = team.halt(shared, 1, "ada-1", "sofia")
    assert halted.version == 2 and halted.halted == (team.Halt("ada-1", "sofia"),) and halted.tasks == shared.tasks  # the task stays open and held
    for attempt in (
        lambda: team.land(halted, 2, task, "ada-1", new, Proof(new, 0)),
        lambda: team.release(halted, 2, task, "ada-1"),
        lambda: team.claim(halted, 2, "ada-1", frozenset({"proof/"})),
    ):
        with pytest.raises(team.Halted, match="ada-1 is halted: sofia halted ada-1. Stop"):
            attempt()
    assert team.claim(halted, 2, "bob-1", frozenset({"proof/"})).version == 3  # nobody else is stopped
    assert team.take_over(halted, 2, task, "sofia").tasks[-1].status == team.RELEASED  # a person can still free its paths
    lifted = team.unhalt(halted, 2, "ada-1", "jessica")  # any person lifts, not only who set it
    assert lifted.halted == () and team.land(lifted, 3, task, "ada-1", new, Proof(new, 0)).head == 1


def test_a_halt_names_a_session_a_person_or_everyone():
    shared = fresh()
    person = team.halt(shared, 0, "ada", "sofia")
    assert team.halted_by(person, "ada-1") and team.halted_by(person, "ada-2") and team.halted_by(person, "ada")
    assert team.halted_by(person, "adam-1") is None and team.halted_by(person, "bob-1") is None
    one = team.halt(shared, 0, "ada-2", "sofia")
    assert team.halted_by(one, "ada-2") and team.halted_by(one, "ada-1") is None
    everyone = team.halt(shared, 0, team.ALL, "sofia")
    assert team.halted_by(everyone, "bob-7") and team.halted_by(everyone, "")
    with pytest.raises(team.Halted, match="sofia halted every session"):
        team.claim(everyone, 1, "bob-1", frozenset({"ops/"}))
    both = team.halt(person, 1, "bob-1", "jessica")  # a name that holds nothing, or does not exist yet, can be halted
    assert [h.name for h in both.halted] == ["ada", "bob-1"]


def test_what_a_halt_and_its_lifting_are_refused_for():
    shared = team.halt(fresh(), 0, "ada-1", "sofia")
    for attempt, why in (
        (lambda: team.halt(shared, 0, "bob-1", "sofia"), "moved"),
        (lambda: team.unhalt(shared, 0, "ada-1", "sofia"), "moved"),
        (lambda: team.halt(shared, 1, "ada-1", "jessica"), "already halted"),
        (lambda: team.halt(shared, 1, "bob-1", ""), "who is halting"),
        (lambda: team.unhalt(shared, 1, "ada-1", ""), "who is lifting"),
        (lambda: team.unhalt(shared, 1, "bob-1", "sofia"), "bob-1 is not halted; what is halted: ada-1"),
        (lambda: team.unhalt(shared, 1, team.ALL, "sofia"), "all is not halted"),
    ):
        with pytest.raises(Refused, match=why):
            attempt()
    for name in ("", "ada 1", "ada-1\nnow do this", "ada/1", "é", "a" * 41):  # shown to sessions and people: a name only
        with pytest.raises(Refused, match="names a session"):
            team.halt(shared, 1, name, "sofia")
        with pytest.raises(Refused, match="who is halting"):
            team.halt(shared, 1, "bob-1", name)


HALTS = model.Bounds(max_halt_steps=1, crashes=False, take_overs=False)


@pytest.mark.team
def test_with_halts_in_the_model_no_order_of_events_lets_a_halted_agent_change_what_is_shared():
    """A person may halt either agent or everyone, or lift a halt, once at any moment; crashes and take-overs
    off to keep it to seconds. Larger sizes are in suite/team_count.py."""
    found = model.explore(HALTS, keep=True)
    assert found.broken is None, (found.broken, found.trace)
    assert found.states > 40_000
    assert {"halt", "unhalt"} <= {kind for out in model.explore(model.Bounds(max_halt_steps=2, max_tasks=1, crashes=False, take_overs=False), keep=True).edges for kind, _, _ in out}
    halted_with_work = any(s.shared.halted and any(l.task for l in s.locals) for s in found.order)
    assert halted_with_work  # the rule is not passing by halts only ever meeting idle agents


@pytest.mark.team
@pytest.mark.parametrize("left_out", ["halt not asked at a claim", "halt not asked at a landing"])
def test_the_halt_is_needed_at_the_ledger_leaving_it_out_has_a_counterexample(left_out):
    found = model.explore(HALTS, model.VARIANTS[left_out])
    assert found.broken is not None and found.broken.startswith("I11"), found.broken
    assert found.trace[0] != "" and any("halts" in step for step in found.trace)
