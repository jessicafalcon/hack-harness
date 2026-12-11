# t247: one run of the dispatcher starts at most `HARNESS_DISPATCH_SESSIONS` sessions, when that is set, and then starts nothing more until a person starts it again

## Built or measured

- Not a numbered task of `PLAN.md`: item 14 of "Across everything" in `EXPOSURES.md` ("agents started without a person spend without a cap of their own"), as far as the dispatcher goes; asked for by Jessica 2026-12-11.
- Changed `ops/dispatch.py` (nothing in `defence/`): a new setting, `HARNESS_DISPATCH_SESSIONS`, a whole number from 1 to 500. With it set, one `run` starts at most that many sessions, second tries and gatherings included. Then it says so once, opens no task for a session it will not start, goes on looking after what it has running, and starts nothing more. The count is in memory: a person who stops `run` and starts it again gives it the number again. **Unset, nothing is counted against and it behaves as before.**
- The read-only command (`uv run python -m ops.dispatch`) says the number, or "NO NUMBER SET".
- The setting is in `.env.example`, `ops/env.py` and among those the proof ignores (`proof/conftest.py`); a session does not inherit it (no `HARNESS_` setting is passed on).
- Proof: `proof/test_dispatch.py`, 4 new tests, on throwaway repositories with a stand-in for the session. No agent was started.
- Reproduce: `uv run pytest proof/test_dispatch.py` (about 25 seconds, no model, no cost). `ops.dispatch run` was not run: it is a person's. No real model was run and nothing was spent.

## Result

- With the number 3 and two slots: the first round starts two sessions; both end without landing; the second round starts one second try and says "this run has started its 3 session(s) … though 2 entries are ready", with no task opened for the other slot. Three more rounds start nothing and do not say it again. A new dispatcher on the same repository starts two again.
- With the number 1 and a session that lands: the landing is seen and reported, nothing more is started, and an hour later the round says nothing.
- A gathering counts as a session.
- Five badly written values are each an error that names the setting.
- The proof: 1072 tests, 959 without the team tests, counted in the task folder (4 added to 1068 and 955).

## Does not show

- **What a session costs.** The number is of sessions; one session can spend a little or a great deal, and `HARNESS_DISPATCH_MINUTES` is the only other limit on it. The dispatcher still does not know or record cost.
- A real run of the dispatcher with the number set: stand-ins only.
- Anything about sessions a person starts, or about a second dispatcher on another laptop: each run has its own number.

## Possible attacks

- **Restarting is the lift,** and nothing records it: a script that restarts `run` gives it the number again. `run` refuses outside a person's terminal, which is the same check as elsewhere and asks for a terminal, not a person.
- **Using the number up:** whatever makes sessions end without landing (a queue entry that cannot be done, a provider refusal) spends the number on second tries, and the work that matters is then not started. Two tries per entry bounds it per entry.
- **Leaving it unset** is the default: the exposure is closed only where a person sets the value.

## Still exposed

- No value is set anywhere, and unset means no limit: item 14 of "Across everything" holds until a person sets `HARNESS_DISPATCH_SESSIONS` on the laptop that runs the dispatcher.
- Nobody is called when the number is used: the line is printed in the dispatcher's terminal only. The sentinel's alert for a loop at 80% of its budget (t243) does not read it, because the count is in the dispatcher's memory. To alert on it the count would have to be in a file.
- Sessions are not dollars.

## Decisions

- **Unset means no limit, as before.** The other way: a default number, which would stop a running workflow at a value nobody chose; A15 leaves the values to Jessica. For Jessica to confirm.
- **Counted per run, in memory,** so a restart by a person is the lift and no reset command is needed. The other way: a count in a file that outlives the run, with a person's reset, which the sentinel could then alert on. For Jessica to confirm.
- **Sessions, not money or tokens:** the dispatcher knows nothing else. For Jessica to confirm.
- **Second tries and gatherings count.** For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": the dispatcher has a number of sessions per run, off until set (`notes/jessica-6/t247-dispatcher-session-number.md`). The line "The proof": 1072 tests, 959 without the team tests.
- `EXPOSURES.md`: under "The dispatcher (task 8.5b …)"; its "Still exposed" says "no spend cap on dispatched sessions (A15 not built)": there is now a number of sessions per run, off until set, and still no cap in money. Item 14 of "Across everything" is Jessica's to change; this note does not go against it while the setting is unset.
- `DESIGN.md`: the four decisions, as "for Jessica to confirm", beside A15.
- "Commands" in `CLAUDE.md`, the line of `ops.dispatch`: it may add "With `HARNESS_DISPATCH_SESSIONS` set, one `run` starts at most that many sessions and then starts nothing more until a person starts it again."
- `SETUP.md`, `REHEARSAL.md`, `FINDINGS.md`: nothing.
- A task that may be wanted, not started: the count in a file, so that the sentinel can alert at 80% of it (scope `ops/dispatch.py sentinel/watchdog.py sentinel/__init__.py` and their proof files).
- No correction was made to another record.
