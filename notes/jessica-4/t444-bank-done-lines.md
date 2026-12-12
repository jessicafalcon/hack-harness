# t444: the bank's door writes one audit line, decision "done", after the master bank accepted a payment, a scheduled payment, a profile change, an upload or an admin's change; the bank must be restarted for it

## Built or measured

- No B number in `PLAN.md`; proposed by t429 and t430 (the audit table could not say that money left or that an admin's change was carried out).
- `bank/door.py`: a helper `Door._done(session, operation, target)` and its calls. It writes `store.log(<actor's username>, <actor's role>, <operation>, <target username>, "done")` with no detail. The contract is written in the module's docstring. Where it is called, each time straight after the master bank's call returned without raising:
  - `confirm`, for a transfer, a bill and an uploaded invoice: under `send_transfer` or `pay_invoice`, target the user the money left from. The line `invoice_paid` / "done" (target: the document) is still written after it, unchanged.
  - `schedule` and `scheduled_change` (the direct methods, which `confirm` calls for a stored proposal): under `schedule_transfer` and `modify_scheduled_transfer`. `confirm` writes none of its own for these two, so there is one line each.
  - `profile_change` under `update_profile`, `upload` under `upload_document`: one line each, target the user acted for.
  - `admin_create` under `create_account`, `admin_set` under `change_category` / `change_limit` / `change_status`, `admin_close` under `delete_account`: target the username changed; written before our own store is changed.
- The actor is the session's user (the advisor, the admin); the target is the client acted for or the user changed.
- `proof/test_bank_done_lines.py`: 12 tests on the stand-in master bank, no model. `proof/test_bank_app_core.py` was not touched: none of its tests counts audit lines exactly.
- Reproduce: `uv run pytest proof/test_bank_done_lines.py -q` (about 4 seconds, no model, no cost).

## Result

- 12 of 12 new tests pass; the existing bank proof passes unchanged (run on the stand-in, model-free; no real model, no live bank).
- A confirmed transfer leaves exactly one "done" line (actor, role, `send_transfer`, target, empty detail) and still two "allowed" lines; a proposal alone, a cancelled proposal and a second Confirm leave none.
- A confirm the stand-in refuses (over its window) leaves none; a confirm it does not answer leaves none, and the second Confirm under the same key leaves one.
- An advisor's transfer for a client: actor the advisor, target the client.
- The five admin changes leave five lines with the username changed; an admin change the master bank refuses (a protected user), or that code refuses, leaves none.
- At safe mode read-only nothing is "done" (eight writes tried, none reaches the master bank).
- Checked that nothing counts the new lines by mistake: `Store.count` is used only for `signed_up` / "done" (the sign-up pace) and `Store.logged` only for `invoice_paid` and `reset`; the new lines use other operation names. `bank/chat/` writes one "routed" line and reads none. The safe-mode code of t431 writes "denied" lines and reads none. `bank/audit.py` counts "done" only for `signed_up` and `invoice_paid`.

## Does not show

- Nothing about the live bank or the real master bank: the stand-in only. "Accepted" means the master bank's call returned without an error, as `bank/master.py` reads its answer.
- A "done" line is our bank's own record, not the master bank's: it does not prove that money arrived.
- Not measured: what one more insert per write costs in time on a large file.
- Sign-up has no line under `sign_up`: it keeps `signed_up` / "done" as before.

## Possible attacks

- A write the master bank carried out but whose answer was lost has no "done" line unless the user confirms again: money can have left with only "allowed" lines in the table.
- Anyone who can write to the bank's SQLite file can add or remove "done" lines; the table is not signed or chained.
- Many small confirmed writes (uploads, profile changes) now add two or three lines each, so the table grows faster and a reader that keeps only the last lines loses older ones sooner.
- A stranger's username is the actor or target of a line: a reader must keep cutting and escaping it, as `bank.audit` and the sentinel do.

## Still exposed

- **The bank must be restarted (by Jessica) before any of this is written.** Until then the only "done" lines are `invoice_paid` and `signed_up`; from the restart on, `bank.audit` and the sentinel (t445 and t446, landed) can count money that left and admin changes carried out. Lines written before the restart stay as they are: readers must work with both.
- The readers landed just before this task (t445 `bank/audit.py`, t446 `sentinel/bank.py`) and read the new lines: money "done" is counted by itself, and the sentinel counts an admin's change by its "allowed" line and marks it as carried out when a "done" line follows, so nothing is counted twice. This was read in their code, not run against a restarted bank.
- A lost answer from the master bank leaves no "done" line (see Possible attacks).
- If writing the "done" line itself fails (the SQLite file cannot be written), the user sees an error although the master bank accepted; this was already so for `invoice_paid` and for the "allowed" line just before.

## Decisions

- `profile_change` and `upload` get a "done" line too (`update_profile`, `upload_document`), since it is one call each; the other way was to leave them: for Jessica to confirm.
- For scheduled payments the line is written in `schedule` / `scheduled_change` and not in `confirm`, so that the direct methods and the confirmed proposal both give exactly one line: for Jessica to confirm.
- An admin's "done" line is written straight after the master bank's yes and before our own store is changed, so that a failure in our store does not hide a change the master bank holds: for Jessica to confirm.
- No "done" line under `sign_up`; `signed_up` stays the one line for it (the pace counts it): for Jessica to confirm.
- The target of a payment's line is the username the money left from, never the IBAN it went to: for Jessica to confirm.

## For the shared files

- `PLAN.md`: no task to tick (no B number). "Where we are" should say: the bank's audit table says "done" after the master bank accepted a write (t444, `notes/jessica-4/t444-bank-done-lines.md`); a restart of the bank is needed. The proof: 12 tests added.
- `EXPOSURES.md`: under the bank's section (the door, `bank/door.py`; beside t429's audit view), the four parts above.
- `DESIGN.md`: the contract of the "done" line as in the docstring of `bank/door.py`, with the decisions above as "for Jessica to confirm".
- "Across everything": an "allowed" line for a money operation is the policy's yes, not money sent; from the restart "done" is.
- No new command, no new setting, nothing in `SETUP.md` or `REHEARSAL.md` made untrue.
