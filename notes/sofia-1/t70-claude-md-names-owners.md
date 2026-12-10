# t70: CLAUDE.md names who owns which folders since the hand-over; written from a second clone as sofia-1, as the trial of task 8.2

## Built or measured

The second part of task 8.2 in `PLAN.md`. This task was opened from a second clone on Jessica's laptop (`hack-harness-sofia`) under the session name `sofia-1`, by the session that also works as `jessica-1`. Sofia did not write it.

- `CLAUDE.md`, "How to work", step 5, the bullet on waiting for approval: one sentence added that says who owns which folders since 2026-12-10, from `ops/team_owners.json`.

No model, no spend. The account of the trial (what waited, what was approved, in what order) is in the note of `jessica-1` for 8.2, not here.

## Result

A session reading `CLAUDE.md` now learns, without opening the owners file, which landings will wait and for whom. The change is to a file Jessica owns, made by a session that is not hers, so its landing waits for her `approve`.

## Does not show

That a session on another person's laptop can do the same: the clone is on Jessica's laptop, with her GitHub login.

## Possible attacks

The sentence repeats the owners file and can fall out of step with it: a session that trusts the sentence over the file expects the wrong person's yes. The file is what the command reads.

## Still exposed

`CLAUDE.md` says who owns what in a sentence that no test holds to `ops/team_owners.json`.

## Decisions

For Jessica to confirm, chosen in this task: that the trial's change is this sentence, in `CLAUDE.md` itself and not through a gathering, because the trial needed a real change to a file she owns; the session name `sofia-1` used by a session that is not Sofia's, as 8.2 says.

## For the shared files

- `PLAN.md`, `DESIGN.md`, `EXPOSURES.md`, `FINDINGS.md`: nothing from this note by itself; the note of `jessica-1` for 8.2 says what to carry.
- After the trial, Sofia's own first session can still be `sofia-1`: the name is free once this task has landed.
