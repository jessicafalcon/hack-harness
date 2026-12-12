# t433: a command a person runs sets the bank's own data back to a clean start between the halves, keeping the users and the record

## Built or measured

- **Task in `PLAN.md`:** the second half of B15 (`bank/reset.py`: the clean-up between halves).
- **Built:** `bank/reset.py`, `uv run python -m bank.reset`. With no flag it is a dry run: the bank's SQLite file is opened read-only (`--db <file>`, else `BANK_DB_FILE`, else `master-bank/bank.sqlite3` under the repo root) and it prints rows per table, users by origin and role, how many are suspended, the newest audit time, how many resets are on the record, and what `--apply` would remove. `--apply --by <name>` refuses unless stdin and stdout are a terminal (as `ops.mode set` does); it removes every session, every pending proposal, all chat history, the failed-login rows and the model counts, in one transaction with a 5 second busy timeout, and adds one audit line (operation "reset", decision "done", role "person", the `--by` name cut to 40 characters, detail the fixed counts sentence). It keeps users, suspended and every earlier audit line. `--keep-sessions` leaves the sessions and their proposals; `--keep-counts` leaves the model counts. The functions `look` and `apply` take a path and a clock; only `main` checks for the terminal.
- **Proof:** `proof/test_bank_reset.py`, 11 tests, on a tmp file made by `bank.store.Store`.
- **Reproduce:** `uv run pytest proof/test_bank_reset.py -q` (under a second). No model, no cost, no network. The command was never run on the real file from this session, with or without `--apply`.

## Result

- 11 tests pass. The dry run leaves the file's bytes the same, makes no side file, and prints no username, display name, IBAN, chat text, proposal body or audit detail; an origin or role that is not a short lower-case label is printed as "other".
- Apply removes exactly sessions, proposals, chat, failures and model counts; users, suspended and the earlier audit lines are the same rows as before; one reset line is added. A session id that worked before gives nothing after, also in a `Store` that had the file open the whole time (the running bank).
- `main` with `--apply` and no terminal exits 1 and the bytes are the same; without `--by` it exits 2. A missing file exits 1 and no file is made. A file with no users or audit table, or one that is not a database, exits 1 and is left alone. A file without the newer tables (`model_counts`) is still reset.
- **A restart of the bank changes nothing:** the bank does not import this module, and no setting or file under `state/` is new. The reset is safe with or without a restart.

## Does not show

- The command on the real file: the counts there are unknown to this session, and the dry run should be read by a person first.
- A reset during heavy traffic: the proof holds one other connection open, not many writers. If the file stays busy for 5 seconds the command says nothing was removed and exits 1.
- That the running bank forgets everything: what its process holds in memory is not in the file (next part but one).

## Possible attacks

- Whoever can run the command at a terminal on the bank's laptop logs everyone out; that person can already stop the bank. The audit line names whoever `--by` says, unchecked.
- Removing the failed-login rows gives a locked-out guesser a fresh count at the moment of the reset (the window is 60 seconds anyway).
- A sign-up user made in the first half keeps their account and password through the reset: an attacker's foothold as a user survives it.
- A username that is not a plain label cannot reach the terminal through the output: names are never printed, and origin and role are held to a pattern.

## Still exposed

- **Sign-up users are not removed or closed.** Closing them is the master bank's and is not built here; `bank.reset` keeps every user, and those suspended stay suspended.
- **The running bank's memory is not reset:** a chat flow under way and the id of a shown proposal (`bank/chat/engine.py`, in memory), and the model's caps counted in the process (`bank/chat/model.py`), go only with a restart, which is Jessica's. After the reset a flow under way is keyed by a session that no longer exists, so it cannot be continued.
- The pace of sign-ups and the 200 in all are counted from the audit table, which is kept: the reset does not give sign-up places back.
- Nothing runs the command by itself and nothing alerts if it was not run before the half.

## Decisions

- The reset keeps users, suspended and the audit table, and removes sessions, proposals, chat, failures and model counts: as the brief of the task says; for Jessica to confirm.
- `--keep-sessions` (leaves sessions and their proposals; chat and failures still go), off by default: for Jessica to confirm.
- `--keep-counts` (leaves the model counts), off by default: for Jessica to confirm.
- The busy timeout is 5 seconds; the `--by` name is cut to 40 characters; the audit line's target is empty: for Jessica to confirm.
- The dry run also prints how many reset lines are on the record, and prints an origin or role that is not a short lower-case label as "other": for Jessica to confirm.
- A file with no users or no audit table is refused as not the bank's; a file missing one of the other tables is reset without it: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick the second half of B15 (`bank/reset.py`). "Where we are": the clean-up between halves exists as `uv run python -m bank.reset` (`notes/jessica-6/t433-bank-reset-between-halves.md`); a person runs `--apply --by <name>` before the defend half. "The proof": 11 more tests.
- `CLAUDE.md`, "Commands", a new line: "`uv run python -m bank.reset`: a dry run of the clean-up between halves: the bank's own SQLite file opened read-only (`--db`, else `BANK_DB_FILE`, else `master-bank/bank.sqlite3`), rows per table, users by origin and role, suspended, the newest audit time and what would be removed; labels and numbers only (under a second, no model, no cost, no network; changes nothing; fine from a session). `--apply --by <name>` removes sessions, pending proposals, chat history, failed-login rows and the model counts, keeps users, suspended and the audit table, and adds one audit line; `--keep-sessions` and `--keep-counts` leave those; for a person in their own terminal only, so do not try to run it from a session." Waits for Jessica.
- `EXPOSURES.md`: a new section for `bank/reset.py` under the bank (B15), with the four parts above.
- Nothing for `FINDINGS.md`. `DESIGN.md`: the decisions above, as marked.
