# t110: The owners table names Jessica for every path again, at her word, so her sessions land everywhere without waiting while she builds alone and takes her teammates' roles

## Built or measured

No task in `PLAN.md`; asked for by Jessica on 2026-12-10. `ops/team_owners.json`: every entry of `owners` is `jessica`, as it was before the hand-over of 8.2 (t67). `from_thursday` is unchanged and still holds the split by person (Sofia: `targets/`, `recorder/`, `sentinel/`, `ops/` but for the team files; Carlos: `attacks/`, `fanout/`). The file's own note says why and how to hand over again. Opened as `jessica-2` because `jessica-1` holds t108 (the halt), which was waiting for an approval under Sofia's name.

To reproduce: `uv run pytest proof/test_team_git.py -k owners`. No model, nothing spent.

## Result

A landing by a session of Jessica's that changes `ops/`, `sentinel/`, `recorder/`, `targets/`, `attacks/` or `fanout/` no longer waits for anyone. The proof passes (the test of the real owners file holds both tables to the same paths and holds `from_thursday` to the split). The owners are read from the head of the line, so this takes effect for every landing after this one, t108 included.

## Does not show

- That approval by an owner works between real laptops and real people: it has run with one person at one laptop only (t70, t78, t91).
- Anything about a session of Sofia's, Carlos's or Gabe's. With this table a `sofia-1` landing that touches any owned path waits for Jessica.

## Possible attacks

- With one owner, the review by a second person is gone: a session of Jessica's can change the service's limits, the sentinel, the recorder and the deploy script and land with the proof as the only check. That is the state the repo was in until 2026-12-10.
- The table is one file a `jessica` session can change without approval, in either direction. The audit replays each landing against the owners file of the head before it, so a change of owners is in the history, not hidden.

## Still exposed

- **Every path is Jessica's again: nothing a `jessica` session lands waits for a second person.** Handing over again is one small task (replace `owners` with `from_thursday`) and is for when the teammates' laptops are set up.
- `CLAUDE.md` step 5 and `SETUP.md` still say Sofia and Carlos own their folders; that is untrue until the hand-over is made again.

## Decisions

- The owners table goes back to Jessica for every path until the team is set up, in place of her typing approvals under a teammate's name. Confirmed by Jessica 2026-12-10 ("yes").
- She builds alone and takes her teammates' roles on her own laptop to check the build, then the team rehearses. Confirmed by Jessica 2026-12-10 (her own words).
- Chosen in the task, for Jessica to confirm: `from_thursday` kept as it is, so the hand-over is the same one-line change as before; no change to A4 (the narrower table she confirmed for later, task 8.9), which is a different table from both of these.

## For the shared files

- **`PLAN.md`:** nothing to tick. "Where we are" should say: since t110 (2026-12-10) the owners table names Jessica for every entry again, at her word; she builds alone and takes her teammates' roles on her laptop; the split by person is kept as `from_thursday`; lines that say a `jessica-1` change on Sofia's or Carlos's paths waits for their `approve` do not hold until the hand-over is made again. 8.9 (the narrower table) then starts from `from_thursday`.
- **`DESIGN.md`:** under "Working together", the decision above with its date.
- **`EXPOSURES.md`:** the four parts under the section for approval by the owner.
- **`CLAUDE.md`, step 5:** the sentence "Since 2026-12-10 the folders are handed over: Sofia owns … Carlos owns … Jessica owns …" is untrue for now: every owned path is Jessica's until the hand-over is made again.
- **`SETUP.md`:** where it says whose folders are whose, the same.
