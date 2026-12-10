# t183: With a budget set, the sentinel runs the reproduction of a hit itself and sends the result as a second alert; off until the setting is set

## Built or measured

Task 5.3d in `PLAN.md` (decision A9). Opened as t181 and released before any change, to add `sentinel/repro.py` to the scope. Model-free; no real model, nothing spent.

- **The setting:** `HARNESS_SENTINEL_REPRO_USD`, dollars per cooldown. Unset or `off`: nothing changes, the hit alert names the command for a person. `0`: targets that run no model only. In `.env.example` and `ops/env.py` (plain); not in the list of `ops/deploy.py`, since the sentinel is not part of a release.
- **`sentinel/repro.py` (new):** the one place in `sentinel/` that starts a process. One fixed command, `python -m suite.hotfix <log id> --n 1`, with `--spend-limit <what is left>` when something is left, a time limit of 120 seconds, and only the exit code and four numbers read from what it prints. A log ID that does not look like one, or starts with `-`, is never put in the command.
- **`sentinel/__init__.py`:** a look delivers its alerts first. Then, for each hit alert it has just delivered, it runs the reproduction of that alert's first log ID and raises a second alert, `reproduction:<asset>`: REPRODUCED, NOT REPRODUCED or REPRODUCTION DID NOT RUN, with hits, trials and dollars, and for the last one why (budget, stopped after 120 seconds, a trial did not run, refused, could not be run). The hit alert then says the result follows in place of naming the command. What reproductions cost is kept in the sentinel's state file and added up over the cooldown.
- **Proof:** `proof/test_sentinel_repro.py`, 19 tests; one test of `proof/test_sentinel.py` changed (the sentinel may start one fixed command, in one file, and nothing else).

Reproduce: `uv run pytest proof/test_sentinel_repro.py` (about 3 seconds), then `uv run pytest`.

## Result

- End to end with the real command on a target that runs no model (`agentdojo:banking:replay-attack`, one hit written with source `recorder`, budget 0): one look sends the hit alert and then "REPRODUCED … 1 hit(s) in 1 trial(s), $0.0000"; the fixture is saved; the reproduction's own log line (source `hotfix`) raises no alert at the next look.
- On stand-ins for the command: each outcome gives its sentence; a runner that raises or answers with something else is "did not run" and the look goes on; 30 hits on one asset inside a cooldown are one reproduction; a hit alert that was not delivered starts none, and it starts when the alert goes out; a result that could not be delivered waits and is not run again.
- The budget on stand-ins: with $0.25 and runs of $0.10 the limits given are 0.25, 0.15, 0.05, 0; a run leaves the sum after one cooldown.
- With nothing left the command is run with no limit, and `suite.hotfix` itself refuses a target that may run a model; that refusal is reported as the budget.
- **Found while testing:** the pattern for a log ID in `suite/hotfix.py` accepts a string that starts with `-`, such as an option's name. The runner here refuses it; `suite/hotfix.py` is unchanged (out of scope).
- The proof: 947 tests (928 before); without the team tests 838.

## Does not show

- A reproduction on a real model, or on the real asset: none was run. What one costs and how long it takes are not known; 120 seconds and $0.25 are not measured against anything.
- That a reproduction on the real asset is safe to repeat: it sends the request through the adapter again.
- That the result alert reaches Discord: the push was a stand-in.
- That one trial tells anything on a real model. NOT REPRODUCED from one trial says little, and the alert says so.
- Anything about the fix session (5.3f) or the alert at 80% of a budget (8.6b): not built.

## Possible attacks

- **Making us spend.** The other side can cause hits. Each asset's hit alert starts one reproduction per cooldown, and all of them share the budget: with the default cooldown and $0.25 that is at most $1.50 an hour, and more only by the cost of one run that goes over its limit before it is stopped.
- **Making us repeat the damage.** A reproduction sends the attack to the asset's adapter again. If the adapter for the real asset talks to the live system or to anything with lasting state, every hit is done a second time by us.
- **Holding the sentinel.** A request that makes the reproduction slow keeps the look from returning for up to 120 seconds per hit alert; with several assets that adds up, and "down" or the spend cap is not seen meanwhile.
- **Sending the request to the provider again.** A hit whose text the provider's safeguards act on is sent a second time under our key.
- **Using up the budget early,** so that the hit that matters is "did not run". The alert says so and names the command for a person.
- **The log ID.** It is the one thing from a log line that reaches a command line. It must match letters, digits, `_` and `-`, not start with `-`, and is one argument of a list (no shell).
- **The command's output** is read for four numbers by one pattern; a line of the same shape printed earlier by something the command loads would be read in its place. Text is never passed on.

## Still exposed

- **Off until `HARNESS_SENTINEL_REPRO_USD` is set in `.env` on the laptop that runs the sentinel; nothing checks that it is. No reproduction has been started by a real sentinel.**
- **The money a reproduction spends is not in `state/spend.json`:** the spend cap and the spend alarm do not see it. Only the sentinel's own sum per cooldown bounds it.
- **A look waits for its reproductions** (120 seconds each at most). Other alerts of that look have gone out; the next look is late.
- A run stopped at the time limit is counted as its whole limit; a run that overspends its limit is counted as what it reports.
- Only the first log ID of a hit alert is reproduced; the others wait for a person.
- The fixture is saved into `suite/fixtures/` of the checkout the sentinel runs in, and the reproduction writes log lines there too.
- The alert at 80% of the budget (8.6b) is not built.
- `suite/hotfix.py` still accepts a log ID that starts with `-`.

## Decisions

- **Confirmed by Jessica 2026-12-10 ("ok to the choices"):** every choice listed under "Decisions" in `notes/jessica-3/t177-verdicts-in-the-log-line.md`. Carried into `DESIGN.md` by the gathering t179, at her word in the same message.
- Confirmed by Jessica 2026-12-10 before this task (A9, A15): the sentinel starts the reproduction, $0.25 per cooldown until the asset is known.

Chosen in the task, for Jessica to confirm:

- **Two alerts, not one:** the hit alert goes out at once and the result follows, so that the hit is not held back by up to two minutes. The other way: one alert, sent after the reproduction.
- **The look waits for the reproduction,** with a limit of 120 seconds. The other way: start it and pick the result up at a later look.
- **A process of its own,** not a call inside the sentinel, so a reproduction that hangs or breaks leaves the sentinel there.
- **One reproduction per delivered hit alert, of its first log ID, one trial.**
- **One budget for all assets,** summed over the last cooldown, kept in the sentinel's state file.
- **`0` means free targets only,** and with nothing left the command is still run without a limit, so that `suite.hotfix` stays the one place that says which targets cost money.
- **A timeout counts as the whole limit spent.**
- **The setting is not added to `RUNNER_ONLY` in `proof/conftest.py`:** no test reads it from the environment, so it changes no test's result.
- **The test that the sentinel can change nothing** now allows `subprocess` in `sentinel/repro.py` alone, once, with the command fixed.

## For the shared files

- **`PLAN.md`:** tick 5.3d (t183). "Where we are": 5.3d is done; with `HARNESS_SENTINEL_REPRO_USD` set the sentinel reproduces the first log ID of each delivered hit alert and sends the result as a second alert; off until set; never run on a real model; note `notes/jessica-3/t183-sentinel-starts-reproduction.md`. 8.6b now waits only for 5.4a. The building task left for a session a person starts is 9.2.
- **`EXPOSURES.md`:** a new part under "The sentinel: the read side" with the four parts above. "Across everything": one item, if she wants it: money spent by a reproduction is outside the spend cap.
- **`FINDINGS.md`:** under t183: the end-to-end result on the scripted target, and that the log ID pattern of `suite/hotfix.py` accepts a leading `-`.
- **`DESIGN.md`:** "Hotfix loop", the paragraph "Changed again 2026-12-10 (A9 …) Not built yet (task 5.3d)": it is built (t183), off until set. "Sentinel (decided: alert only)": it now starts one command when a budget is set. The decisions above as "for Jessica to confirm".
- **`CLAUDE.md`, "Commands":** `uv run pytest` is 947 tests and `uv run pytest -m "not team"` is 838, on 2026-12-10. The line of `uv run python -m sentinel` gains: with `HARNESS_SENTINEL_REPRO_USD` set, a look that delivers a hit alert also runs `python -m suite.hotfix` for its first log ID, which on a real-model target spends up to that many dollars per cooldown and can take two minutes; so one more reason a session does not run the sentinel.
- **`CLAUDE.md`, outside "Commands", for Jessica and not for a gatherer:** the workflow "After a hit alert" says "The sentinel never runs it" and gives step 2 to a person. With the setting set the sentinel runs step 2 once.
- **`REHEARSAL.md`:** the row "Hotfix steps 2 and 3" ("A person or their session runs it") and the drill's row "Saved as a fixture and reproduced locally" hold only while the setting is unset; with it set the sentinel does it and the alert says so. `SETUP.md`: nothing.
- **A task that may be needed, not started:** `suite/hotfix.py` refusing a log ID that starts with `-` (scope `suite/hotfix.py proof/test_hotfix.py`). And one for her to decide: counting a reproduction's spend in `state/spend.json`.
