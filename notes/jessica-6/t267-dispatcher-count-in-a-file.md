# t267: the dispatcher writes its run's count of sessions to a file each round, and the sentinel says once at 80% of the number and once when it is used up; Jessica's decisions of 2026-12-11 are recorded here

## Built or measured

- Not a numbered task of `PLAN.md`: the task the note of t247 proposed, asked for by Jessica 2026-12-11 ("built the dispatchers count file"), with "record the decisions in the repo".
- Changed `ops/dispatch.py` (nothing in `defence/`): each round of `run` writes `team_dispatch_run.json` beside the file of failed tries, in the Git folder the clone's checkouts share: how many sessions this run has started, how many it may start (`HARNESS_DISPATCH_SESSIONS`), and the time. The count that decides is still in memory; the file is a report. A file that cannot be written stops nothing. The read-only look writes none.
- Changed `sentinel/watchdog.py`: `dispatch_run` reads that file and gives the two numbers, or nothing when there is no file, it is damaged, no number is set, or it was last written more than 10 minutes ago (`RUN_STALE`): a run that has ended calls nobody. `team_status` carries it as `run`.
- Changed `sentinel/__init__.py`: two alerts, with the watchdog on: `dispatch-sessions` ("DISPATCHER AT 80%: this run has started 8 of the 10 sessions it may start …") and `dispatch-used` ("DISPATCHER STOPPED STARTING: this run has started all 10 of its sessions …"). Each said once per run; a run found already used up is the second only.
- Proof: `proof/test_watchdog.py` 3 new tests and one exact table changed; `proof/test_dispatch.py` 1 new test and one extended. Stand-in sessions and throwaway repositories.
- Reproduce: `uv run pytest proof/test_dispatch.py proof/test_watchdog.py` (about 35 seconds, no model, no cost). The sentinel and `ops.dispatch run` were not run. No real model, nothing spent.
- Also done at Jessica's word, outside the repository: two lines appended to `.env` on her laptop, without the file being opened or printed: `HARNESS_DISPATCH_MINUTES=30` and `HARNESS_DISPATCH_SESSIONS=10`; `uv run python -m ops.env` and `uv run python -m ops.dispatch` show both.

## Result

- 7 of 10: nothing. 8 of 10: one alert, not repeated hours later or at 9. 10 of 10: the second alert, once. A new run that comes to 8 again: said again.
- A run found at 3 of 3: one alert, "stopped starting", not the 80% line after it. A look that did not reach the ledger forgets nothing.
- Nine damaged or absent answers, a stand-in for text among them: no alert.
- With the file the dispatcher's own code writes: read as written; not read 10 minutes and a second later, nor when its time is in the future; six kinds of damaged file give nothing, and the read makes no file; with no number set, nothing.
- The session-number test of t247 now also reads the file: 3 of 3 after the third session, and 2 after a restart.
- The proof: 1123 tests, 1008 without the team tests, counted in the task folder (4 added to 1119 and 1004).

## Does not show

- A real dispatcher or the alert arriving in the channel.
- Anything about a dispatcher on another laptop: the file is on the laptop that runs it, so only a sentinel there sees it.
- What sessions cost: the number is still of sessions.
- That the two lines in `.env` are right for the event: 10 sessions of at most 30 minutes with one slot is at most about 5 hours per run.

## Possible attacks

- **The file is the sentinel's only word on it:** whoever can write it in the Git folder can raise either alert or keep both quiet; it cannot make the dispatcher start more, since the dispatcher never reads it.
- **A run restarted between two looks** that comes back to 80% before the sentinel has seen it lower is not said again: the 80% line was already said. The dispatcher's own line in its terminal is unchanged.
- **Restarting is still the lift,** and nothing records who did it (as t247).

## Still exposed

- With the sentinel not running, or the watchdog off, nobody is called; the dispatcher still stops at its number.
- A dispatcher that dies leaves its last count for up to 10 minutes; an alert in that time speaks of a run that is gone.
- Sessions are not dollars; `HARNESS_SPEND_CAP_USD` and both attack-side budgets are unset, at Jessica's word, until the asset and the event's budget are known.
- Decided and not yet done, both Jessica's to do or to say yes to: the owners file for the arena (decision 1 below) and the wording of hotfix step 4 in `CLAUDE.md` (decision 6 below; the proposed words are under "For the shared files").

## Decisions

Said by Jessica 2026-12-11. Her words on the nine suggestions the session had listed: "i agree with your suggestions".

1. **For the arena, a fix to the asset's policy file and the prompt text lands on the proof and `suite.fix_check`, with no owner's yes; the deploy stays a person's.** Confirmed by Jessica 2026-12-11. Not done: it is the owners file (`ops/team_owners.json`), which is hers to change, when the asset's policy file exists.
2. **`HARNESS_DISPATCH_MINUTES` is set: 30.** Confirmed by Jessica 2026-12-11; set in `.env` on her laptop.
3. **`HARNESS_DISPATCH_SESSIONS` is set: 10** (her choice of 5, 10, 20 or unset), **and the count is kept in a file so the sentinel can call at 80%.** Confirmed by Jessica 2026-12-11; set in `.env`, and built by this task.
4. **The service gets a hard spend cap (`HARNESS_SPEND_CAP_USD`); its value waits for the asset.** Confirmed by Jessica 2026-12-11 ("wait for the asset"). Unset today.
5. **One laptop, Jessica's, holds the service, the sentinel and the log,** so no findings file has to travel on the day; the open half of 8.3b is closed that way. Confirmed by Jessica 2026-12-11.
6. **During the arena the held-back check does not hold back a deploy;** it stays a person's command and is run when a second person is free. Confirmed by Jessica 2026-12-11. The rule's words in `CLAUDE.md` are not changed: proposed below for her yes. Her earlier open question, whether a session may run `suite.fix_check --held`, is answered by this: no, it stays a person's.
7. **`HARNESS_SENTINEL_REPRO_USD` is set once the asset is known.** Confirmed by Jessica 2026-12-11. Her decision of 2026-12-10 gives 0.25 until then; the session left it unset and asked which holds. For Jessica to say.
8. **The rest of 5.6 (skill writer, review step, measurement), 9.6 and 9.9 are parked until the asset is known.** Confirmed by Jessica 2026-12-11. So the owner of `skills/` and the format of a skill are not asked now.
9. **The choices made in this session's tasks stand as built.** Confirmed by Jessica 2026-12-11; that her sentence covers this ninth suggestion ("confirm the built choices in one go") is the session's reading, and she may say otherwise. They are the decisions marked "for Jessica to confirm" in the notes of t231, t233, t235, t239, t241, t243, t247, t249, t251, t253, t255, t257, t261 and t263, except "counted per run, in memory" of t247, which this task replaces with a file that reports.

Also said by Jessica 2026-12-11:

- **The attack-side budgets (`HARNESS_ATTACK_BUDGET_WRITER`, `HARNESS_ATTACK_BUDGET_FANOUT`) wait for the event's budget** ("wait"), as A15 says. The plan is a spend limit on the open-weight models' API.
- **Only Anthropic models are used for the defence.**
- **Agent sessions run on the paid plan where they can; the defended service and every call from code use the API key.** The dispatcher already keeps the key from its sessions. Not checked by the session: whether the session command's own dollar limit holds under a plan login.
- **Time and token spend are what she weighs first; protecting the asset is built when the asset is known.**
- Already gathered in t265: "jev" is a classifier; the corpus and 5.5b stay with her, built with another model.

Chosen in this task, for Jessica to confirm:

- **The file is a report and a restart still starts the count again.** The other way: the file is the count, it outlives the run, and a person resets it with a command.
- **A count last written more than 10 minutes ago is not read.**
- **The two alerts are said with the watchdog on only,** as the rest of what is read with the ledger.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": the dispatcher's count is in a file and the sentinel calls at 80% (`notes/jessica-6/t267-dispatcher-count-in-a-file.md`); the decisions of 2026-12-11 above, shortly; 8.3b: the transfer of a findings file is not needed (decision 5); 5.6, 9.6 and 9.9 parked until the asset is known. The line "The proof": 1123 tests, 1008 without the team tests.
- `DESIGN.md`: the decisions above as marked, under "Loops run by agents"; and where a decision of t231 to t263 is marked "for Jessica to confirm", it is now "Confirmed by Jessica 2026-12-11", with the one exception named in 9.
- `EXPOSURES.md`: under "A number of sessions per run of the dispatcher (t247)": "nobody is called when the number is used … because the count is in memory" is no longer true with the watchdog on. The four parts above belong there.
- "Commands" in `CLAUDE.md`, the line of `uv run python -m sentinel`, one more sentence: "With the watchdog on it also says once when a dispatcher on that laptop is at 80% of its number of sessions and once when it has started them all."
- **Proposed words for `CLAUDE.md`, hotfix step 4, for Jessica's yes; not written:** after "It must say FIX HOLDS ON HELD-BACK CASES." add: "During the arena this second check does not hold back the deploy: a person deploys once the first check and `suite.fix_check` pass, and the held-back check is run as soon as a second person is free. A line that says the fix does not hold sends the fix back to step 3." And "Then two checks, both before the deploy:" becomes "Then two checks, both before the deploy except as the second says:".
- `FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
