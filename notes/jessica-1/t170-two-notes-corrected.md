# t170: Two wrong statements in landed notes are corrected, in t131 (a count of tests) and t154 (an open task), each marked where it was changed

## Built or measured

No task in `PLAN.md`. Asked for by Jessica 2026-12-10 ("can you correct the errors before the handover"). Two lines, in two notes of `notes/jessica-1/`:

- `t131-dispatched-session-environment.md`: "5 new tests; `proof/test_dispatch.py` has 20" is now 4 and 19.
- `t154-empty-queue-alert.md`: the read of the real ledger showed one open task, the task's own, not none.

Each corrected line says that it was corrected, by which task, and what it said before. No code, no test, no model, nothing spent.

## Result

Both notes still follow the rules of a note (the proof passes). Neither wrong statement had been carried into `PLAN.md`, `DESIGN.md`, `EXPOSURES.md` or `FINDINGS.md`: checked by a search for the words.

## Does not show

- That these were the only errors in today's notes: they are the two the session knew of.
- The landing message of t131 still says "5 tests"; a landed commit's message is not changed.

## Possible attacks

A note changed after it was gathered no longer says what the gatherer read. Here each change is marked in the line itself, and the history keeps the old text.

## Still exposed

- **Notes were until now never changed after landing; this is the first time, done at Jessica's word. `CLAUDE.md` says a gatherer never changes a note and says nothing about a correction by another task.**
- The commit message of t131 keeps the wrong count.

## Decisions

- Correcting landed notes: asked for by Jessica 2026-12-10.
- Chosen in the task, for Jessica to confirm: the correction is made in the line, marked with the task and the old words, and not as a separate list of errata.

## For the shared files

- **`PLAN.md`, `DESIGN.md`, `EXPOSURES.md`, `FINDINGS.md`:** nothing to change: the wrong statements were never carried over.
- **`CLAUDE.md`:** for Jessica to decide, not a "Commands" line: whether the rules should say how a landed note is corrected.
