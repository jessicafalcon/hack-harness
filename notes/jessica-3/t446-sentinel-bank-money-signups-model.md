# t446: the sentinel alerts on money the master bank accepted (all, and by one actor), on sign-ups refused for the pace, and on the chatbot's model giving no answer or not being asked; an admin's change says when it was carried out

## Built or measured

- **Task in `PLAN.md`:** no number; phase 11 (the bank app). The gaps t430 names under "Still exposed": no alert on money, on sign-ups refused for the pace, or on the model's no-answer share.
- **Built**, alert only, the way t430's four kinds are built (injected status, fixed sentences in `words()`, stripped usernames, constants in `sentinel/bank.py`, no new setting, nothing when there is no bank file):
  - `sentinel/bank.py`, `status()`: `money_done` counts the audit lines of the window with decision "done" whose operation is one of `targets.bank.money_operations()` (`send_transfer`, `pay_invoice`, `schedule_transfer`, `modify_scheduled_transfer`, `cancel_scheduled_transfer`; the contract of t444). A file with no such line anywhere gives `money_done` None, not 0. `money_top_actor` (stripped) and `money_top_count`: the actor with the most of them. `model_counts`: the totals `asked`, `no answer`, `cap spend`, `cap asker`, `cap visitors`, `cap total` (the names `bank/chat/model.py` writes). Each admin line carries `done`: whether a "done" line with the same actor, operation and target follows it. `admin_changes`, `role_changes` and the admin lines now count "allowed" lines only, so that the new "done" line is not a second change.
  - `sentinel/__init__.py`, `_bank_alerts()`: five new kinds.
    - `bank-money`: 10 or more accepted money operations in the 5 minutes (`MONEY_MOVES`). True now or not, once per cooldown.
    - `bank-money-actor`: 5 or more by one actor (`MONEY_ONE_ACTOR`), naming the stripped username and the count. One key, true now or not, once per cooldown.
    - `bank-signups`: 5 or more sign-ups refused for the pace in the window (`SIGNUPS_REFUSED`; operation `sign_up`, decision "denied", detail "the pace of sign-ups", as `bank/door.py` `sign_up` writes it). True now or not, once per cooldown.
    - `bank-model`: of the questions put to the model since the last look, at least 10 (`MODEL_QUESTIONS`) and half or more with no answer (`MODEL_NO_ANSWER_SHARE`). An event, once per cooldown; within the cooldown it is held back and the newest look's numbers are sent after it.
    - `bank-model-cap`: a cap count rose since the last look: "the chatbot's model was not asked N time(s) since the last look:" and each cap with its number. An event, once per cooldown.
    - `bank-admin` is as it was, on "allowed" lines; a line whose "done" line is there at the look reads ", carried out", and the closing sentence says what the mark means. A "done" line raises no alert of its own.
  - The state file keeps the model's totals under `bank` → `model`, beside the row number. The first look at the counts, a state file from before, totals that went down, and totals that make no sense start from here and say nothing.
  - The report keeps `bank_money_allowed` and gains `bank_money_done`.
- **Reproduce:** `uv run pytest proof/test_sentinel_bank.py proof/test_sentinel.py` (about 1 second). No model, no cost, no bank contacted; the sentinel was not run.

## Result

- 9 new tests pass (20 in `proof/test_sentinel_bank.py`), and the existing sentinel tests with them (45 in the two files). From the proof, not from the live bank.
- Each new kind fires once and not twice, and nothing below its threshold; no "done" line gives `money_done` None and no alert with 30 "allowed" lines in the window; a hostile username reaches neither the alert, the report nor the state file unstripped; a state file as t430 wrote it is read; no bank file is today's behaviour (t430's test, unchanged).
- An admin's change with its "done" line is one alert line marked "carried out"; a "done" line that arrives after the look raises nothing.

## Does not show

- Anything on the live bank's file: not opened. Whether t444's "done" lines are as the contract says was not checked against `bank/door.py` (t444 had not landed in this folder); the tests write the lines the contract describes.
- That the money was moved by an attacker: `bank-money` counts every accepted money operation, a crowd of real users included, and a cancelled scheduled payment counts as one.
- That the thresholds (10, 5, 5, 10 and a half) are right for 19 teams: guesses.
- Why the model gave no answer.
- That an admin's change without the mark was not carried out: the "done" line may come after the look, or the bank may not have been started again.

## Possible attacks

- Money moved at fewer than 5 operations per actor and fewer than 10 in all per 5 minutes raises nothing; the amount is not in the audit, so one large payment is one operation.
- Many accounts (sign-up is open) spread the moves under the per-actor alarm; only the total catches that, at 10.
- Pushing at the sign-up pace 4 times per window raises nothing; pushing hard makes one message per cooldown, not more.
- Making the model fail or filling a call cap on purpose makes one message per cooldown each: a way to make noise in the channel, bounded by the cooldown.
- Fewer than 10 questions between two looks are never judged, however many had no answer: with a look every 30 seconds a slow trickle of failures is not said.
- Whoever can write the bank's database file can raise or hide any of this.
- A username in `bank-money-actor` is a stranger's text: letters, digits, `.`, `_`, `-`, 40 characters; it can still spell words.

## Still exposed

- **The sentinel a person runs must be started again** in the main checkout after the pull for any of this to run; **and the money alerts and the "carried out" mark say nothing until the bank has been started again with t444** (`money_done` reads None until the first "done" line of a money operation is in the file).
- No amount: the audit holds none, so the alarm is on the number of operations, not on euros.
- The model's share is judged per look, not over a window: fewer than 10 questions between two looks are not judged.
- A "done" line that comes after the look does not mark the line already said; a repeat of the same change by the same admin on the same target, where only the later one was accepted, marks the earlier one too.
- The count `late` (a message that waited too long) is not alerted on.
- The thresholds are constants; t430's other open points stand.

## Decisions

- `money_done` counts every name of `targets.bank.money_operations()`, so a cancelled scheduled payment counts; the other way was to leave `cancel_scheduled_transfer` out. The sentence says "made, changed or cancelled": for Jessica to confirm.
- `bank-money-actor` has one key, for the actor with the most, as `bank-denials` has; the other way was a key per actor: for Jessica to confirm.
- `bank-model` and `bank-model-cap` are events (kept until delivered); when one is held back within the cooldown the newest look's numbers replace the older ones and the sentence says how many looks were held back; the other way was to add them up: for Jessica to confirm.
- `admin_changes`, `role_changes` and the admin lines count "allowed" only (they counted "allowed" and "done"), so that t444's "done" line is not a second change; no "done" line of an admin's change existed before t444: for Jessica to confirm.
- "Carried out" needs the same actor as well as the same operation and target: for Jessica to confirm.
- The alarm for the model is "at least 10 questions and half or more"; thresholds 10 and 5 for money, 5 for sign-ups, as the brief gives them, as constants: for Jessica to confirm.
- `late` is not treated as a cap: the brief names four counts: for Jessica to confirm.

## For the shared files

- `PLAN.md`: no task to tick (no number); "Where we are": the sentinel alerts on accepted money operations, on sign-ups refused for the pace and on the model's counts (`notes/jessica-3/t446-sentinel-bank-money-signups-model.md`); the sentinel must be started again, and the bank with t444, for the money part. "The proof": 9 more tests.
- `CLAUDE.md`, "Commands", the line of `python -m sentinel`, add after t430's sentence: "It also alerts on 10 money operations the master bank accepted in 5 minutes or 5 by one actor (the bank's "done" lines; none yet in the file: nothing), on 5 sign-ups refused for the pace in 5 minutes, and, from the chatbot's model counts since the last look, on half or more of 10 or more questions without an answer and on a question a cap kept from the model." No new command. Waits for Jessica.
- `EXPOSURES.md`: under the sentinel's section, beside t430, the four parts above; a line under the bank's section. `sentinel/bank.py` is not under `defence/`.
- `DESIGN.md`: the decisions above, as marked.
- t430's note, "Still exposed", third item ("No alert on money ... or on the share of no answer") is no longer true after this task; "a high number of refusals in all is not an alert" still is.
- New task proposed: an amount in the "done" line's place in the audit, or a sum read from the master bank's own records, so that the alarm can be in euros (scope `bank/door.py bank/store.py sentinel/bank.py proof/test_sentinel_bank.py proof/test_bank_audit.py`).
- Nothing for `FINDINGS.md`.
