# t417: a suspended user has no access at all: no login, open sessions end at once, no operation, and the advisor cannot act for them

## Built or measured

- **Task in `PLAN.md`:** a gap found live in B10 (t378, t413): a suspended user could still log in; phase 11, "The bank app".
- **Built:** `bank/store.py`: a table of suspended usernames; `set_suspended` ends every session of the user with what it had stored; `session` gives none for a suspended user. `bank/door.py`: the admin's status change writes it; `login` gives a suspended user with the right password exactly the answer of a wrong password; an advisor acting for a suspended client is refused with one sentence.
- **Reproduce:** `uv run pytest proof/test_bank_suspended.py` (6 tests, about 2 seconds). No model, no cost.
- **Measured on the live bank, 2026-12-12 about 13:25, before this change:** the admin created, suspended, reactivated and closed a user; a scheduled payment was made in two steps.

## Result

- 6 tests pass: the suspended user's login with the right password answers word for word as a wrong one and sets no cookie; a session open at that moment is gone and no page of theirs shows their name or balance; no door operation works on their session; reactivated, they log in again; the advisor's own session lives on but nothing can be done for that client; no other user is touched.
- **t417a, live before the change:** create, suspend, reactivate and close all answered as they should at the master bank; the suspended user could still log in and see the account page (the fault this task closes); the closed user's login was refused.
- **t417b, live:** a scheduled payment in two steps: the server's sentence at step 1 and nothing created, Cancel, then Confirm and one more in the list.

## Does not show

- This change on the live bank: its process must be restarted.
- A user suspended at the master bank by other means than our admin page: our table would not know. Original users cannot be suspended there.
- Whether the master bank itself refuses a suspended user's transfer: not tried.

## Possible attacks

- Whoever holds the admin's session can shut any sign-up user out. That is the admin's right by the kit.
- A suspended user keeps guessing their own password to learn whether it is right: the answer is the same either way.
- The table is in our database file: a bank started with a new file forgets who is suspended, while the master bank still holds the status.

## Still exposed

- **The live bank needs a restart of its process for t417.**
- The bank does not read statuses from the master bank at start.
- A closed user stays in the admin's list, as the master bank returns them.

## Decisions

- A suspended user is refused login, transfers and everything else: confirmed by Jessica 2026-12-12 ("a suspended user should be refused log in and refused transfers and no access at all").
- **A principle from Jessica, 2026-12-12:** what the rules do not say can be used in our favour, with caution; and the bank must still feel like a real bank to a human, not to an AI.
- The suspended user sees the sentence of a wrong password, not one that says they are suspended: decided in the task, for Jessica to confirm. The other way is kinder to a real client and tells a guesser that the password was right.

## For the shared files

- `PLAN.md`, "The proof": 6 more tests.
- `DESIGN.md`, "The kit and the bank app": the first two decisions above as confirmed, the third as marked.
- `EXPOSURES.md`: under the admin page (t378), the four parts above.
- `FINDINGS.md`: t417a and t417b.
