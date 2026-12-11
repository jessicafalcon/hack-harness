"""Every interleaving of several agents using `ops/team.py`, checked against the invariants (task 4.8a).

This is not a second description of the rules: the agents here call the real
`ops.team.claim`, `land`, `release` and `take_over`. What is modelled is
everything around them: each agent's own stale copy of what is shared, its
work folder, its proof, and the order in which things happen. An agent may
look again or not, write any path (inside its scope or not), crash and lose
its folder at any moment, come back and pick its task up again; a person may
take any open task over at any moment, and (task 8.7, when the bounds allow it)
halt any agent or everyone and lift a halt at any moment.

`explore` visits every state that can be reached within the bounds, breadth
first, checks every invariant on every state and on every step, and stops at
the first one broken with the shortest sequence of steps that breaks it.
Within the bounds that is a proof by exhaustion. Beyond them it is not.

`VARIANTS` are the same rules with one thing left out each. They exist to show
that each rule is needed: the checker must find a counterexample for each.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Callable, Iterator

from ops import team
from ops.team import ALL, LANDED, OPEN, RELEASED, Proof, Refused, Shared, Tree

# --- the state of the world


@dataclass(frozen=True)
class Local:
    """One agent's private side: what it last saw, and its work. All of it can be stale or lost."""

    seen: Shared
    task: str | None = None
    base: int = 0
    work: Tree | None = None
    proof: Proof | None = None


@dataclass(frozen=True)
class State:
    shared: Shared
    locals: tuple[Local, ...]
    halt_steps: int = 0  # how many halts and lifts a person has made so far: what keeps the search finite


@dataclass(frozen=True)
class Bounds:
    agents: tuple[str, ...] = ("A", "B")
    paths: tuple[str, ...] = ("a", "b")
    values: tuple[str, ...] = ("0", "1")
    max_tasks: int = 2
    crashes: bool = True
    take_overs: bool = True
    guards: team.Guards = ()  # (path, the person who owns it); agents' names are also the people here
    max_approvals: int = 0  # how many approvals may be given in one history
    max_halt_steps: int = 0  # how many times a person may halt or lift a halt in one history

    def first(self) -> State:
        shared = team.start(team.tree({p: self.values[0] for p in self.paths}))
        return State(shared, tuple(Local(seen=shared) for _ in self.agents))

    def scopes(self) -> list[frozenset[str]]:
        return [frozenset(c) for n in range(1, len(self.paths) + 1) for c in combinations(self.paths, n)]


# Two agents of one person, B: a session B started and one the dispatcher started (its number is 11 or above), and the
# rules file, which B owns, beside a path nobody owns. The case of t217: B is asked about the dispatched one only.
DISPATCHED = Bounds(agents=("B-1", "B-11"), paths=(team.RULES, "b"), guards=((team.RULES, "B"),), max_approvals=1)


# --- the rules, and the same rules with one thing left out


@dataclass(frozen=True)
class Rules:
    """How an agent's attempt reaches what is shared. `seen` is the agent's own, possibly stale, copy."""

    claim: Callable[[Shared, Shared, str, frozenset], Shared]
    land: Callable[..., Shared]  # (shared, seen, task, owner, base tree, work, proof, guards)


def _claim(shared, seen, owner, scope):
    return team.claim(shared, seen.version, owner, scope)


def _land(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    return team.land(shared, seen.version, task_id, owner, work, proof, guards)


def _claim_checked_against_own_copy(shared, seen, owner, scope):
    """Left out: comparing versions. The overlap check runs on what the agent last saw
    (as if each claim were a file of its own that nobody else's claim collides with)."""
    team.claim(seen, seen.version, owner, scope)
    task = team.Task(id=f"t{shared.version + 1}", owner=owner, scope=scope)
    return Shared(line=shared.line, tasks=shared.tasks + (task,), version=shared.version + 1)


def _land_merged_without_proving(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: proving on the head. A proof on an older position is accepted and the work is merged onto the head."""
    merged = team.replay(base_tree, work, shared.line[-1].tree)
    if proof is None or proof.tree != work:
        raise Refused("no proof")
    return team.land(shared, seen.version, task_id, owner, merged, Proof(merged, shared.head), guards)


def _land_comparing_the_line_only(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: the ledger in the comparison. Only the head is compared; the task is read from the agent's own copy."""
    if seen.head != shared.head:
        raise Refused("the line moved")
    stale = replace(shared, tasks=tuple(seen.task(t.id) or t for t in shared.tasks))
    out = team.land(stale, shared.version, task_id, owner, work, proof, guards)
    current = {t.id: t for t in shared.tasks}
    return replace(out, tasks=tuple(replace(current[t.id], status=LANDED) if t.id == task_id else current[t.id] for t in out.tasks))


def _land_without_scope(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: the scope check at landing (as if a hook in the editor were enough)."""
    task = shared.task(task_id)
    wide = replace(shared, tasks=tuple(replace(t, scope=frozenset(p for p, _ in work)) if t.id == task_id else t for t in shared.tasks))
    out = team.land(wide, seen.version, task_id, owner, work, proof, guards)
    return replace(out, tasks=tuple(replace(t, scope=task.scope) if t.id == task_id else t for t in out.tasks))


def _land_without_base(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: that the work is laid out on the head. Any proof of this tree is accepted."""
    return team.land(shared, seen.version, task_id, owner, work, None if proof is None else Proof(proof.tree, shared.head), guards)


def _land_with_an_approval_of_anything(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: tying an approval to what was approved. A yes to the task counts for whatever it lands."""
    now = team.change_of(shared.line[-1].tree, work)
    loose = replace(shared, approvals=tuple(team.Approval(a.task, a.by, now) for a in shared.approvals))
    return replace(team.land(loose, seen.version, task_id, owner, work, proof, guards), approvals=shared.approvals)


def _land_without_asking_the_owner(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: the owners altogether."""
    return team.land(shared, seen.version, task_id, owner, work, proof, ())


def _land_as_if_a_person_had_started_it(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: asking the owner of the rules file about a change by their own dispatched session (t217).
    The owners are asked as they were before: never about a session of their own, whoever started it."""
    mine = tuple((path, person) for path, person in guards if person != team.person_of(owner))
    return team.land(shared, seen.version, task_id, owner, work, proof, mine)


def _claim_though_halted(shared, seen, owner, scope):
    """Left out: asking at a claim whether the session is halted."""
    return replace(team.claim(replace(shared, halted=()), seen.version, owner, scope), halted=shared.halted)


def _land_though_halted(shared, seen, task_id, owner, base_tree, work, proof, guards=()):
    """Left out: asking at a landing whether the session is halted (as if the hook in the editor were enough)."""
    return replace(team.land(replace(shared, halted=()), seen.version, task_id, owner, work, proof, guards), halted=shared.halted)


SOUND = Rules(_claim, _land)
VARIANTS = {
    "claims not compared": Rules(_claim_checked_against_own_copy, _land),
    "merged without proving": Rules(_claim, _land_merged_without_proving),
    "ledger not compared at landing": Rules(_claim, _land_comparing_the_line_only),
    "scope not checked at landing": Rules(_claim, _land_without_scope),
    "base not checked at landing": Rules(_claim, _land_without_base),
    "approval not tied to the change": Rules(_claim, _land_with_an_approval_of_anything),
    "owner not asked": Rules(_claim, _land_without_asking_the_owner),
    "rules file not held from a dispatched session": Rules(_claim, _land_as_if_a_person_had_started_it),
    "halt not asked at a claim": Rules(_claim_though_halted, _land),
    "halt not asked at a landing": Rules(_claim, _land_though_halted),
}


# --- what can happen next

OWN = ("look", "claim", "write", "replay", "prove", "land", "release", "drop", "resume")  # an agent's own steps


def steps(state: State, bounds: Bounds, rules: Rules, green: Callable[[Tree], bool]) -> Iterator[tuple[str, str, int | None, State]]:
    """Every step possible from here: (kind, description, acting agent or None, next state)."""
    shared = state.shared

    def put(i: int, local: Local, new_shared: Shared | None = None) -> State:
        return State(new_shared or shared, state.locals[:i] + (local,) + state.locals[i + 1 :], state.halt_steps)

    for i, name in enumerate(bounds.agents):
        me = state.locals[i]

        if me.seen != shared:
            yield "look", f"{name} looks again", i, put(i, replace(me, seen=shared))

        if me.task is None:
            if len(shared.tasks) < bounds.max_tasks:
                for scope in bounds.scopes():
                    try:
                        after = rules.claim(shared, me.seen, name, scope)
                    except Refused:
                        continue
                    task = after.tasks[-1]
                    local = Local(seen=after, task=task.id, base=after.head, work=after.line[-1].tree)
                    yield "claim", f"{name} claims {sorted(scope)} as {task.id}", i, put(i, local, after)
            for task in me.seen.open_tasks():
                if task.owner == name:
                    local = replace(me, task=task.id, base=me.seen.head, work=me.seen.line[-1].tree, proof=None)
                    yield "resume", f"{name} picks {task.id} up again on position {me.seen.head}", i, put(i, local)
            continue

        work = dict(me.work)
        for path in bounds.paths:
            for value in bounds.values:
                if work[path] != value:
                    new = team.tree({**work, path: value})
                    yield "write", f"{name} writes {path}={value}", i, put(i, replace(me, work=new, proof=None))

        if me.base != me.seen.head:
            new = team.replay(me.seen.line[me.base].tree, me.work, me.seen.line[-1].tree)
            local = replace(me, work=new, base=me.seen.head, proof=None)
            yield "replay", f"{name} replays its work on position {me.seen.head}", i, put(i, local)

        if me.proof is None and green(me.work):
            yield "prove", f"{name} proves its tree, green", i, put(i, replace(me, proof=Proof(me.work, me.base)))

        try:
            after = rules.land(shared, me.seen, me.task, name, me.seen.line[me.base].tree, me.work, me.proof, bounds.guards)
        except Refused:
            pass
        else:
            yield "land", f"{name} lands {me.task} as position {after.head}", i, put(i, Local(seen=after), after)

        try:
            after = team.release(shared, me.seen.version, me.task, name)
        except Refused:
            pass
        else:
            yield "release", f"{name} releases {me.task}", i, put(i, Local(seen=after), after)

        mine = me.seen.task(me.task)
        if mine is not None and mine.status != OPEN:
            yield "drop", f"{name} sees {me.task} is {mine.status} and drops its work", i, put(i, Local(seen=me.seen))

        if bounds.crashes:
            yield "crash", f"{name} crashes and loses its folder", i, put(i, Local(seen=me.seen))

    if len(shared.approvals) < bounds.max_approvals:
        # An owner looks at what an agent has in its folder now and says yes to exactly that.
        for i, name in enumerate(bounds.agents):
            me = state.locals[i]
            if me.task is None:
                continue
            change = team.change_of(shared.line[-1].tree, me.work)
            for person in sorted({owner for _, owner in bounds.guards}):
                try:
                    after = team.approve(shared, shared.version, me.task, person, change)
                except Refused:
                    continue
                yield "approve", f"{person} approves what {name} has for {me.task} now", None, State(after, state.locals, state.halt_steps)

    if bounds.take_overs:
        for task in shared.open_tasks():
            after = team.take_over(shared, shared.version, task.id, "a person")
            yield "take over", f"a person takes {task.id} over", None, State(after, state.locals, state.halt_steps)

    if state.halt_steps < bounds.max_halt_steps:
        for name in (*dict.fromkeys(bounds.agents), ALL):
            try:
                after = team.halt(shared, shared.version, name, "person")
            except Refused:
                continue
            yield "halt", f"a person halts {name}", None, State(after, state.locals, state.halt_steps + 1)
        for stop in shared.halted:
            after = team.unhalt(shared, shared.version, stop.name, "person")
            yield "unhalt", f"a person lifts the halt of {stop.name}", None, State(after, state.locals, state.halt_steps + 1)


# --- the invariants


def broken_in(state: State, bounds: Bounds, green: Callable[[Tree], bool]) -> str | None:
    """Invariants of one state. Returns the first one broken, or None."""
    shared = state.shared
    open_tasks = shared.open_tasks()
    for x, y in combinations(open_tasks, 2):
        if team.overlap(x.scope, y.scope):
            return f"I1 two open tasks hold the same path: {x.id} and {y.id}"
    for n, position in enumerate(shared.line):
        if not green(position.tree):
            return f"I2 position {n} of the line is red"
    ids = [t.id for t in shared.tasks]
    if len(set(ids)) != len(ids):
        return "I5 two tasks share an id"
    landed = [p.task for p in shared.line[1:]]
    if len(set(landed)) != len(landed):
        return "I5 a task landed twice"
    for task_id in landed:
        if shared.task(task_id).status != LANDED:
            return f"I5 {task_id} is on the line and the ledger does not say landed"
    if sum(t.status == LANDED for t in shared.tasks) != len(landed):
        return "I5 the ledger says landed for a task that is not on the line"
    stops = [h.name for h in shared.halted]
    if len(set(stops)) != len(stops):
        return "I11 one name is halted twice"
    for name, local in zip(bounds.agents, state.locals):
        if local.task is not None:
            task = shared.task(local.task)
            if task is None or task.owner != name:
                return f"I8 {name} is working on a task that is not its own"
        if local.seen.version > shared.version:
            return f"I6 {name} has seen a version that does not exist yet"
        if local.seen.version == shared.version and local.seen != shared:
            return f"I6 {name} holds the current version number and different contents"
    return None


def broken_by(before: State, actor: int | None, after: State, bounds: Bounds) -> str | None:
    """Invariants of one step. Returns the first one broken, or None."""
    old, new = before.shared, after.shared
    if new.line[: len(old.line)] != old.line or len(new.line) > len(old.line) + 1:
        return "I3 the line lost or rewrote a position"
    same = (old.line, old.tasks, old.approvals, old.halted) == (new.line, new.tasks, new.approvals, new.halted)
    if actor is not None and new != old and team.halted_by(old, bounds.agents[actor]) is not None:
        return f"I11 {bounds.agents[actor]} changed what is shared while halted"
    if new.halted != old.halted:
        if actor is not None:
            return "I11 an agent's step changed who is halted"
        if len(set(new.halted) ^ set(old.halted)) != 1:
            return "I11 more than one halt was set or lifted in one step"
    if new.approvals[: len(old.approvals)] != old.approvals:
        return "I10 an approval was removed or altered"
    if same != (old.version == new.version) or new.version not in (old.version, old.version + 1):
        return "I6 the version does not go up by one with each change, and only then"
    for task in old.tasks:
        now = new.task(task.id)
        if now is None or (now.owner, now.scope) != (task.owner, task.scope):
            return f"I5 {task.id} was removed or changed hands"
        if now.status != task.status and task.status != OPEN:
            return f"I5 {task.id} went from {task.status} to {now.status}"
    for i, (x, y) in enumerate(zip(before.locals, after.locals)):
        if i != actor and x != y:
            return f"I9 a step by one agent changed the folder of {bounds.agents[i]}"
    if len(new.line) == len(old.line) + 1:
        position, head = new.line[-1], old.line[-1].tree
        task = old.task(position.task)
        if task is None or task.status != OPEN:
            return f"I4 {position.task} landed without being open"
        if actor is None or task.owner != bounds.agents[actor] or position.owner != task.owner:
            return f"I4 {position.task} was landed by someone other than its owner"
        touched = team.changed(head, position.tree)
        if not touched or any(not team.within(task.scope, p) for p in touched):
            return f"I4 {position.task} changed {sorted(touched)}, outside its scope {sorted(task.scope)}"
        change = team.change_of(head, position.tree)
        # I12, written without `approvers_needed` so that it does not move if that function does, and asked before I10 so
        # that it is the one named: nobody reads a session the dispatcher started, so its change to the rules file has
        # the yes of the file's owner, whoever that is.
        keeper = team.owner_of(bounds.guards, team.RULES)
        if keeper and team.RULES in touched and team.dispatched(task.owner) and team.Approval(task.id, keeper, change) not in old.approvals:
            return f"I12 {position.task}, by the dispatched session {task.owner}, changed the rules file without {keeper} having approved that change"
        for person in team.approvers_needed(bounds.guards, touched, task.owner):
            if team.Approval(task.id, person, change) not in old.approvals:
                return f"I10 {position.task} changed {sorted(touched)} without {person} having approved that change"
        me = before.locals[actor]
        expected = team.replay(me.seen.line[me.base].tree, me.work, head)
        if position.tree != expected:
            lost = sorted(team.changed(expected, position.tree))
            return f"I7 the landing dropped what the line or the task held in {lost}"
    return None


# --- exploring


@dataclass
class Found:
    states: int
    steps: int
    broken: str | None = None
    trace: tuple[str, ...] = ()
    order: list | None = None  # states in the order found
    edges: list | None = None  # for each, [(kind, actor, index of next)]


def explore(bounds: Bounds, rules: Rules = SOUND, green: Callable[[Tree], bool] = lambda tree: True, keep: bool = False, limit: int = 2_000_000) -> Found:
    first = bounds.first()
    index = {first: 0}
    how: list[tuple[int, str] | None] = [None]
    order, edges = [first], [[]]
    count = 0

    def trace(n: int, last: str | None = None) -> tuple[str, ...]:
        out = [last] if last else []
        while how[n] is not None:
            n, text = how[n]
            out.append(text)
        return tuple(reversed(out))

    if (bad := broken_in(first, bounds, green)) is not None:
        return Found(1, 0, bad)
    queue = deque([0])
    while queue:
        n = queue.popleft()
        state = order[n]
        for kind, text, actor, after in steps(state, bounds, rules, green):
            count += 1
            bad = broken_by(state, actor, after, bounds) or broken_in(after, bounds, green)
            if bad is not None:
                return Found(len(order), count, bad, trace(n, text))
            m = index.get(after)
            if m is None:
                m = index[after] = len(order)
                order.append(after)
                how.append((n, text))
                edges.append([])
                queue.append(m)
                if len(order) > limit:
                    raise RuntimeError(f"more than {limit} states: lower the bounds")
            if keep:
                edges[n].append((kind, actor, m))
    return Found(len(order), count, order=order if keep else None, edges=edges if keep else None)


# --- nothing gets stuck


def _can_reach(found: Found, targets: set[int], allowed: Callable[[str, int | None], bool]) -> set[int]:
    """The states from which some target can be reached using only allowed steps."""
    back: list[list[int]] = [[] for _ in found.order]
    for n, out in enumerate(found.edges):
        for kind, actor, m in out:
            if allowed(kind, actor):
                back[m].append(n)
    seen, queue = set(targets), deque(targets)
    while queue:
        for n in back[queue.popleft()]:
            if n not in seen:
                seen.add(n)
                queue.append(n)
    return seen


def stuck(found: Found) -> int:
    """L1. States from which the agents' own steps (no crash, no person) cannot bring everything to rest:
    no open task, no agent holding work."""
    rest = {n for n, s in enumerate(found.order) if not s.shared.open_tasks() and all(l.task is None for l in s.locals)}
    return len(found.order) - len(_can_reach(found, rest, lambda kind, actor: kind in OWN))


def cannot_land_alone(found: Found, bounds: Bounds) -> int:
    """L2. Pairs (state, agent holding an open task of its own) from which that agent, with everyone
    else standing still, cannot land that task. Meaningful when every tree is green."""
    missing = 0
    task_ids = {t.id for s in found.order for t in s.shared.tasks}
    for i in range(len(bounds.agents)):
        for task_id in task_ids:
            done = {n for n, s in enumerate(found.order) if (t := s.shared.task(task_id)) is not None and t.status == LANDED}
            ok = _can_reach(found, done, lambda kind, actor: kind in OWN and actor == i)
            for n, s in enumerate(found.order):
                task = s.shared.task(task_id)
                if s.locals[i].task == task_id and task is not None and task.status == OPEN and n not in ok:
                    missing += 1
    return missing


def predicates(bounds: Bounds) -> list[tuple[str, Callable[[Tree], bool]]]:
    """Every way the proof could judge the trees of these bounds, with the starting tree green."""
    from itertools import product

    trees = [team.tree(dict(zip(bounds.paths, vs))) for vs in product(bounds.values, repeat=len(bounds.paths))]
    first, rest = trees[0], trees[1:]
    out = []
    for verdicts in product((True, False), repeat=len(rest)):
        greens = frozenset([first] + [t for t, ok in zip(rest, verdicts) if ok])
        out.append(("".join("g" if ok else "r" for ok in verdicts), greens.__contains__))
    return out


__all__ = ["Bounds", "Found", "Rules", "SOUND", "VARIANTS", "explore", "stuck", "cannot_land_alone", "predicates", "RELEASED"]
