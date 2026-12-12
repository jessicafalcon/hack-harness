# t325: the arena runbook gains a "Concurrency and collisions" section

## Built or measured

Task from Jessica ("add the concurrency & collisions section to the runbook"); phase 11, "The bank". Added a "Concurrency and collisions" section to `RUNBOOK.md`, between the hit→patch flow and the dials. It states, for the operator: several hits do not become several racing patches; the agent count is `min(distinct findings, HARNESS_DISPATCH_SLOTS)`, not one per attack; findings dedup by (asset, attack, goal); bank fixes serialise on the shared claimed files (`defence/policy_bank.py`, `defence/hardened_prompt.py`) because a ledger claim is exclusive; the gate catches a semantic clash; deploys coalesce. It also says how to watch it (`ops.team status`, the dashboard) and the one trade-off (raising slots helps only fixes to different files). No code change.

Reproduce: `uv run pytest proof/test_sheets.py` (19 tests; the parametrized checks hold `RUNBOOK.md` to naming only commands and files that exist — all named here do).

## Result

The runbook now explains the concurrency model and the collision guarantees in operator terms, grounded in the real mechanisms: the finding id key (`log/findings.py`), the slot cap (`ops/dispatch.py`, default 2), the exclusive fix scope (`ops/queue_fill.py` → `defence/policy_<kind>.py`, `defence/hardened_prompt.py`, the proof file), the gate (`suite.fix_check`), and the deploy coalescing (`AutoDeployer`). The sheet proof passes.

## Does not show

A prose edit; it describes behaviour already built and tested elsewhere (the ledger's exclusive claim, the dispatcher slots, the finding dedup, the executor's coalescing), and adds no new mechanism or test of its own beyond the sheet proof that the commands and files it names exist. It does not show the autonomous per-finding loop running (Friday's wiring); the collision guarantees it describes live in the ledger and hold whether the loop or a person starts the fix.

## Possible attacks

None new; a runbook is read by our own operator. The sheet proof catches the one failure mode that matters for a sheet — naming a command or file that does not exist.

## Still exposed

The runbook's standing post-Friday update (moving items from "wired Friday" to "live") still applies; the trade-off the section names — bank fixes serialise on the single policy table — is a real throughput limit under a flood, mitigated by dedup and by the backend-authorisation fix making successful attacks rare, not removed.

## Decisions

- **Place the section before the dials, after the hit→patch flow.** Decided by the session: a reader meets "what one fix does" and then "what happens when several hits arrive" before the controls.
- **Frame the serialisation as a guard, not a stall.** Decided by the session: a fix sitting "ready" because its file is held is the collision guard working; the runbook says so to prevent it being read as a hang.

## For the shared files

- Nothing new for the four shared files beyond what is already recorded (the concurrency model is in `EXPOSURES.md` under the team rules and the queue, and in `DESIGN.md`). This task only documented it for the operator in `RUNBOOK.md`, whose proof guards the commands it names. Nothing to carry.
