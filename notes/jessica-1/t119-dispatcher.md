# t119: The dispatcher: python -m ops.dispatch run opens the next ready entry of the queue for each free slot and starts one headless session for it; it has started no real session yet

## Built or measured

Task 8.5b in `PLAN.md`. Asked for by Jessica 2026-12-10 ("run the gathering then 8.5a and 8.5b"). A6 (one dispatcher per laptop, 2 sessions at once) is confirmed by her the same day.

- **`ops/dispatch.py`.** Each round: pull `main` into the main checkout; read the ledger and the queue; look at the sessions it started; fill the free slots.
  - **Slots** are session names of their own, `<person>-11`, `<person>-12`: 2 unless `HARNESS_DISPATCH_SLOTS` says otherwise, 8 at most. A slot is free when the dispatcher runs nothing under the name, the name is not halted, and the name holds no open task.
  - **Opening:** the first ready entry (`ops.queue`) through `ops.team open`, with the entry's scope and the slot's notes folder. A refused claim means the next entry.
  - **Starting:** the command in `HARNESS_DISPATCH_CMD`, with the brief as its last argument, in the task folder, with `HARNESS_TEAM_NAME` set to the slot's name (so a halt reaches the session anywhere in the repo, which t108 left open). No default: without the setting nothing is started.
  - **The brief** is fixed words around the entry's id, title, scope and files: follow `CLAUDE.md`; do not stop to ask (A1); make a choice that can be undone and mark it (A2); what is never the session's; when to stop.
  - **A session that ended and did not land:** what it wrote is put aside with `git stash` in its folder, the task is released, and the entry counts a failed try. After 2 failed tries the entry is left for a person. The count is in `team_dispatch.json` in the Git folder the clone's checkouts share; `--fresh` forgets it.
  - **Closing a session:** only one it started itself, and only when a person has halted it or it has run past `HARNESS_DISPATCH_MINUTES` (no limit unless set). A halted session's task stays open: the dispatcher does not release round a halt.
- **The command:** `uv run python -m ops.dispatch [--as <person>]` says what it would do and starts nothing. `run --as <person> [--every <seconds>] [--fresh]` is a person's, refused without a terminal. Stopping it leaves running sessions running and prints their names.
- **Settings in their places:** `HARNESS_DISPATCH_CMD`, `HARNESS_DISPATCH_SLOTS`, `HARNESS_DISPATCH_MINUTES` in `.env.example` and `ops/env.py`.
- **`proof/test_dispatch.py`:** 15 tests on throwaway repositories with a stand-in for the session. The proof is 798 tests (689 without the team tests).

To reproduce: `uv run pytest proof/test_dispatch.py`; `uv run python -m ops.dispatch --as jessica`. No model, nothing spent.

## Result

- With a stand-in session: two slots take the first two ready entries in order; an entry that waits, comes after another, or is held by someone else is not opened; a session that lands frees its slot and the entry after it becomes ready at the next round; a session that ends without landing has its work kept and its task released, and its entry is not tried a third time; a halted session is closed, its task stays held and its slot stays empty; a session past the limit is closed and without a limit none is.
- On the real repo, starting nothing: slots `jessica-11` and `jessica-12` free, the session command not set, and it would open 8.5d, 5.5a and 5.3e, in that order.
- **No real session has been started.** `run` has only run in tests, with the session replaced.

## Does not show

- **That a headless agent given this brief does the task.** Nothing here has run an agent. Whether the brief is enough, whether the entry's scope fits, and what a session costs are all unmeasured.
- What `HARNESS_DISPATCH_CMD` should be. Which agent command, permission mode and model a headless session runs with is Jessica's choice; the dispatcher only appends the brief.
- Two dispatchers on two laptops against one queue. In the tests one laptop runs one dispatcher; the claim is what keeps two from taking the same entry, and that is the ledger's rule, proved elsewhere.
- That closing the process stops everything the session started: only the process the dispatcher started is closed, not what that process may have started in turn.

## Possible attacks

- **The dispatcher turns the queue file into running agents.** Whoever can land a change to `ops/queue.json` chooses what sessions are started on, with which scope, and one line of their brief. The title is one printable line of at most 200 characters; a session can still be told something in it.
- **A session runs with whatever permissions the session command gives it.** The hook and the ledger hold it to its scope for edits and landings; they do not hold what a shell command does to files on the laptop. A wide permission mode in `HARNESS_DISPATCH_CMD` is the risk, and it is a person's setting.
- **Cost has no cap here.** Each session spends tokens until it ends; the dispatcher keeps the slots filled for as long as entries are ready. Two failed tries per entry bounds the retries per entry, not the total. There is no budget per loop yet (A15).
- **A session that never ends holds its slot and its paths** unless `HARNESS_DISPATCH_MINUTES` is set or a person halts it. The watchdog calls a person after its own limit, if it is switched on.
- **A session can end "landed" with files of the right name and nothing useful in them:** the entry is then done and what came after it is started.
- **The stash keeps what a failed session wrote,** attack text included if the session had been given any; it stays in the clone until a person drops it.
- The failed-tries file can be deleted by any session on the laptop, which gives every entry two more tries.

## Still exposed

- **Nothing runs until Jessica sets `HARNESS_DISPATCH_CMD` and starts `run` at her terminal; no real session has ever been started by it, so the first run is the first trial.**
- No spend cap on dispatched sessions (A15 not built); the slots are refilled for as long as entries are ready.
- `CLAUDE.md` still says to stop after each task; the brief says otherwise for dispatched sessions, and the two disagree until 8.5c.
- A halted or stuck session's slot stays empty until a person lifts the halt and frees the task; the dispatcher never takes a task over.
- The queue's scopes are untried, so first sessions may stop on "scope too narrow".

## Decisions

- A6 (one dispatcher per laptop, at most 2 sessions at once): confirmed by Jessica 2026-12-10.
- Chosen in the task, for Jessica to confirm:
  - `run` is a person's command, at a terminal, because every session costs tokens; looking at what it would do is anyone's.
  - The session command is a setting with no default: the dispatcher starts nothing until she sets it.
  - Slot names start at `-11`.
  - The dispatcher closes only its own sessions, and only on a halt or past an optional limit; with no limit set it never closes one for time, and the watchdog calls a person.
  - A session that did not land: work stashed, task released, two tries, then left for a person.
  - A halted session's task is left open.
  - Stopping the dispatcher leaves its sessions running.
  - The brief's wording, including A1 and A2 as said to the session and the list of what is never the session's (which adds the queue file to her list).
  - The dispatcher pulls the main checkout by a fast-forward merge of `main` every round.

## For the shared files

- **`PLAN.md`:** tick 8.5b (t119). "Where we are": the dispatcher is built and has started no real session; it starts nothing until `HARNESS_DISPATCH_CMD` is set and Jessica runs `uv run python -m ops.dispatch run --as jessica` at her terminal; the first run is the first trial of a dispatched session; 8.5c (the rules in `CLAUDE.md`) is next to make the brief and the rules agree.
- **`DESIGN.md`:** under "Working together", the dispatcher as built (the points under "Built or measured") and the choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** the four parts in a new section, "The dispatcher". For "Across everything", a candidate: agents started without a person spend without a cap of their own until the budgets of A15 exist.
- **`FINDINGS.md`:** nothing measured on a real session.
- **`CLAUDE.md`, "Commands":** `uv run python -m ops.dispatch [--as <person>]`: what the dispatcher would open now and which slots are free; reads the ledger and the queue and starts nothing (about 2 seconds, no model; fine from a session). `run --as <person>` keeps the slots filled with headless sessions and is for a person in their own terminal only: every session it starts costs tokens; do not try to run it from a session. The proof count: 798 tests (689 without the team tests), about 90 seconds.
- **`SETUP.md`:** section 7 should list `uv run python -m ops.dispatch run --as <name>` among what only a person runs; `proof/test_sheets.py` does not ask for it yet.
- **`REHEARSAL.md`:** nothing made untrue.
