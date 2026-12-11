# t243: the sentinel calls a person when a loop is at 80% of its budget and again when it is used up, for the attack side's loops and its own reproductions

## Built or measured

- Task 8.6b of `PLAN.md`, second half (the first, the empty queue, is t154). A7 is confirmed. After 5.3d (t183) and 5.4a (t241).
- Changed `sentinel/watchdog.py` (nothing in `defence/`): `budget_status` reads the attack side's budget (`attacks/budget.py`) without its lock and makes no file; `budget_levels` says which loops are at 80% or more of a budget and which have used it up. It trusts nothing in what it is handed: a loop whose numbers are not numbers is left out.
- Changed `sentinel/__init__.py`: three alert kinds.
  - `loop-budget:<loop>`: "BUDGET AT 84%: the fanout loop has used … At 100% it is refused.", with the setting's name and the reset command.
  - `loop-used:<loop>`: "BUDGET USED UP: the fanout loop has used … and is refused from here on."
  - `loop-budget-unreadable`: the budget file is damaged, or a budget setting is badly written, so every attack loop is refused. Raised only when some loop has a budget or a setting is badly written.
  - The first two are said once each, not once per cooldown, until the loop has been under 80% again (as the empty queue is). A loop that goes straight past 100% is one alert, "used up".
  - The loops: `writer` and `fanout` from the attack side's file, and `reproduction`: what this sentinel's own reproductions have spent in the cooldown against `HARNESS_SENTINEL_REPRO_USD`.
  - **It runs on every look, with or without the watchdog's setting:** it reads a local file and no ledger. A loop with no budget set is not called.
  - The look's report gains `loops_at_80_percent_or_more` and `attack_budget_readable`.
- Proof: `proof/test_watchdog.py`, 6 new tests. Stand-in values; no model, no network.
- Reproduce: `uv run pytest proof/test_watchdog.py` (about 4 seconds, no model, no cost). The sentinel was not run: a look from a session can post to the real channel. No real model was run and nothing was spent.

## Result

- A loop at 70% and a loop with no budget: no alert. At 80%: one alert, with "8 of 10 attempts, $1.00 of $5.00". Two looks an hour apart at 90%: no second alert. At 100%, five seconds later: "BUDGET USED UP", once. After a reset and a rise to 80% again: said again.
- A loop found at 104% of its dollars and 1% of its attempts: one alert, "used up"; the unit nearest its number decides. Back at 90%: nothing; used up again: said again.
- With the real reader, a real budget file counted to 4 of 5 attempts, and no watchdog setting: one alert, the ledger never read, and no file or lock made by the read.
- An unreadable budget with no loop set: no alert. With one set, or a setting badly written: one alert per cooldown. A reader that raises: the look goes on.
- A status holding a stand-in for text as a loop's name, a count and a limit: nothing of it in any alert; the one loop whose numbers were numbers is named by a hash.
- The sentinel's own reproductions at $0.21 of $0.25 in the cooldown: "BUDGET AT 84%: the reproduction loop …", once; at $0.26: "USED UP"; after the cooldown: nothing, and said again the next time. A budget of 0 has no share.
- The proof: 1068 tests, 955 without the team tests, counted in the task folder (6 added to 1062 and 949).

## Does not show

- An alert from a real loop: no attack loop exists yet (5.4b, 5.5b), so the attack side's counts only move in tests.
- The reproduction case end to end: the amounts spent were written into the sentinel's state file by the test, not made by staged hits and reproductions.
- That the alert reaches Discord: the push was a stand-in, and the sentinel was not run.
- That 80% is the right moment: with a small budget, 80% and 100% can be one attempt apart.
- Anything about the dispatcher's sessions or the fix check: they have no budget to be at 80% of.

## Possible attacks

- **Silence by keeping a loop just under 80%** is not an attack on us; the other direction is: whoever can make our loops spend (hits elsewhere that start replays, hits here that start reproductions) can bring a loop to 80% and to 100%, each once, and the loop then stops. The alert is said once, so it cannot be used to flood the channel; a loop that swings across 80% again and again is said each time it comes back.
- **The file tells the sentinel what to say.** The counts are read from `state/attack_budget.json`; whoever can write it can raise or silence these alerts. Only numbers and loop names (through the label rule) reach the text.
- **A reset silences nothing for long but does hide the first run:** after a reset the "said once" memory is cleared at the next look only; a reset and a refill between two looks is never seen as "under 80%", so the second time is not said. The reset itself is recorded in the budget file.
- **The alert names a command a person runs** (`attacks.budget reset`); a steered reader could be nudged to run it. It refuses outside a person's terminal.

## Still exposed

- "Said once" is kept in the sentinel's state file on one laptop; a new state file says everything again, once.
- With the sentinel not running, nobody is called: the loop still refuses at its budget (t241), which is the part that matters.
- One laptop's budget file only: the fan-out on another laptop is not seen from here.
- A7's list is now built but for "a request for something only a person does", which the watchdog covers through a landing that waits for an owner; nothing else of that kind is read.
- The dispatcher's sessions still have no budget (item 14 of "Across everything").

## Decisions

- **On every look, not only with the watchdog switched on:** it reads no ledger and costs nothing. The other way: behind `HARNESS_WATCH_TASK_MINUTES`, as the rest of 8.6. For Jessica to confirm.
- **Two alerts per loop, at 80% and at used up, each said once.** A7 names 80% only. The other way: 80% only, or once per cooldown while it lasts. For Jessica to confirm.
- **The sentinel's own reproductions are a loop here too,** with the cooldown as its period. For Jessica to confirm.
- **A loop with no budget set is not called,** though it refuses everything: that is the state before the event. For Jessica to confirm.
- **No new setting.** The 80% is a number in code (`WARN_AT`), the same in `attacks/budget.py` and `sentinel/watchdog.py`, held alike by a test.

## For the shared files

- `PLAN.md`: tick 8.6b, and 8.6 with it if nothing else of A7 is to be built. "Where we are": the watchdog calls for a loop at 80% of its budget (`notes/jessica-6/t243-watchdog-loop-budget.md`). The line "The proof": 1068 tests, 955 without the team tests.
- `EXPOSURES.md`: under "The queue in the watchdog (task 8.6b, first half, t154)", or a new section beside it for the second half. In "Reproductions started by the sentinel (t183)", "Still exposed", "The alert at 80% of the budget (8.6b) is not built" is no longer true. In the new section of t241, "The sentinel does not alert on it yet" is no longer true.
- `DESIGN.md`: the decisions above, as "for Jessica to confirm", under the watchdog (A7).
- `FINDINGS.md`: nothing measured.
- "Commands" in `CLAUDE.md`, the line of `python -m sentinel`: it may add "On every look it also reads the attack side's budget file and alerts once when a loop is at 80% of its budget and once when it is used up; with a budget set, a look from a session can post that too."
- `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
- No correction was made to another record.
