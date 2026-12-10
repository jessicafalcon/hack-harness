# t113: The watchdog, first part: the sentinel reads the team ledger when a setting is on and calls a person for a task open too long, a landing that waits for an owner or was refused twice, and main moved outside the rules

## Built or measured

Task 8.6 in `PLAN.md`, the first part: what can be read today. Its decision is A7, confirmed by Jessica 2026-12-10 (recorded in `notes/jessica-1/t108-halt.md`).

- **`sentinel/watchdog.py`:** `team_status()` reads the ledger from the remote, as `python -m ops.team status` does, and returns names and numbers: each open task with its session, how many minutes since it was claimed (the time of the ledger commit that claimed it), which owners its published work still waits for, how often its landing was refused on this laptop, and whether its session is halted; also whether `main` moved outside the rules, whether the ledger could be read, and whether the remote was reached. It never raises and changes nothing shared.
- **`sentinel/__init__.py`:** a new setting, `HARNESS_WATCH_TASK_MINUTES`. Unset, the sentinel never reads the ledger and is as before. Set, each look also raises, through the same cooldown, file and Discord push as its other alerts:
  - `task-slow:<task>`: open that many minutes with no landing, with the two commands a person has (`halt`, `take-over`). Not raised for a halted session's task, nor for one that waits for an owner.
  - `task-waits:<task>`: proved, published, and waiting for an owner's `approve`, with who and the command.
  - `task-refused:<task>`: its landing refused twice or more on this laptop.
  - `line-outside`: a commit reached `main` without a landing; names `resync`.
  - `ledger-unreadable`.
  All five are true-now-or-not: one that stops being true before it was sent is dropped. Every name goes through the label rule. A remote that cannot be reached is in the report (`team_reached`) and is not an alert.
- **`ops/team_cli.py`:** `land` counts a refusal per task in `team_refusals.json`, in the Git folder all checkouts of the clone share, and forgets the task once it lands. A wait for an owner and a halt are not counted.
- **The setting in its places:** `.env.example` (with a comment and her values), `ops/env.py` as plain. Not in `ops/deploy.py`: a release does not need it.
- **`proof/test_watchdog.py`:** 12 tests, in the fast proof: seven on the alerts from a status handed in, five on the read in throwaway repositories. The proof is 759 tests (650 without the team tests).

Not built, because what they would read does not exist yet: a loop at 80% of its budget (waits for 5.3d and 5.4a), an empty queue (waits for 8.5a), and "a request for something only a person does" beyond an approval.

To reproduce: `uv run pytest proof/test_watchdog.py`. To switch it on: `HARNESS_WATCH_TASK_MINUTES=30` in `.env` on the laptop that runs the sentinel, then `uv run python -m sentinel --watch 30`. No model, nothing spent.

## Result

- On stand-ins every alert is raised when it should be and once per cooldown; a task that lands or is halted is no longer called; a name that is not a name comes out as a hash.
- On throwaway repositories: a task's age comes out within a minute of the truth; a landing that waits for an owner names the owner, and stops naming them once approved; two red proofs count as two refusals and a landing clears them; a stray commit, a ledger commit with no ledger file and a remote that is gone are each said in the answer.
- **A read of the real ledger took 2.1 to 2.7 seconds (3 runs, this laptop)** and showed this task open, 2.9 minutes old.
- The sentinel has not been run with the setting on against the real channel: from a session that would post there. No alert of these five has reached Discord.

## Does not show

- That 30 and 10 minutes are right. They are Jessica's values and no task has been timed against them; a task with a slow proof or a long real-model run will be called slow while working.
- Whether a session is stuck, only that it has not landed. A task open 31 minutes and typing is the same to the watchdog as one that died.
- Refused landings on another laptop: the count is per laptop.
- Anything about budgets or a queue.
- That anyone reads the alert in time.

## Possible attacks

- **The watchdog believes the ledger.** Anyone who can push can write a ledger commit by hand that claims tasks, and every such task becomes an alert after the limit: a way to fill the channel. One alert per task per cooldown bounds it per task, not in all. The audit reports the hand-written commits.
- **The age is the claiming laptop's clock.** A laptop with a wrong clock makes its tasks look older or younger; a commit written by hand can carry any time.
- **A session can keep itself from being called slow** by releasing and claiming again (the age starts over), and can clear its refusal count by deleting the file. Both leave the ledger showing a release or nothing landed; nothing alerts on a session that claims and releases in a loop.
- **The sentinel now calls the remote on every look** when the setting is on: two calls, and two more per task that has published work. With `--watch 30` that is a few calls a minute to the one thing every landing needs.
- **Names from the ledger reach the channel** only as labels; the sentences are fixed. A task's scope is not shown.

## Still exposed

- **The watchdog is off until `HARNESS_WATCH_TASK_MINUTES` is set in `.env` on the laptop that runs the sentinel, and a sentinel must be running there.** Nothing checks that either is so.
- Budgets (80%) and the empty queue are not watched: they wait for 5.3d, 5.4a and 8.5a.
- A session that claims and releases in a loop, or one that reads and spends without landing after a halt, is not called.
- A remote that cannot be reached is not an alert, so a laptop that is offline watches nothing and says so only in its own report.

## Decisions

- A7 (what the watchdog calls a person for; 30 minutes while building, 10 in the arena): confirmed by Jessica 2026-12-10.
- Chosen in the task, for Jessica to confirm:
  - The watchdog is part of the sentinel, not a second process: one cooldown, one alerts file, one push, one thing to keep running. It makes the sentinel read the network, which it did not before; hence off until set.
  - One setting both switches it on and is the limit.
  - A waiting landing is called at once, not after the limit; a halted session's task is not called slow.
  - "Refused twice" is counted per laptop by `land`, and a wait for an owner or a halt does not count.
  - A remote that cannot be reached is reported and is not an alert.
  - The split: budgets and the empty queue are left for when they exist.

## For the shared files

- **`PLAN.md`:** 8.6 is not ticked: split it into 8.6a (this, done, t113) and 8.6b (a loop at 80% of its budget, after 5.3d and 5.4a; an empty queue, after 8.5a). "Where we are": the watchdog's first part is built and off until `HARNESS_WATCH_TASK_MINUTES` is set on the laptop that runs the sentinel (`notes/jessica-1/t113-watchdog.md`); next is 8.5a.
- **`DESIGN.md`:** under "Sentinel", that it now also reads the team ledger when the setting is on, with the five alerts; the choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** the four parts under the sentinel's section.
- **`FINDINGS.md`:** under t113, the read of the real ledger (2.1 to 2.7 seconds, 3 runs).
- **`CLAUDE.md`, "Commands":** the proof count (759 tests; 650 without the team tests). On the line for `python -m sentinel`: with `HARNESS_WATCH_TASK_MINUTES` set it also reads the team ledger from GitHub on each look and alerts on a task open that long, a landing that waits for an owner or was refused twice, and `main` moved outside the rules; so a look from a session can post those to the channel too.
- **`SETUP.md`, `REHEARSAL.md`:** nothing made untrue. For the rehearsal sheet, a line to add with 6.9: set `HARNESS_WATCH_TASK_MINUTES` on the laptop that runs the sentinel before the clock starts.
