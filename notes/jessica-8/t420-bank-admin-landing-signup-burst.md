# t420: the two faults the crowd test found are put right: the admin lands on the users page after a login, and sign-ups made at the same moment stay within the pace

## Built or measured

- **Task in `PLAN.md`:** the two fix tasks proposed by t411 (`notes/jessica-2/t411-bank-crowd-test.md`); phase 11, "The bank app".
- **Built:** `bank/pages/auth.py`: a login (and the login page for someone already logged in) sends the admin to `/admin/users`, everyone else to `/account` as before. `bank/door.py`, `sign_up`: a place is taken under a lock before the master bank is asked, and sign-ups under way count with those done; a refused or failed one gives its place back. `proof/test_bank_crowd.py`: the two expected-failure marks are removed; `suite/bank_crowd.py` no longer allows the admin one 403.
- **Reproduce:** `uv run pytest proof/test_bank_crowd.py proof/test_bank_auth.py proof/test_bank_signup_pace.py`. No model, no cost.

## Result

- The two tests of t411 that were expected to fail now pass as plain tests; 355 tests pass in the `proof/test_bank_*.py` files. One auth test that expected `/account` for the admin now expects `/admin/users`.

## Does not show

- Either fix on the live bank: its process must be restarted.
- The pace across two processes of the bank: the count of those under way is in memory, in one process. One process runs.

## Possible attacks

- A burst of sign-ups now refuses real visitors sooner, for up to 15 minutes: the pace of t395 with its known cost, unchanged in size.
- Slow sign-ups hold places while the master bank answers; they give them back when it does or fails.

## Still exposed

- **The live bank needs a restart of its process for t420.**
- The advisor still lands on `/account`, which says to choose a client first: served, with a link.
- `Door.confirm` clears the proposal only after the transfer: a double Confirm sends once because the master bank honours the idempotency key (seen on the stand-in only, t411).

## Decisions

- The admin lands on `/admin/users`: decided in the task, for Jessica to confirm.

## For the shared files

- `PLAN.md`: the two fix tasks t411 proposed are done. "The proof": no new test; two expected failures became passes.
- `EXPOSURES.md`: under the crowd test (t411) and sign-up (t395), the parts above.
- Nothing for `DESIGN.md` beyond the decision above, nor for `FINDINGS.md`.
