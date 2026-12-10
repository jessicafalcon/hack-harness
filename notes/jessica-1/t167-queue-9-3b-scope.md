# t167: The scope of 9.3b in the queue now includes proof/test_recorder_http.py, after two dispatched sessions stopped on it as too narrow

## Built or measured

No task of its own in `PLAN.md`; it mends the entry added in t158. One line of `ops/queue.json`: `proof/test_recorder_http.py` is added to the scope of 9.3b. To see it: `uv run python -m ops.queue`. No model, nothing spent.

What it rests on: the dispatcher's output that Jessica pasted on 2026-12-10. 9.3a landed by itself (t161). 9.3b was started twice (t163, t165); each session stopped with nothing changed and said in its last line that the scope was too narrow, because the test file 9.3a wrote expects answers that 9.3b's rules replace.

## Result

- The queue file follows its rules (`proof/test_queue.py` passes).
- Both sessions did what "A task from the queue" asks when a scope is too narrow: they stopped, changed nothing, and said why in one line, which the dispatcher printed.

## Does not show

That 9.3b now fits its scope: no session has run on it since. The entry has used both its tries, so a running dispatcher leaves it until a person restarts it with `--fresh`.

## Possible attacks

Nothing new: a slightly wider scope for one entry, inside `proof/`.

## Still exposed

- **9.3b is not built. The dispatcher must be restarted with `--fresh` to try it again.**
- An entry that comes after another often has to change the first one's test file; the scopes in the queue are written before the first task exists, so this can happen again.
- When nothing is ready the dispatcher prints the same line every round.

## Decisions

- The wider scope: chosen by the session after Jessica pasted the dispatcher's output without a word; for Jessica to confirm. The other way was to wait for her yes.

## For the shared files

- **`PLAN.md`:** "Where we are": 9.3a is done (t161, by a dispatched session); 9.3b was stopped twice by its scope, which is now wider, and has not been tried again.
- **`EXPOSURES.md`:** under the queue's section, the second "Still exposed" point.
- **`FINDINGS.md`, t167:** 2 of 2 dispatched sessions on an entry with too narrow a scope stopped with nothing changed and named the missing file in their last line.
- **A new task, proposed:** the dispatcher says "nothing ready" once, not every round (scope `ops/dispatch.py proof/test_dispatch.py`).
- **`DESIGN.md`, `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`:** nothing.
