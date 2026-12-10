# t117: The queue: ops/queue.json lists the tasks a dispatcher may start, and ops/queue.py works out from the checkout and the ledger which are done, waiting, held or ready

## Built or measured

Task 8.5a in `PLAN.md`. Asked for by Jessica 2026-12-10 ("run the gathering then 8.5a and 8.5b").

- **`ops/queue.json`:** one entry per task cut to one session: `id` (the number in `PLAN.md`), `title`, `scope` (as `open --scope` takes it), `after` (ids that come first), `waits` (empty, or one line saying what it waits for), `done` (repo files; the entry is done when all are on `main`). Seven entries to start: 8.5a, 8.5b, 8.5d, 5.5a, 5.5b, 5.3e, and 5.4a, which waits for Friday's answer.
- **`ops/queue.py`:** reads the file and refuses it whole on the first thing wrong, naming the entry. Works out what each entry is now, storing nothing: `done` (its files exist in this checkout), `waits`, `after`, `held` (an open task on the ledger overlaps its scope), `ready`. `ready()` is what a dispatcher may open, in the file's order.
- **The command:** `uv run python -m ops.queue` prints the table with one read of the ledger; `--offline` skips the ledger; `done <id>` exits 0, 1 or 2. It changes nothing.
- **`proof/test_queue.py`:** 24 tests: the real file follows the rules and every id is a task of `PLAN.md`; the five states; 17 ways a file breaks a rule; the command; the module writes nothing.

To reproduce: `uv run pytest proof/test_queue.py`; `uv run python -m ops.queue`. No model, nothing spent.

## Result

On this laptop, from the task folder: 4 ready (8.5b, 8.5d, 5.5a, 5.3e), 1 after (5.5b, after 5.5a), 1 waits (5.4a), 1 done (8.5a, by its own rule). The proof is 783 tests (674 without the team tests).

## Does not show

- That a session given one of these entries can do it inside the scope written here. The scopes and the file names under `done` are a session's guess at what each task needs; none has been tried.
- That "done" means the task did what `PLAN.md` asks. It means the named files are on `main`, where nothing lands without the proof.
- Anything about a dispatcher: nothing opens an entry yet (8.5b).

## Possible attacks

- **The queue is what agents will be started on, so whoever can land a change to `ops/queue.json` chooses the work and its scope.** The file is Jessica's by the owners table (`ops/`), and a title is one printable line of at most 200 characters, but it is text a session will read as its brief. A session must not land a change to it by itself (A5: a session only proposes).
- **An entry is called done by files existing.** A task that lands an empty file of the right name closes its entry; the proof passing is the only check on what is in it.
- **`done` is read from the checkout the command runs in.** A checkout that has not pulled calls a finished entry ready, and a dispatcher there would open it again; the ledger refuses nothing, since the first task has landed and released its paths.
- A scope written too wide in an entry holds paths other tasks need for as long as its session runs.

## Still exposed

- **Nothing starts an entry yet; the dispatcher is 8.5b.** Until 8.5c the rules in `CLAUDE.md` still tell a session to stop after each task.
- The scopes and `done` files of the six open entries are untried guesses; a session that needs another file has to release and stop.
- A checkout that is behind `main` sees finished entries as ready: the dispatcher must pull before it picks.
- Tasks that change `CLAUDE.md`, the owners or the shared files are not in the queue and stay a person's to start.

## Decisions

- Chosen in the task, for Jessica to confirm:
  - The queue is a file in the repo (`ops/queue.json`), changed only by a landing, and holds no state: what an entry is now is worked out from the checkout and the ledger. So no task writes the queue to say what it did, and two tasks never wait for each other over it.
  - "The command that says it is done" is `python -m ops.queue done <id>`, and done means the entry's files are on `main`; an entry does not carry a command of its own to run.
  - An entry whose scope overlaps any open task is `held`, whoever holds it and for whatever task.
  - Done wins over waiting.
  - The first seven entries, their scopes and their file names (`fanout/allow.py`, `fanout/dispatch.py`, `targets/arena.py`, `fanout/budget.py`, `suite/fix_check.py`, `ops/queue_fill.py`, `ops/dispatch.py`).
  - 5.4a is entered as waiting for Friday's answer on attempts or tokens.
  - Tasks that change `CLAUDE.md` (8.5c, 8.8, 8.9) are left out: the rules are never a session's (A2).

## For the shared files

- **`PLAN.md`:** tick 8.5a (t117). "Where we are": the queue exists (`ops/queue.json`, `uv run python -m ops.queue`) with seven entries, four ready; nothing starts one until 8.5b.
- **`DESIGN.md`:** under "Working together", the queue as built (the first two points above) and the choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** the four parts in a new section under the team rules, "The queue".
- **`FINDINGS.md`:** nothing measured.
- **`CLAUDE.md`, "Commands":** `uv run python -m ops.queue`: the queue of tasks a dispatcher may start, each as done, waits, after, held or ready (one read from GitHub, about 2 seconds, no model; changes nothing; fine from a session). `--offline` leaves the ledger out; `done <id>` gives an exit code. An entry is added by a landing whose scope is `ops/queue.json`, by a person or by code; a session only proposes one in its note. The proof count: 783 tests (674 without the team tests).
- **`SETUP.md`, `REHEARSAL.md`:** nothing made untrue.
