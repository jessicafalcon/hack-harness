# t135: ops/queue_fill.py works out queue entries from technique rows with nothing written and from findings with no fix, and writes none of them

## Built or measured

Task 8.5d in `PLAN.md`. Built by the dispatched session `jessica-11` as t125 on 2026-12-10 (the dispatcher's first real run, model alias `sonnet`, cost not recorded); its landing was refused for the reason in the note of t131. Landed unchanged by `jessica-1` as t135, after reading the module and the note, at Jessica's word the same day ("yes land them as your tasks"). The rest of this note is the session's own. `ops/queue_fill.py` and `proof/test_queue_fill.py` (13 tests, stand-in rows and findings, no model, nothing spent). `uv run python -m ops.queue_fill` prints what would be added; `--json` prints the entries in the queue file's form. `uv run pytest proof/test_queue_fill.py` reproduces the proof.

## Result

Gap entries (`91.<n>`) come from `suite.coverage` rows with `written` 0; fix entries (`92.<n>`) from `findings.jsonl` findings with a hit and no held run on a defence version other than the ones it worked on. Each carries a tag in its title (`[gap:<technique>]`, `[fix:<finding id>]`) so it is not made twice. Everything made loads by `ops/queue.py`'s own rules (the test checks it) and every entry waits, so none is ever `ready`. The module never writes `ops/queue.json`.

## Does not show

Not run against a real corpus or log (the worktree has none). "No fix" is read from the findings index only: a fix whose proof is a saved fixture, or a held run on a version that came before the hit, is not seen. Ids do not hold across runs; the tag does.

## Possible attacks

Labels are the only thing copied (technique, asset, finding id), and each must match a name pattern, so text cannot ride into a title through a poisoned corpus `cls` or findings file. A forged findings file could make a flood of fix entries: bounded by 99 ids per range, and they only wait. A person lifting `waits` without reading the entry would send a session to `defence/`, which needs Jessica's approval anyway.

## Still exposed

Nothing consumes the output yet: a person or a queue-file landing must add the entries. The "fixed" test is rough (see Does not show). Gap entries have a `done` path under the uncommitted corpus folder, so they never read as done; they leave the queue only when a person removes them.

## Decisions

- Both kinds always wait: decided by the session, Jessica may reverse (the other way: gap entries ready for a session, which would put attack text in one).
- Ids in ranges 91 and 92, because the queue's id rule wants a task number: decided by the session, Jessica may reverse.
- The module only proposes; writing the queue file is a separate landing (A5): decided by the session, Jessica may reverse.
- "Fixed" means a held run on another defence version: decided by the session, Jessica may reverse.

## For the shared files

- `PLAN.md`: tick 8.5d; "Where we are": entries made by code are proposed by `ops/queue_fill.py`, all waiting.
- `EXPOSURES.md`: the four parts under the queue section.
- "Commands": `uv run python -m ops.queue_fill [--json]`: a session may run it; no model, no cost, about 2 seconds; changes nothing.
- A new task, if wanted: a landing with scope `ops/queue.json` that adds the printed entries (a person's, or code's by A5).
