# t251: the model of the team rules has the case of a dispatched session and the rules file, an invariant of its own for it (I12), and the rule left out as a counterexample

## Built or measured

- Not a numbered task of `PLAN.md`: the gap the note of t217 named ("the model … has no numbers from 11 up, so it does not exercise the new case"), asked for by Jessica 2026-12-11.
- Changed `suite/team_model.py` (nothing in `defence/`):
  - `DISPATCHED`: two sessions of one person, `B-1` (she started it) and `B-11` (the dispatcher did), the rules file `CLAUDE.md` owned by B, one path nobody owns, one approval allowed.
  - **I12**, a new invariant of a landing: a change to the rules file by a dispatched session has the yes of the file's owner for exactly that change. It is written with `owner_of` and `dispatched`, not with `approvers_needed`, so it does not move if that function is changed; it is asked before I10.
  - A new left-out rule, "rules file not held from a dispatched session": the owners asked as before t217, never about a session of their own.
- Changed `suite/team_count.py`: the case is one more row of the table, and the left-out rule prints its counterexample.
- Proof: `proof/test_team.py`, 3 new tests (two of them among the slow team tests).
- Reproduce: `uv run pytest proof/test_team.py` (about 11 seconds, no model, no cost). For the full size: `uv run python suite/team_count.py`, which now takes about 26 seconds longer; I ran its new row and its new counterexample by themselves, not the whole command.

## Result

- **t251a, the full size** (two sessions of B, the rules file and one free path, two tasks, crashes and take-overs on, one approval): 357,116 states and 2,865,740 steps, no invariant broken, no state stuck, 26 seconds. 29,024 states where a holder cannot land by its own steps alone: with an owner in the model a landing can wait for a yes; I did not check that every one of them is that wait.
- In the smaller search of the proof (no crash, no take-over): a change to the rules file by `B-11` does land, always with B's approval of that task on the ledger; the same change by `B-1` lands with no approval at all.
- **The rule left out:** broken in 4 steps, 447 states visited: `B-11` claims `CLAUDE.md`, writes it, proves, lands: "I12 t1, by the dispatched session B-11, changed the rules file without B having approved that change".
- With the clause taken out of `team.approvers_needed` itself (as it was before t217), the rules as written break I12: the invariant does not lean on the function it checks.
- The proof: 1080 tests, 965 without the team tests, counted in the task folder (3 added to 1077 and 964).

## Does not show

- Anything about `land`'s other check, in `ops/team_cli.py` (t209): a dispatched session's change to `CLAUDE.md` above "Commands" is refused by name there. The model knows paths, not what a file holds, so that rule is outside it.
- Anything beyond the bounds: two sessions, two paths, two tasks, one approval. A second person, or a dispatched session of someone who does not own the file, is not in this case (the ledger's unit tests have `sofia-11`).
- That the number 11 is the dispatcher's first slot everywhere: `proof/test_dispatch.py` holds that.
- The whole of `suite/team_count.py` was not run after the change.

## Possible attacks

- **A session that names itself below 11.** The rule turns on the session's name, and a name is what the session is given: a dispatched session started under `B-3` would be read as one B started. The dispatcher sets the name; nothing in the ledger ties a name to who started the process. The model shows the rule holds for the names as given, not that the names are true.
- **The owner of the rules file is whoever the owners table says.** With no entry for `CLAUDE.md` the invariant asks nothing; the table is itself an owned file.

## Still exposed

- The name is the only thing that tells a dispatched session from a person's.
- The rule of t209 (by name, in the command) has no model.
- **A correction to what I told Jessica in this session:** I reported twice that a gathering by `jessica-6` changed `CLAUDE.md` and "did not wait for an approval", as a possible gap. It is the rule as written: an owner's own session with a number below 11 is not asked (`team.approvers_needed`; t217). Nothing is wrong there.

## Decisions

- **A new invariant, I12, beside I10,** and not only a new size for I10: I10 is stated with the function it checks. For Jessica to confirm.
- **The left-out rule keeps the other owners** and drops only the session's own person. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": the model of the team rules has the dispatched case (`notes/jessica-6/t251-model-dispatched-approval.md`). The line "The proof": 1080 tests, 965 without the team tests.
- `EXPOSURES.md`: under "An owner's yes for a dispatched session's change to the rules file (t217)": if it says the model does not exercise the case, that is no longer true. The four parts above belong there.
- `FINDINGS.md`: t251a, with `uv run python suite/team_count.py` (the new row) and its numbers; if F34 or a later item gives the list of invariants as I1 to I11, there is now I12.
- `DESIGN.md`: the two decisions, as "for Jessica to confirm"; if "Working together" lists the invariants, I12 belongs there.
- "Commands" in `CLAUDE.md`: the line of `suite/team_count.py` says "about 4.5 minutes"; it is now about 5.
- `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
