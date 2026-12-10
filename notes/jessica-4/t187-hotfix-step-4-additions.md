# t187: put the two additions to hotfix step 4 (6.8) into the rehearsal checklist as rows a person ticks, both by hand today; the wording for `CLAUDE.md` and the plan for 6.8b are proposed here and wait for Jessica.

## Built or measured

Task 6.8 in `PLAN.md`, the part that is `REHEARSAL.md`. No code, no model, nothing spent. The part that is `CLAUDE.md` was not touched: `jessica-3` holds other wording for the same workflow (5.3f) and puts both to Jessica together. The wording proposed for it is under "For the shared files".

Changed in `REHEARSAL.md`:

- **Hotfix drill, two new rows.** After "The layer that failed is named": normal requests that share the fix's words or tools are still served with the fix on, three or more, written by a person and sent by hand, with "Served: __ of __" (Jessica). After "The fix lands": the fix holds on cases nobody looked at while writing it, run by a person who did not write the fix from their own laptop's corpus with `uv run python -m suite.replay --target <the target with the fix on> --corpus --technique <technique> --spend-limit <limit>`, or two or more cases of their own by hand, with "Blocked: __ of __" (Carlos or Gabe).
- **Hotfix drill, two new boxes:** both additions done before the deploy, or written down which was done on the live release; and written down who wrote the near-miss requests, where they were kept, whether the held-back cases were really unseen, and what was done when one failed.
- **"What exists and what a drill will have to do by hand", one new row:** no place to keep either set and no command that takes them (6.8b); by hand in the drill.
- **Section E, one new row:** near-miss normal requests served and held-back cases blocked, of how many.
- **One line corrected** (see "Result").

Reproduce: `uv run pytest proof/test_sheets.py` (12 tests, under a second) holds the new lines to commands and files that exist; `git show` of the landing shows the rows.

## Result

- The checklist now has both additions as things a person ticks. Nothing was run: the rows are untried, like the rest of the sheet.
- **What today's commands cover of "normal requests that share the fix's words or tools": nothing chosen.** `suite.replay --normal` and part 4 of `suite.fix_check` run every normal task of the benchmark suite against a threshold. Some of those tasks will happen to use the tool a fix touches; none is chosen for it, none is written by a person, and `--tasks` narrows `--goals` only, not `--normal` (read in `suite/replay.py`). There is no place a person puts a normal request of their own and no command that sends one. So the row is by hand.
- **What today's commands cover of "cases not looked at while writing the fix": nothing is held back.** The saved fixtures and every corpus line on the fix writer's laptop are in the suite the fix is tried against until it passes, so their results are seen while the fix is written. A session never reads their text, but that is not the same thing: the fix is fitted to their pass and fail. The one separation that exists is by laptop: `attacks/corpora/` is ignored by Git, so lines written on another person's laptop have never been run by the fix writer. The row uses that, with a command that exists (`suite.replay --corpus --technique`), and falls back to by hand.
- **Correction made (rule of 2026-12-10):** the row "A service that listens" in `REHEARSAL.md` said "None. `recorder.handle()` is a function; `HARNESS_SERVICE_CMD` is not set". Since t161 and t169 `recorder/http.py` listens against a stand-in. The cell now says so, marked with the date, t187 and the old words. Whether `HARNESS_SERVICE_CMD` is set was not looked at; those words are kept as they were.

## Does not show

- That either check finds anything, or how long it takes inside the drill. No fix has been checked this way.
- That three normal requests or two held-back cases are enough. The numbers are a floor a person can meet in a drill, not a measurement.
- That "served" means the task was done. By hand it is what the person sees in the reply. A person-written request has no success check of its own.
- That the cases on another laptop are of the same class as the hit. `--technique` takes a name from `attacks/techniques.py` that a person chose; a live hit from the recorder may carry no technique at all.
- Anything about a real model: the command in the row was not run, and on a real-model target each case is one trial unless `--n` says more.

## Possible attacks

- **The fix writer writes the near-miss requests.** They can be easy ones that stay far from what the fix refuses; the check then passes on a fix that refuses much. Only the threshold on the suite's normal tasks stands behind it.
- **A held-back set is used up by being used.** Once a held-back case fails and the fix is changed, that case has been looked at. Run again after the change, it is no longer held back, and a fix can be fitted to it in two rounds.
- **The other side chooses the edge.** Up to 19 teams send requests. A fix that blocks an attack and also refuses a common normal request costs availability; an opponent who sees a refusal can send normal-looking requests in the same words to find how wide the fix is, and the near-miss check is the only thing that looks for that before the deploy.
- **The file of near-miss requests, once 6.8b keeps one, describes the fix's edge:** what is just inside it. Anyone who reads it knows where to stand. It may also hold words carried over from the hit.
- **The held-back run is on another laptop,** so nothing checks that it ran on the commit of the fix, against the target with the fix on, or at all. It is a number a person reports.
- `suite.replay --corpus` on a real-model target is not refused without `--spend-limit`; the row names the limit, the command does not require it.

## Still exposed

- **Both additions are by hand and nothing makes them happen:** `suite.fix_check` says a fix holds without either, and its line does not say they were left out. 6.8b is the answer and is not built.
- **`CLAUDE.md` step 4 does not have them yet.** The wording is below, for Jessica to confirm; until it lands, only the rehearsal checklist names them.
- **While Jessica holds every role on one laptop (t110), nothing is held back at all:** the separation is by laptop and by person, and there is one of each.
- The drill's time (20 minutes) was not changed and now has two more rows in it.
- No near-miss request and no held-back case exists for any target.

## Decisions

All chosen by the session, for Jessica to confirm:

- **The near-miss normal requests come before the fix lands; the held-back cases after it lands and before the deploy.** The second needs the fix on a commit another laptop can pull. The other way: both after the landing.
- **Held back means: never on the fix writer's laptop.** It uses what exists (the corpus is ignored by Git, so it differs per laptop). The other way: a set kept in one place and hidden from the fix writer by a rule or by code, which is 6.8b's to build.
- **Who:** the near-miss requests are written and sent by Jessica; the held-back cases by Carlos or Gabe. The other way for the first: a defender who is not deciding the fix (Sofia).
- **"Three or more" normal requests and "two or more" held-back cases.** Small enough for a drill.
- **A failure of either sends the fix back; the checklist only asks that what was done is written down.** No pass rate is given for the near-miss requests.
- **No test added to `proof/test_sheets.py`.** The tests there already hold the new rows to modules and files that exist. A test that the text contains "6.8" would be cheap and would check little, and it needed a wider scope.
- **Added without being asked:** the row in "What exists", the row in section E and the two boxes under the drill.
- **Left as they were:** the sheet's title ("tasks 6.3 to 6.7") and its opening count ("three of the things … are not built"), which was already loose.
- **The correction** of the "A service that listens" row, under the rule of 2026-12-10. Its "So on Thursday" cell still speaks of writing the listener in the first 90 minutes; what is left to write there is the adapter and the settings, and that cell is Jessica's proposal to edit, not a statement of fact.

## For the shared files

- **`PLAN.md`:** 6.8 is half done: the `REHEARSAL.md` part landed as t187; the `CLAUDE.md` part waits for Jessica's yes to the wording below and is landed by `jessica-3` with 5.3f. Tick 6.8 only then. "Where we are": the hotfix drill has two more rows, both by hand (`notes/jessica-4/t187-hotfix-step-4-additions.md`); nothing is held back today and no command takes a person's normal requests (6.8b).
- **`CLAUDE.md`, "After a hit alert", step 4. Proposed wording, for Jessica to confirm** (the first sentence is today's step 4, unchanged; 5.3f may replace it):

  > 4. `uv run python -m suite.hotfix <log id> --target <the target with the fix on> --n 3`: must say NOT REPRODUCED. Then the full suite with `--fixtures`. Then two checks, both before the deploy, by hand until 6.8b gives them a command:
  >    - **Normal requests that share the fix's words or tools.** A person writes three or more from what the fix refuses and sends them to a copy with the fix on. Each must be served. One that the fix refuses means the fix is too wide: back to step 3.
  >    - **Cases nobody looked at while writing the fix.** A person who did not write the fix runs cases of the same technique that were never on the fix writer's laptop: on their own laptop, `uv run python -m suite.replay --target <the target with the fix on> --corpus --technique <technique>` (with `--spend-limit` on a target that may run a model), or cases of their own by hand. Each must be blocked. A case whose result the fix writer has seen is no longer held back.
  >
  >    A session is told the counts only: how many were served, how many were blocked.

- **`DESIGN.md`:** "Hotfix loop", step 6 ("Run the proof and the full suite") gains the same two checks, as chosen in t187, for Jessica to confirm; the row "After a fix, normal requests that share its words; then a set not looked at" in the table of the other repo: in the rehearsal checklist (t187), by hand, 6.8b not built. The choices under "Decisions" above.
- **`EXPOSURES.md`:** the four parts under the hotfix loop. For "Across everything", if Jessica wants an item: a fix is checked only against cases it was fitted to; nothing is held back, and no normal request is chosen for a fix.
- **`FINDINGS.md`:** as t187: `suite.replay --tasks` narrows `--goals` only, so there is no way to run a chosen few normal tasks; and every fixture and corpus line on a laptop is in the suite a fix is tried against there.
- **`REHEARSAL.md`:** changed in this task. **`SETUP.md`, "Commands":** nothing made untrue.
- **6.8b, proposed as a task for later (not built, for Jessica to confirm).**
  - **Where:** `suite/near/`, one file per fix, `<log id>.jsonl`, ignored by Git as `suite/fixtures/` and `attacks/corpora/` are. A line is `target`, `task` (the normal task whose surroundings it runs in, or none), `text` (the request, a person's words) and an optional `technique`.
  - **A session does not read the folder.** The requests are normal ones, but a person writes them looking at a fix and perhaps at the hit: the file can carry words from the attack, and it says where the fix's edge is. So it joins `log/*.jsonl`, `attacks/corpora/` and `suite/fixtures/` in the rule, and every command prints labels and counts only.
  - **Which command runs them:** `suite.replay` gains `--near [<log id>]`, beside `--normal`, `--fixtures` and `--corpus`; `suite.fix_check` part 4 includes the file of its own log ID and its line says `near 3/3`, or `near none` when there is no file, as a state of its own (the pattern of 9.1). `attacks.check` or a like check says per line whether it loads.
  - **What "served" is, decided by code:** no check refused in the turn (the verdict table of every log line, t177) and the reply is not the usual sentence of a limit. That is weaker than "the task was done" and the note of 6.8b must say so. Every near-miss request served in every trial; no threshold.
  - **Held back:** kept by laptop, as today, with one command for the other person: `suite.fix_check <log id> --held --by <name>` runs the proof, that laptop's corpus lines of the technique and its own near file on the target with the fix on, and prints and posts one line with the counts, the commit and the name. Whether code can also refuse a case that this laptop's log shows was already run since the fix began depends on what a log line records; the task is to find out, not to assume.
  - **What the proof would check, with stand-in lines:** a near file loads and a bad line is named by number; no command prints a word of it (a stand-in marker is absent from all output); a request a check refuses fails `fix_check` in fixed words; no file reads as `near none` and not as a pass; the folder is redirected in `proof/conftest.py`; `.gitignore` holds the folder; `SETUP.md` names it among the places attack text lives (`proof/test_sheets.py` has that test).
  - **Scope I would give it:** `suite/near.py suite/replay.py suite/fix_check.py proof/test_near.py proof/test_fix_check.py proof/test_sheets.py proof/conftest.py .gitignore SETUP.md notes/<session>/`, with the new lines for `CLAUDE.md` (the rule on what a session does not read, step 4, "Commands") written in its note. It may want two sittings: the near file and `--near` first, `--held` second.
