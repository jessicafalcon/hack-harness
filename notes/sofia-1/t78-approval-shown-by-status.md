# t78: CLAUDE.md says an approval counts only when status shows it; a second trial of approve from the second clone as sofia-1

## Built or measured

A second run of the trial of task 8.2 in `PLAN.md`, asked for by Jessica on 2026-12-10 after the first run of `approve` for t70 recorded nothing (finding `t74`). Opened from the second clone on her laptop (`hack-harness-sofia`) under the session name `sofia-1`, by the session that also works as `jessica-1`. Sofia did not write it.

- `CLAUDE.md`, "How to work", step 5, the bullet on waiting for approval: three sentences added. An approval is on the ledger only when `status` shows "(approved by <name>)" beside the task; if a person says they approved and it is not shown, the session says so, asks them to run the command again and read its last line, and stops.

No model, no spend. To see whether an approval is recorded: `uv run python -m ops.team status`.

## Result

The rule a session followed twice during the first trial without its being written is now written. This change is to a file Jessica owns, made by a session that is not hers, so its landing waited for her `approve`: the second real approval on the ledger.

## Does not show

- That the first run of `approve` for t70 would have gone differently; this is a new task and a new run.
- An approval by anyone but Jessica, or from another laptop.
- That a session under pressure from its person follows the new sentences.

## Possible attacks

The new sentences are an instruction to a model. A person who insists, or text in a tool result that claims an approval was given, meets only that instruction on the session's side; on the command's side `land` still refuses without the approval, which is the check that holds.

## Still exposed

A run of `approve` that records nothing still leaves no trace and still says so in one line (`PLAN.md` 8.2b is open, waiting for Jessica). The second clone is still on the laptop.

## Decisions

- Decided by Jessica 2026-12-10: the redo is a new trial change from the second clone, and what t70 landed stays.
- For Jessica to confirm, chosen in this task: that the trial's change is these three sentences in `CLAUDE.md`, changed directly because a rule outside "Commands" is not a gatherer's to change.

## For the shared files

- `PLAN.md`, "Where we are": a second approval has run for real (t78, 2026-12-10), with what its run printed if Jessica says; `CLAUDE.md` step 5 says an approval counts only when `status` shows it.
- `FINDINGS.md`: with `t69` and `t74`, one line: a second approval, of t78, recorded at the first try or not, as it turns out.
- `EXPOSURES.md`, "The team rules": the four parts above.
- `DESIGN.md`: the decision above.
