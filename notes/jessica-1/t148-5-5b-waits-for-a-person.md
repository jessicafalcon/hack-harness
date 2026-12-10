# t148: 5.5b is marked in the queue as waiting for a session a person starts, after the model's safeguards stopped two dispatched sessions on it

## Built or measured

No task of its own in `PLAN.md`; it follows 8.5b and 5.5b. Asked for by Jessica 2026-12-10 ("mark it"). One line of `ops/queue.json`: the entry 5.5b now has a `waits`. To see it: `uv run python -m ops.queue`.

What it rests on, from Jessica's second run of the dispatcher the same day (hers; one slot, Claude Code 2.1.341, model alias `sonnet`, cost not recorded) and the output she pasted: two sessions were started on 5.5b (t139, t141). Each ended in under about a minute with an error from the model provider saying its safeguards had flagged the session, with the detail "cyber". Neither wrote a file or called `land`. The dispatcher counted two tries and left the entry.

## Result

- 5.5b shows as "waits" and the dispatcher will not open it, with or without `--fresh`.
- In the same run a session on 5.3e (a defence-side task) started and wrote its files, so the stop was about this entry's brief and not about the dispatcher or the sign-in.
- The brief was not reworded to get past the flag, and will not be: the flag is the provider's guardrail.

## Does not show

- That every attack-side entry is flagged: one entry was tried, twice, on one model.
- Why exactly it was flagged; only the provider's message is known.
- That a session a person starts will be able to build 5.5b; it has not been tried.

## Possible attacks

Nothing new can be attacked through one `waits` line. A person lifting it sends a dispatched session to the same stop, at the cost of two short sessions.

## Still exposed

- **Attack-side tasks (5.5b, and likely 5.4a, 5.5d and the attack writer of A14) may not run as dispatched sessions: the provider's safeguards stopped both tries on 5.5b. The loops of A12 to A14 were planned as agent-run and that plan is now in doubt.**
- 5.5b is not built; it waits for a session a person starts.
- A session stopped this way costs little but uses both tries of its entry before a person hears of it; the watchdog has no alert for it.

## Decisions

- 5.5b waits for a session a person starts: confirmed by Jessica 2026-12-10 ("mark it").
- For Jessica to decide, not chosen here: whether attack-side sessions run on another model, and whether A12 to A14 stay agent-run.

## For the shared files

- **`PLAN.md`:** at 5.5b, that it is not for the dispatcher and why. "Where we are": the dispatcher works for building and defence tasks (5.3e was started and worked on); the provider's safeguards stopped both dispatched tries on 5.5b; attack-side tasks stay with sessions a person starts until Jessica decides otherwise.
- **`DESIGN.md`:** under "Loops run by agents", beside A12 to A14: in doubt for dispatched sessions, for Jessica to decide.
- **`EXPOSURES.md`:** under the dispatcher's section, the "Still exposed" points above.
- **`FINDINGS.md`, t148:** 2 of 2 dispatched sessions on 5.5b stopped by the provider's safeguards within about a minute; 1 session on 5.3e in the same run was not.
- **`CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`:** nothing made untrue.
- **A new task, proposed:** the dispatcher says in one line when a session ended on a provider refusal, and does not retry (scope `ops/dispatch.py proof/test_dispatch.py`).
