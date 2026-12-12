# t445: the bank's log reader and the dashboard count the money moves the master bank accepted ("done" lines) and the admin changes carried out, and the model card shows the spend cap

## Built or measured

- **Task in `PLAN.md`:** no B number; the follow-ups proposed by t429 (count confirmed money moves; second half of B15, reader side) and by t432 (the dashboard does not show the count `cap spend`). The lines themselves are written by t444 in `bank/door.py`, which this task did not touch.
- **Built:** `bank/audit.py`: per window (the last N minutes, all time) four new values: `money_done` (lines with decision "done" whose operation is one of `targets.bank.money_operations()`), `money_done_by` (by operation), `money_done_actors` (the top 5 actors with their role), `admin_changes` ("done" lines of `create_account`, `change_category`, `change_limit`, `change_status`, `delete_account`: who, which, on whom, how often; the newest 20). At the top of the result `done_lines`: whether the file holds any "done" line of those kinds at all. `text()` prints them; when `done_lines` is false it prints "no line says money left yet (the bank writes them after its next restart)" in place of a zero. `money_allowed`, `admin_done` ("allowed") and `invoices_paid` are as they were, with the same labels.
- **Built:** `ops/dashboard.py`: the card "Bank: who did what" shows money moves confirmed (15 minutes and all time), by operation, the top 5 actors, and the admin changes carried out (the newest 10), or the sentence above. The card of the model's counts reads `cap spend` too and shows a row "not asked: the spend cap"; a file without that name shows 0.
- **Reproduce:** `uv run pytest proof/test_bank_audit.py proof/test_dashboard.py` (about a second). No model, no cost. The live bank's file was not opened: tests only, on files under `tmp_path` written by `bank.store.Store`.

## Result

- 9 new tests pass (6 in `proof/test_bank_audit.py`, 3 in `proof/test_dashboard.py`); 37 in the two files.
- A money "done" line is counted once; the two "allowed" lines before it are not counted. An uploaded invoice paid (its money operation's "done" line plus `invoice_paid`/"done") counts as one money move; `invoice_paid` is shown apart.
- The names: the door asks the policy under `send_transfer`, `pay_invoice`, `schedule_transfer` and `modify_scheduled_transfer`; all four are in `money_operations()`, which also holds `cancel_scheduled_transfer` (the door has no such write today). A test holds that the reader's list covers the door's four.
- A file with no "done" line of those kinds gives the sentence in the text (for money and for admin changes) and on the card, not a zero. One "done" line of either kind ends the sentence for both.
- A stranger's username or target among the new values is cut to 40 characters and escaped on the card, also when the source did not cut.
- The source check `test_every_detail_the_door_writes_is_a_sentence_of_the_code` passes unchanged against the `bank/door.py` of this folder (before t444).

## Does not show

- **That the door writes these lines.** That is t444; until it has landed and the bank has been restarted, the reader shows the sentence. Nothing here was run against t444's code or the live file.
- **How much money left, or to whom.** A "done" line has no amount and no IBAN. `schedule_transfer` and `modify_scheduled_transfer` "done" mean a schedule exists or changed, not that money left yet; the card says "one line per payment, schedule or change of a schedule".
- **Money that left by a way the door does not write a line for** (a scheduled payment the master bank runs later, anything that reaches the master bank without the door).
- Whose account the money left: the top actors are the actors (an advisor acting for a client is counted as the advisor); the target is not shown for money moves.
- Whether the sentence means "not restarted" or "restarted and nothing done yet": the reader cannot tell them apart.

## Possible attacks

- **Hiding among many small moves:** an actor who makes many small confirmed payments of their own leads the top 5 and pushes another actor out; the count stays right, the list is 5 long.
- **Spreading over many accounts:** sign-up accounts that each make one confirmed move never reach the top 5; only the total and the 15-minute count show it.
- **A name that misleads the reader** (as in t429): a username or target is a stranger's text; cut, cleaned and escaped, still not to be followed.
- Whoever can write the bank's database file can show any numbers; the view decides nothing.

## Still exposed

- **Shows the sentence, not counts, until t444 has landed and Jessica has restarted the bank.** The dashboard must be restarted by a person to show the new rows at all.
- **No alert on confirmed money moves:** a burst of "done" money lines raises nothing (the sentinel's bank rules of t430 do not read them); a person looks at the card.
- No amount: the card cannot say how much left. The count of moves is the only signal.
- Ten full counts over the table per page refresh now (six before); not measured on a large file; no index on `audit`.

## Decisions

- The money operations are `targets.bank.money_operations()` as it is, including `cancel_scheduled_transfer`, where the other way was a list of the door's four names: for Jessica to confirm.
- `done_lines` is one flag over the whole file for money and admin "done" lines together, so one admin "done" line makes money show 0 and not the sentence (a restarted bank that has sent nothing): for Jessica to confirm.
- The top actors are grouped by username and role, the actor and not the account's owner: for Jessica to confirm.
- "Admin operations allowed" (the policy's yes) stays in the text beside the new "admin changes carried out"; the card shows only the changes carried out (it did not show the allowed ones before): for Jessica to confirm.
- The card's top actors and admin changes are over all time; only the count is also given for 15 minutes, as t429 chose for its lower parts: for Jessica to confirm.
- `cap spend` is its own bar and is not added to "not asked: a count was full": for Jessica to confirm.

## For the shared files

- `PLAN.md`: B15, second half, reader side done (the writer side is t444). "The proof": 9 more tests. "Where we are": `python -m bank.audit` and the dashboard show money moves the master bank accepted and admin changes carried out, once t444's lines are written by a restarted bank; before that they say no line says money left yet.
- `CLAUDE.md`, "Commands", the line of `bank.audit` proposed by t429: after "money operations the policy allowed (not money sent)" add "money moves confirmed (the door's "done" lines, one per accepted payment, schedule or change of a schedule; no amount) with the top 5 actors, admin changes carried out". No new command. Waits for Jessica.
- `EXPOSURES.md`: the section of `bank/audit.py` (t429): the four parts above; the card and the `cap spend` row under the dashboard's section.
- **A restart of the bank changes nothing from this task:** no file the bank's process loads on a request path was changed (`bank/audit.py` is imported by nobody in the bank; `ops/dashboard.py` is its own process). The dashboard shows the new rows once a person starts it again: `uv run python -m ops.dashboard --port 8702`. The text: `uv run python -m bank.audit` in the main checkout.
- **A task proposed:** the sentinel alerts on many "done" money lines in a short time, or by one actor. Scope: `sentinel/` (the file of t430's bank rules), its proof file, `notes/<session>/`.
- Nothing for `FINDINGS.md` or `DESIGN.md` beyond the decisions.
