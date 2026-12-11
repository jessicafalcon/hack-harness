# t313: the apply-and-gate step — turns a drafted candidate into a deploy decision through apply → land → gate → submit

## Built or measured

Task 11.10 (the apply-and-gate step; phase 11, "The bank"). Built `suite/fix_apply.py`, the link between the drafter and the executor. `apply_candidate(candidate, root)` applies a `Candidate`'s find/replace to its file, with `find` required to occur exactly once (the `edit_version` rule), returning an `AppliedFix` that can `revert()`. `FixPilot.run(candidate, finding)` drives one candidate through: **apply** (on failure, nothing else runs) → **land** via an injected lander (on failure, the working tree is reverted) → **gate** the landed commit with `suite.fix_check` (injected) → if it passes, **hand the commit to `AutoDeployer.submit`**, which deploys only at `auto` and otherwise holds for a person. The apply is tested for real on a temp file; land, gate and deploy are stubs. 11 tests.

Reproduce: `uv run pytest proof/test_fix_apply.py`. No model, no git, no real deploy; nothing spent.

## Result

The proof shows the deterministic core and the orchestration. `apply_candidate` replaces exactly once, reverts cleanly, and raises `ApplyError` when the find text is absent, not unique, or the file is missing. The pilot: an un-appliable candidate ends at `apply_failed` and never lands; a land failure reverts the edit and ends at `land_failed`; a gate failure ends at `gate_failed` with the commit recorded but **not submitted** (landed, undeployed); a gate pass ends at `submitted`, and the deploy outcome is `DEPLOYED` at the `auto` level but `HELD_FOR_PERSON` at `ramp` — so "submitted" is not "deployed", the autonomy level still decides. The land message carries the finding id and the candidate's rationale.

## Does not show

Nothing runs a real model, a real `suite.fix_check`, a real landing, or a real deploy — those are injected stubs/fakes; the pilot shows the wiring and the control flow, not that the live gate is sound or that a real land succeeds. It does not draft the candidate (that is `suite.fix_drafter`), judge the fix (that is the gate, `suite.fix_check`), or deploy (that is `AutoDeployer` at `auto`). A gate failure after a successful land is not reverted here — the commit stays on `main`, undeployed, for a breaker or a person; this step does not undo a landed commit.

## Possible attacks

The pilot acts only on a `Candidate` produced by the drafter from the payload-free brief and on the gate's verdict, both inside our own pipeline — an opponent cannot feed it directly. The risks are the ones already named upstream and downstream: a candidate that applies and passes a weak gate but weakens something else (the gate is the guard, not this step; a gate failure correctly stops the submit); a `find` string crafted to match in more than one place (refused — must be unique) or a zero-op that the drafter already rejects. A landed-but-failing commit sits on `main` until a breaker (11.12) or a person acts; nothing here bounds how long that is.

## Still exposed

The pieces that make the chain live: the **real lander** (the team landing, which runs the whole proof) and the **real gate** (`suite.fix_check` against the finding and a threshold) wired in place of the stubs; the **Anthropic primary source adapter** for the drafter; and above all **auto-rollback (11.11)** and the **circuit-breakers (11.12)** — a gate failure after a land, or a bad deploy at `auto`, has no automatic undo yet. All of it needs the live connector (11.4b) and the live service-level suite (11.5b) to be exercised against the real bank. Until then the chain runs only at `ramp` (every pass held for a person) with stubs.

## Decisions

- **Apply → land → gate → submit, in that order.** Decided by the session: the gate (`suite.fix_check`) checks the *landed* commit, as the hotfix loop in `CLAUDE.md` has it, so the commit must exist before the gate runs.
- **A gate failure leaves the landed commit in place, not reverted.** Decided by the session, may reverse: reverting a landed commit is its own commit and belongs to a breaker/person (11.12), not to this step; the commit is undeployed, so it is inert until someone acts.
- **A land failure reverts the working-tree edit.** Decided by the session: if the change never landed, the tree should not keep a half-applied fix.
- **"Submitted" defers to the autonomy level.** Decided by the session: the pilot hands every gate-passing fix to `AutoDeployer`, which deploys only at `auto`; the pilot never deploys directly, so the `off`/`ramp`/`auto` switch stays the single control point.

## For the shared files

- `PLAN.md`: 11.10 now has the apply-and-gate step too (`suite/fix_apply.py`, t313); the real lander/gate wiring and the Anthropic primary adapter remain. The model-free chain drafter → apply → land → gate → submit → executor is complete.
- `EXPOSURES.md`: extend "The fix drafter" section (or a short "The apply-and-gate step" subsection) with the four parts above — chiefly that a gate-failed landed commit has no automatic undo until 11.11/11.12, and the whole chain is stub-wired until the live asset.
- `DESIGN.md`: under "The autonomous hotfix loop", add the apply-and-gate step (`suite/fix_apply.py`): apply exactly-once, land, gate the landed commit, submit to the executor; "submitted" defers to the autonomy level. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- No new command (a library used by the loop). No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
