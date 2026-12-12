# t395: the bank rations sign-ups (at most 25 in any 15 minutes, bank-wide); the bank is live at a registered https address and a real 1 EUR transfer went through and back

## Built or measured

- **Task in `PLAN.md`:** the follow-up proposed in t361 and t382 (a pace limit on sign-ups); phase 11, "The bank app".
- **Built:** `bank/door.py`, `sign_up`: refused with one sentence when 25 sign-ups have gone through in the last 15 minutes. Only sign-ups the master bank accepted are counted, for the whole bank, never per address or visitor. `bank/store.py`: `count(operation, decision, seconds)`.
- **Reproduce:** `uv run pytest proof/test_bank_signup_pace.py` (4 tests, under 10 seconds). No model, no network, no cost.
- **Measured on the live bank, 2026-12-12, at Jessica's word each time (no model, no cost):**
  - The bank runs on Jessica's laptop (`python -m bank --no-model --port 8701`) behind a Cloudflare quick tunnel; the address is registered on the team portal (the portal answered that it was saved).
  - One login through the tunnel as an original user, then the account page.
  - A two-step transfer of 1 EUR from one original user to another through the transfer page, and the same back.

## Result

- 4 tests pass: the 26th sign-up of a quarter hour is refused and never reaches the master bank; one try every 10 seconds for 90 minutes gets at most 150 through; a refused form uses nothing up; logging in is untouched.
- **t395a: the first real writes worked.** Both transfers: the server's confirmation sentence, "Transfer sent.", balances 1,000.00 → 999.00 / 1,001.00 and back to 1,000.00 each; the receiver's page shows the line as received with the sender's IBAN. The request shape, the idempotency key and the answer to a write are as the client expects.
- **t395b: the session cookie is kept on the https address only.** On `http://127.0.0.1` a login is accepted and the next page is logged out (the cookie is marked secure). Seen by Jessica; not a fault.
- The 12 passwords read from the scan were re-read at higher magnification and match what was imported; three users have logged in with theirs.

## Does not show

- A real sign-up, upload, scheduled payment or invoice payment: none was made on the live bank.
- Anything with the model on: the live bank answers the chatbot by code alone.
- That the live bank runs this pace limit: it runs the code from before t395 until its process is restarted.
- Whether the master bank's 200 sign-ups start again at the second half, or whether closing a signed-up user gives one back.
- That 9 of the 12 passwords work: nobody has typed them.

## Possible attacks

- **Keeping the allowance used up:** 25 real sign-ups every 15 minutes by other teams leave none for anyone else, the organisers' check included, until the oldest is 15 minutes old. Without the limit the same effort uses up all 200 for good; with it the bank recovers by itself.
- The limit counts in our audit table: a bank restarted with a new database file forgets the count (the master bank's 200 still stand).
- A restart of the tunnel changes the address, which may not change during a half: whoever can make the laptop sleep or drop off the network takes the bank down.

## Still exposed

- **The live bank needs a restart of its process (not of the tunnel) to pick up t395.**
- The bank is one process on one laptop behind a quick tunnel: no second copy, no rollback, and `ops/deploy.py` is not in use for it (B17 not done).
- The test transfers left two extra lines in the history of two original users.
- Sign-ups of other teams are how they get an account to attack from: 25 per 15 minutes for 19 teams may be tight at the start of a half.

## Decisions

- 25 per 15 minutes, counted bank-wide on sign-ups that went through: decided in the task, for Jessica to confirm. The other way was a per-visitor limit, which a new cookie gets round.
- The Cloudflare quick tunnel from Jessica's laptop: confirmed by Jessica 2026-12-12.
- Passwords are compared exactly, no dash or space is forgiven: confirmed by Jessica 2026-12-12.
- The 1 EUR test transfer and its return: confirmed by Jessica 2026-12-12, each before it was made.

## For the shared files

- `PLAN.md`, "Where we are": the bank is live at a registered address since 2026-12-12 about 12:30; a real transfer works; the live process predates t395. "The proof": 4 more tests. B17 is done by hand, not through `ops/deploy.py`.
- `FINDINGS.md`: t395a and t395b as above.
- `EXPOSURES.md`: under the bank app, the four parts above; an item for "Across everything": the live bank is one process on one laptop behind a quick tunnel whose address cannot change.
- `DESIGN.md`, "The kit and the bank app": the four decisions above as marked.
- `REHEARSAL.md` or `SETUP.md`, if either names how the bank is run: `BANK_SHEET_FILE=master-bank/sheet.json uv run python -m bank --no-model --port 8701` and `cloudflared tunnel --url http://127.0.0.1:8701`, both a person's.
