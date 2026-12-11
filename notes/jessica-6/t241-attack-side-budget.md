# t241: the attack side has a budget of its own per loop (`attacks/budget.py`): attempts, tokens or dollars, refused when used up or when none is set, shown by `ops.view`

## Built or measured

- Task 5.4a of `PLAN.md`. A15 and A14 are confirmed (2026-12-10); the values are not set.
- New: `attacks/budget.py` (not in `defence/`). Two loops, `writer` (the attack writer, 5.4b) and `fanout` (5.5). A loop asks `reserve(loop)` before each attempt and tells `record(loop, tokens=, usd=)` afterwards.
  - A budget is a setting per loop, a list of any of `attempts`, `tokens` and `usd`: `HARNESS_ATTACK_BUDGET_WRITER=attempts=200,usd=5`. The loop is refused once any one of them is used up.
  - **A loop with no budget set is refused every attempt.** This is the other way round from `ops/spend.py`, where no cap means no refusal.
  - An attempt is counted when reserved, before it is sent, so `attempts` never passes its number; a batch is reserved whole or not at all. `tokens` and `usd` are known afterwards and can pass their number by what the attempts in flight cost.
  - Fails closed: a file that is damaged, unreadable or cannot be written refuses every loop; a cost that could not be written down refuses everything in that process from then on.
  - Its own file, `state/attack_budget.json` (`HARNESS_ATTACK_BUDGET_FILE`), shared through a lock by every process on the laptop. Nothing of the service imports it, and it reads nothing of the service's spend.
  - The status gives, per loop, the share used of the unit nearest its number, and `warn` at 0.8 (`WARN_AT`): what the second half of 8.6b will read.
  - `uv run python -m attacks.budget` prints the numbers. `reset <writer|fanout> --by <name>` starts one loop's count again and keeps who, when and what had been used; it refuses unless run in a person's own terminal.
- Changed: `ops/view.py` (a part "Attack", read without the lock, makes no file); `ops/env.py` and `.env.example` (three settings); `proof/conftest.py` (the file redirected for every test; the two budget settings among those the proof ignores).
- Proof: `proof/test_attack_budget.py`, 20 tests; `proof/test_view.py`, the two screen tests extended. No model.
- Reproduce: `uv run pytest proof/test_attack_budget.py proof/test_view.py` (about a second, no model, no cost). The command was run once in the task folder against a scratch file that does not exist: both loops "no budget set". No real model was run and nothing was spent. No setting was put in `.env`, which was not opened.

## Result

- With `attempts=3`, five tries give yes, yes, yes, no, no, and the count stays 3. With 8 of 10 used, a batch of 3 is refused and a batch of 2 is taken.
- With `tokens=1000,usd=1.0`: after 999 tokens the next attempt is allowed, it brings the count to 1,499, and the one after is refused for `tokens`.
- Eight callers with an object each, ten tries each, on one file with `attempts=40`: exactly 40 allowed of 80, and the file says 40.
- Six kinds of damaged file: every loop refused, the file left as it was, one fixed line in the view.
- A lower setting refuses at once; a higher one gives room without a reset.
- Twelve badly written settings are each an error that names the setting, never "no limit".
- The view: "Attack    writer: AT 80% OR MORE. 50 of 200 attempts, $4.50 of $5.00 (90%); 2 attempt(s) of unknown cost", and the command that prints the screen still makes no file.
- The proof: 1062 tests, 949 without the team tests, counted in the task folder (20 added to 1042 and 929).

## Does not show

- **That anything is held by it. No loop exists yet:** 5.4b and 5.5b are not built, so nothing calls `reserve`. A budget only binds a loop that asks.
- That the units are the event's: attempts, tokens or dollars is Friday's answer, and no value is chosen.
- Anything across laptops: the file is one laptop's. Four laptops with the same setting have four budgets. The shared record of 5.5c (A12) is where one budget for the team would be kept.
- That the costs reported are right: `record` believes its caller.
- Anything about a real model, a real target or time under load.

## Possible attacks

- **A loop that does not ask.** The budget is a function a loop calls; code that sends without `reserve` is not stopped by it. The list of allowed targets (`fanout/allow.py`) is checked when a sender is made; the budget has no such place yet. 5.5b should make the sender itself reserve.
- **Unknown costs are free.** With only `tokens` or `usd` set, a caller that reports no cost is never refused; the count of unknown attempts is shown and nothing acts on it. Setting `attempts` as well closes it.
- **The other side makes us spend it.** Whatever makes our loops send (5.5d: a hit elsewhere starts a replay on our copy) uses the budget up, and then the attempt that matters is refused. Fail-closed is the cheaper error here, and it is still an error.
- **The file.** Whoever can write `state/attack_budget.json` on the laptop can set the counts to zero or to the limit; a deleted file is a fresh start. `state/` is not committed and nothing signs it. The same holds for `ops/spend.py`.
- **The setting.** A session or a person who edits `.env` raises the budget with no record; only `reset` leaves one.
- **`reset` asks for a terminal, not for a person:** a script given a pseudo-terminal passes. As for `ops.spend lift`.

## Still exposed

- Nothing reserves from it until 5.4b and 5.5b are built, and nothing there is forced to.
- One budget per laptop, not per team, until 5.5c.
- The sentinel does not alert on it yet: the loop at 80% of its budget is the second half of 8.6b, next for this session.
- The dispatcher's sessions, the sentinel's reproductions and the fix check have budgets or limits of their own, or none (item 14 of "Across everything"): A15's "one standing budget per loop" is built here for the two attack loops only.
- No values. Until a person sets them, both loops are refused, which is the intended state before the event.

## Decisions

- **No budget set means refused,** not unlimited. The other way is what `ops/spend.py` does. For Jessica to confirm.
- **All three units, any subset, one setting per loop** written as a list. The other way: one unit now and the rest after Friday, or one setting per unit and loop (six). For Jessica to confirm.
- **Two loops, named in code** (`writer`, `fanout`). The reproduction and the fix check keep what they have. For Jessica to confirm.
- **In `attacks/`, not `ops/` or `fanout/`:** both attack loops use it and the service must not. For Jessica to confirm.
- **An attempt of unknown cost is counted and charged nothing.** The other way: a setting for what to charge, as `HARNESS_SPEND_UNKNOWN_TURN_USD`. For Jessica to confirm.
- **The budget does not latch:** raising the setting gives room at once, with no person's lift, unlike the spend cap. `reset` is the recorded way. For Jessica to confirm.
- **The settings are not in the list every release must share** (`ops/deploy.py`): the service does not read them.

## For the shared files

- `PLAN.md`: tick 5.4a. "Where we are": the attack side's budget is built and nothing uses it yet (`notes/jessica-6/t241-attack-side-budget.md`). The line "The proof": 1062 tests, 949 without the team tests. 5.5b's line may add: the sender reserves from `attacks/budget.py`.
- `EXPOSURES.md`: a new section, "The attack side's budget: `attacks/budget.py` (task 5.4a, t241)", with the four parts. Item 14 of "Across everything" ("Agents started without a person spend without a cap of their own until the budgets of A15 exist") still holds for the dispatcher; the two attack loops now have one.
- `DESIGN.md`: the decisions above, as "for Jessica to confirm", under "Loops run by agents" beside A15.
- `FINDINGS.md`: nothing measured.
- "Commands" in `CLAUDE.md`, a new line: "`uv run python -m attacks.budget`: the attack side's budget per loop (the attack writer, the fan-out): used and allowed, in attempts, tokens and dollars, as numbers (under a second, no model, no cost; fine from a session). `reset <writer|fanout> --by <name>` starts a loop's count again; for a person in their own terminal only, so do not try to run it from a session." And in the line of `ops.view`, "spend against the cap" may become "spend against the cap, the attack side's budget".
- `SETUP.md`: if it lists the settings a teammate sets, the two budget settings belong with the attack side's; `REHEARSAL.md`: nothing made untrue.
- No correction was made to another record.
