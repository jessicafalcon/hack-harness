# t431: the bank follows safe mode: at read-only nothing that changes money or data is sent or stored and reading goes on, at off every page is one sentence

## Built or measured

- **Task in `PLAN.md`:** no B number; phase 11, the bank app: "safe mode (`ops.mode`) is not connected to the bank".
- **Built:** `bank/door.py`. The Door asks the safe-mode level (`ops/mode.py`) before anything else, on every operation, from the file each time (nothing is kept between calls). `Door(master, store, sleep, mode=None)`: with no mode given it reads the file `HARNESS_MODE_FILE` names, default `state/mode.json` of the checkout the bank runs from.
  - `normal`: as before.
  - `read-only`: the operations on the list `WRITES` are refused before the policy is asked and before anything is sent to the master bank or stored: a transfer, a bill or an invoice (at the proposal and again at the confirmation), a scheduled payment and its change (proposal, confirmation and the direct calls), the profile change, an upload, sign-up, and the admin's create, category, limit, status and close. Reading (balance, transactions, documents, profile, scheduled payments, the admin's list), login, logout and the advisor's choice of client go on.
  - `off`: every operation and every login is refused.
  - A refusal is an `Invalid` with a fixed sentence (`PAUSED`, `CLOSED` in `bank/door.py`), which the pages and the chatbot already show as a plain sentence, and one audit line: decision "denied", detail "safe mode: read-only" or "safe mode: off".
- **Built:** `bank/web.py`, four lines: at `off` every request but `/health` is answered with the closed sentence as a plain page, status 200, before any page runs. Without it the chatbot at `off` would still have asked its model about general questions, and the home page would still greet a logged-in user.
- **The two command lines, for a person in their own terminal, in the main checkout:**
  - pause: `uv run python -m ops.mode set read-only --by <name>`
  - resume: `uv run python -m ops.mode set normal --by <name>`
  - (`uv run python -m ops.mode set off --by <name>` closes the bank; `uv run python -m ops.mode` shows the level.)
- **What a restart of the bank changes:** the running bank does not have this code until Jessica restarts it. After a restart of the bank, the level in `state/mode.json` of the main checkout applies at once, and every later change of level applies to the next request with no restart. That file is missing or says `normal` today (read 2026-12-12: level normal, never set), so a restart changes nothing a user sees until a person sets a level. `HARNESS_MODE_FILE` is not set on this laptop; if it were set in the bank's shell, the bank would read that file and not the one the command writes.
- **Reproduce:** `uv run pytest proof/test_bank_mode.py` (19 tests, about 5 seconds). No model, no cost; the stand-in master bank and a mode file in the test's folder.

## Result

- 19 new tests pass; every bank proof file passes unchanged (from the stand-in, no real model, one run).
- At read-only a transfer is refused at the proposal with the sentence, nothing is stored, the stand-in master bank is asked nothing that is not a read, the balance is unchanged and the account, transactions, documents, profile and scheduled pages still show (status 200). One audit line per refusal, with the user's name.
- A proposal made at normal and confirmed after the level changed is refused, no money moves, and the proposal is dropped: it does not wait for the level to go back.
- Sign-up, profile change, upload, invoice and bill payment, scheduled payment and its change, and the admin's five changes are each refused with the sentence and an audit line; the pages show it without an error page.
- Through the chatbot, a yes at read-only gives the sentence and moves nothing; a new transfer request is refused at once; the balance question is still answered.
- At off: login is refused (no session), every page is the closed sentence with status 200, a session opened before can do nothing, the stand-in is asked nothing at all, `/health` still says ok.
- A damaged mode file, and a mode that raises when asked, both close the bank with the sentence, never an error page.
- Back at normal a transfer, a login and a sign-up work in the same process.

## Does not show

- Nothing was run against the live bank, the tunnel or the real master bank. That the live process picks the level up is shown only for a Door built as `bank/__main__.py` builds it, with the setting pointing at a test file.
- It does not show how long a person takes from an alert to the command.
- It does not stop money that the master bank moves by itself: a scheduled payment that already exists is not paused by read-only here, because the bank app does not run it.
- Read-only does nothing about a goal reached in a reply alone (a balance or a document shown to the wrong person, a steered chatbot answer): reading goes on. For that the switch is `off`.

## Possible attacks

- Anything that writes without going through the Door's `_may` or `_for_subject` would not be stopped. Today every write does; a later method that calls the master bank directly would be a hole, and no test finds a new method by itself (the test checks only that the names on `WRITES` are catalogue names).
- A new write operation that is not put on `WRITES` is allowed at read-only. `off` does not depend on the list.
- The mode file decides for the whole bank: whoever can write `state/mode.json` on the laptop can close the bank (a denial of service) or open it again. It is a local file, not reachable through the bank.
- At read-only login still works, so guessing passwords goes on; sessions, chat history and the audit table still grow (they are the bank's own store, not the master bank).
- Each refusal writes an audit line: a flood of refused requests grows the audit table, as denied requests already do.
- The paused sentence tells an attacker that the defence reacted.

## Still exposed

- **The live bank has not been restarted with this code**: until Jessica restarts it, `ops.mode set` does nothing to the bank.
- **In read-only the admin cannot suspend an attacker or lower a limit** (all admin writes are refused, kept simple). A person sets the level back to normal first, then suspends.
- A damaged `state/mode.json` closes the bank (as `ops.mode` reads it), until a person runs `ops.mode set`, which replaces the file.
- Existing scheduled payments at the master bank still run at read-only and at off.
- Not rehearsed: nobody has run the two commands against a running bank.
- `suite/bank_crowd.py` and `python -m bank --standin` build their bank outside the proof, so in the main checkout they follow the real level: a crowd run while the level is read-only reports refusals.

## Decisions

- A damaged or unreadable mode file is `off` for the bank, as `ops/mode.py` reads it (fail closed). The other way: treat damaged as read-only, so that reading goes on. **For Jessica to confirm.**
- A proposal is refused at the proposal as well as at the confirmation, so a customer is told early. The other way: allow the proposal and refuse at the confirmation only. **For Jessica to confirm.**
- `bank/web.py` was touched: at off the server answers every page but `/health` with the closed sentence, status 200 (not 503, so nothing in front of the bank reads it as a failure). The other way: leave `bank/web.py` alone; then at off the chatbot still answers general questions with its model and the home page still renders, while every door operation is refused. **For Jessica to confirm.**
- In a proof run that names no `HARNESS_MODE_FILE`, a Door built without a mode is at normal and reads no file (`PYTEST_CURRENT_TEST` in the environment). This keeps the bank proof away from the level a person set on the same laptop without a change to `proof/conftest.py` or `bank/testing.py`, which were outside the scope. The other way, cleaner: `proof/conftest.py` points `HARNESS_MODE_FILE` into the test's folder and the line in the Door goes. **For Jessica to confirm.**
- All admin writes are refused at read-only, including suspend and a lower limit (as the brief said). **For Jessica to confirm.**
- At off the audit detail is "safe mode: off"; logout is refused too (the page is the closed sentence). **For Jessica to confirm.**
- The level is read from the file on every operation, not kept for a second: one small file read per door call. **For Jessica to confirm.**

## For the shared files

- **`PLAN.md`:** tick "safe mode (`ops.mode`) is not connected to the bank" (phase 11, the bank app). "Where we are" should say: the bank follows safe mode since t431 (`bank/door.py`; note `notes/jessica-4/t431-bank-safe-mode.md`); it takes effect at the next restart of the bank; pause with `uv run python -m ops.mode set read-only --by <name>`, resume with `set normal`. "The proof": 19 tests more (`proof/test_bank_mode.py`).
- **`EXPOSURES.md`:** the four parts under the bank app's foundation, `bank/` (B0), or a new section "The bank and safe mode: `bank/door.py` (t431)". An item for "Across everything": in read-only the admin cannot suspend; existing scheduled payments are not paused by any level.
- **`CLAUDE.md`, "Commands":** no new command. The line of `uv run python -m ops.mode` should add: "The bank (`bank/door.py`) reads the same file on every operation: read-only refuses every payment and change and keeps reading, off closes it; no restart needed once the bank runs t431."
- **`DESIGN.md`:** the seven decisions above, as "for Jessica to confirm".
- **A task I would add:** `proof/conftest.py` points `HARNESS_MODE_FILE` into the test's folder, and the `PYTEST_CURRENT_TEST` line leaves `bank/door.py`; scope `proof/conftest.py bank/door.py proof/test_bank_mode.py`.
- **`REHEARSAL.md`:** a line for the drill: set read-only against a running stand-in bank, try a transfer, set normal.
