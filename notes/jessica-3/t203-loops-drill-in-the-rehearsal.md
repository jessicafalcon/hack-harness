# t203: the rehearsal checklist has a loops drill in three parts, each timed in seconds by a person: a session halted from another laptop, a task left until the watchdog calls, and a planted hit followed to READY TO DEPLOY and to deployed; nothing was run.

## Built or measured

Task 6.9 in `PLAN.md`. `REHEARSAL.md` only: no code, no model, nothing spent, and the sentinel was not run.

- **Section D, a new drill, "Loops drill (6.9)":**
  1. A session halted from another laptop: the halt, the hook's refusal, the session saying it is halted, `status` on a third laptop, the lifting. Seconds from the halt.
  2. A task left past its time: the claim, the limit, the alert in the channel, a person taking it, what was done. Seconds from the claim.
  3. A planted hit: the hit alert, the second alert with the reproduction, a fix in a task folder, the line of `suite.fix_check` saying READY TO DEPLOY, the two checks of 6.8, the deploy, the attack sent again. Seconds from the hit.
- Seven boxes of things to write down, under the three parts.
- **"What exists", one row:** each part is built and none has been run across two laptops or on a live release.
- **Section E, one row:** the four numbers of the drill.
- The heading of section D no longer says "three".

Reproduce: `uv run pytest proof/test_sheets.py` (12 tests, under a second) holds the new lines to commands and files that exist.

## Result

- The checklist names every step of the three loops with a command that exists, and a blank for its seconds. The plan asked for two lines; the three parts are three tables, because each has its own time zero.
- Nothing was run: the rows are untried, like the rest of the sheet.
- Two blanks are Jessica's: the watchdog's minutes for the drill, and whether the sentinel starts the reproduction on Thursday and with what budget.

## Does not show

- Any time. The "about 17 seconds" beside the hook's refusal is what `CLAUDE.md` says of the hook, not a measurement across laptops.
- That part 3 can be done without a person between the hit and READY TO DEPLOY: nothing starts a fix session (t188), so a person does; and the two checks of 6.8 and the deploy are a person's by rule.
- That the drill fits in the run: no minutes are given for it, and the attack phase already holds the hotfix drill and the failure drill.
- Anything about a real model or the asset.

## Possible attacks

- **The drill shows the other side nothing, but the loops it rehearses are driven by what the other side sends:** a hit starts a reproduction that spends, an alert, and perhaps a fix session. An opponent who sends many hits of unknown origin makes each of those happen; the budgets and cooldowns of t183 bound the spend, nothing bounds the people's attention.
- **A halt is any person's to give, from any laptop with the repo and a login.** The drill uses it as intended; a stolen login stops every session.
- **Part 2 leaves a claim open on purpose.** If it is a real scope and the alert does not come, those paths stay held until someone looks.

## Still exposed

- **None of the three loops has been run end to end: not across two laptops, not on a live release, not with a fix session.** The drill is where that is first seen.
- No minutes are set for the loops drill and no place in the four hours; part 3 can share the hotfix drill's hit, parts 1 and 2 cannot.
- The sheet's title still says "tasks 6.3 to 6.7", and "Each drill is … written up as one entry in `FINDINGS.md`" now covers four drills.
- With `HARNESS_WATCH_TASK_MINUTES` set small for the drill, every other open task alerts at that limit too.
- While Jessica holds every role on one laptop there is no "another laptop": part 1 needs a second clone at least (as 8.2 used).

## Decisions

Chosen by the session, for Jessica to confirm:

- **One drill in three parts with a table each,** not the two lines the plan names. The other way: two rows in the hotfix drill's table.
- **Part 3 may use the hotfix drill's own hit,** timed in seconds beside the hotfix drill's steps. The other way: a second hit.
- **Part 3 runs to "deployed and the attack sent again",** with the two checks of 6.8 inside it, since `CLAUDE.md` puts them before the deploy.
- **No minutes given to the drill** and section C's table left as it is: the times are hers.
- **The watchdog's number for the drill is her blank;** 3 is suggested in the row.
- **Added without being asked:** the row in "What exists", the row in section E, the seven boxes, the new heading of section D.
- **Left as they were:** the sheet's title and the sentence "Each drill is timed by a person…".

## For the shared files

- **`PLAN.md`:** tick 6.9 (t203). "Where we are": the rehearsal checklist has a loops drill in three parts, timed in seconds, untried (`notes/jessica-3/t203-loops-drill-in-the-rehearsal.md`). Nothing is left on the list Jessica gave `jessica-3` on 2026-12-10 (9.1, 5.3d, 5.3f, 8.8, 8.9, 6.8, 6.9).
- **`EXPOSURES.md`:** the four parts under the rehearsal's section.
- **`DESIGN.md`:** the decisions above, as "for Jessica to confirm", under "Rehearsal".
- **`FINDINGS.md`, `CLAUDE.md`, `SETUP.md`:** nothing. **`REHEARSAL.md`:** changed in this task.
