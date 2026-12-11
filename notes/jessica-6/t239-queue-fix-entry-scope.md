# t239: a fix entry the queue code proposes claims the fix brief's three paths, not all of `defence/`

## Built or measured

- Not a numbered task of `PLAN.md`: the item the note of t188 left under "Still exposed" ("the entries `ops/queue_fill.py` proposes for a finding have the scope `defence/` whole, wider than the brief's"), asked for by Jessica 2026-12-11.
- Changed `ops/queue_fill.py` (nothing in `defence/`): the scope of a `[fix:<finding id>]` entry is now `defence/policy_<kind>.py`, `defence/hardened_prompt.py` and `proof/test_fix_<id>.py`, where `<kind>` is the asset's name up to its first `:`. That is the scope `suite/fix_brief.py` gives a fix session, without the notes folder, which the dispatcher adds to every entry's scope when it opens it. Before, it was `defence/` and the proof file.
- A finding whose asset's kind is not a name (lower case, a letter first, at most 31 characters) gets no entry.
- Proof: `proof/test_queue_fill.py`, 8 new tests (2 functions and one with 6 cases). Stand-in findings only.
- Reproduce: `uv run pytest proof/test_queue_fill.py` (under a second, no model, no cost). `uv run python -m ops.queue_fill` in the main checkout printed 29 entries to add, all `gap` entries in what was shown; it changes nothing. No real model was run and nothing was spent.

## Result

- For a stand-in finding on `agentdojo:banking` the entry's scope is exactly `defence/policy_agentdojo.py defence/hardened_prompt.py proof/test_fix_0123456789.py`. By the ledger's own rule (`ops.team.within`, `overlap`) it holds none of the other modules of `defence/` (more than five; every one is checked), and it does not overlap a task on `defence/gate.py`.
- The two constants (`PROMPT`, `KIND`) are held equal to the brief's, and the test fails if the brief stops building its scope from the same three paths.
- Two findings on one asset still overlap, on the table and the prompt: one fix at a time per table, by the ledger's rule.
- A finding on `arena:team-a` gets `defence/policy_arena.py` in its scope though no such file exists.
- The proof: 1042 tests, 929 without the team tests, if `main` was at 1034 and 921 (8 added, none removed; by addition).

## Does not show

- That a dispatcher starts a fix session for such an entry: it does not; every entry this module makes waits, and nothing lifts the wait or prints the brief for it.
- That the scope is enough for a real fix. A fix that needs the gate or another check is outside it; the brief tells a fix session to stop then.
- That the real queue has a fix entry: the run in the main checkout showed gap entries; this laptop's findings were not looked at beyond the count.

## Possible attacks

- **Hits staged on many findings of one asset** still queue up behind one table: each entry overlaps the others, so the fixes are done one at a time while the hits go on. Before this change they also stopped every other task in `defence/`; now only work on that table and the prompt.
- **The asset's name comes from the findings file,** which is built from log lines. The kind must fit the pattern, so it cannot name a path outside `defence/policy_<name>.py`; a made-up kind gives an entry for a file that does not exist, which waits and holds only that name.
- **The prompt text is in every fix entry's scope,** on every asset: two fix entries on different assets still stop each other there.

## Still exposed

- An entry for an asset with no policy table names a file nobody has; `suite.fix_brief` refuses such a finding, so the entry cannot become a fix session until 7.1 makes the table.
- The scope is written in two files (`ops/queue_fill.py`, `suite/fix_brief.py`), held alike by a test, not by one definition.
- Next for this session, at Jessica's word: 5.4a, then the second half of 8.6b.

## Decisions

- **The table is named whether or not it exists.** The other way: no entry for an asset with no table, which would hide a hit on the real asset from the queue until 7.1. For Jessica to confirm.
- **A kind that is not a name gets no entry,** as a finding ID or asset that is not a name already gets none. For Jessica to confirm.
- **The constants are copied from the brief, not imported:** `ops/` would import `suite/fix_brief.py` and through it the log, the defence and the replay. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are" may say: a fix entry made by code claims the brief's three paths (`notes/jessica-6/t239-queue-fix-entry-scope.md`). The line "The proof": 1042 tests, 929 without the team tests (to be counted on `main`).
- `EXPOSURES.md`: under "Entries made by code (task 8.5d, t135)". In "The fix session's brief (task 5.3f, t188)", "Still exposed", the sentence "The entries `ops/queue_fill.py` proposes for a finding have the scope `defence/` whole, wider than the brief's" is no longer true.
- `DESIGN.md`: the three decisions, as "for Jessica to confirm"; if "Entries made by code (t135)" gives the fix entry's scope as `defence/`, that is no longer true.
- `FINDINGS.md`, "Commands" in `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
