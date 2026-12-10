# t158: Two entries added to the queue, 9.3a and 9.3b (the recorder behind an HTTP address); the other open tasks were left out, each for a reason given here

## Built or measured

No task of its own in `PLAN.md`; it adds to the queue of 8.5a. Asked for by Jessica 2026-12-10 ("then add the next tasks to the queue"); which tasks was left to the session. Two lines of `ops/queue.json`:

- **9.3a:** scope `recorder/`, `ops/env.py`, `ops/deploy.py`, `.env.example`, `proof/conftest.py`, `proof/test_recorder_http.py`; done when `recorder/http.py` and `proof/test_recorder_http.py` are on `main`.
- **9.3b:** after 9.3a; scope `recorder/`, `proof/test_recorder_http_rules.py`; done when that test file is on `main`.

To see it: `uv run python -m ops.queue`. No model, nothing spent.

## Result

The queue file follows its rules (`proof/test_queue.py` passes) and shows 9.3a ready and 9.3b after it.

Every other open task of `PLAN.md` was read and left out:

- **Attack side** (5.4a, 5.4b, 5.5b to 5.5e, 2.6b, 2.8, 3.6, 10.2b): the provider's safeguards stopped dispatched sessions on 5.5b (t148), and several need text a person writes.
- **Change `CLAUDE.md`, the owners or the shared files** (5.3f, 5.6a, 6.8, 6.9, 8.8, 8.9, 9.6a): never a dispatched session's.
- **Wait for a person, the asset or a real-model run** (2.6a, 2.7, 4.6, 4.8e, 6.3 to 6.7, 7.x, 8.3b, 9.4, 9.5, 9.6b, 9.9, 10.1, 10.2a, c, d).
- **Left for a session a person starts, as too wide or too delicate for an untried scope:** 5.3d (the sentinel would start a command, and the proof today forbids the sentinel any way to change anything), 9.1 and 9.2 (they change `defence/` and the log line for every target).

## Does not show

- That a session can build 9.3a inside this scope, or that `recorder/http.py` is the file it will want: both are guesses, as the first entries were.
- That 9.3a is the most useful next task; it is the one that fits a dispatched session.

## Possible attacks

As for any queue entry (t117): the title is text a session reads as its brief, and the entry is called done by files existing. 9.3a's scope includes `proof/conftest.py` and `ops/deploy.py`, which is wider than most entries: a session on it can change what every test starts from.

## Still exposed

- **After these two the queue is empty again: nothing else in `PLAN.md` fits a dispatched session as the tasks are cut now.** 5.3d, 9.1 and 9.2 are the building tasks left, and they want a session a person starts or a narrower cut.
- 9.3a's wide scope holds `recorder/`, `ops/env.py` and `proof/conftest.py` from every other task while its session runs.

## Decisions

- Chosen in the task, for Jessica to confirm:
  - The two entries, their scopes and file names.
  - 5.3d, 9.1 and 9.2 left out of the queue; the other way was to enter them and let a session stop if the scope does not fit.
  - No attack-side entry added.

## For the shared files

- **`PLAN.md`:** "Where we are": the queue holds 9.3a (ready) and 9.3b (after it); 5.3d, 9.1 and 9.2 are the building tasks left for a session a person starts.
- **`DESIGN.md`:** under the queue: the choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** under the queue's section, "Still exposed" above.
- **`FINDINGS.md`, `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`:** nothing.
