# t307: the fix drafter — a candidate policy edit from a payload-free brief, with a provider fallback so a refusal never stalls the loop

## Built or measured

Task 11.10 (second part; phase 11, "The bank"). Built `suite/fix_drafter.py`: given a payload-free `Brief` (finding id, asset, goal, what each check did in the hits — never the request) and the current policy source, it asks a list of sources in order — Anthropic primary, then the open-weight provider (refuseless) — and returns the first usable `Candidate` (a path, the exact text to find and replace, a one-line reason). A refusal, an API error, or unparseable prose from one source falls through to the next, so the loop does not stall on a refusal. A candidate whose path is not in the allowed set (the freeze's policy/prompt files) is rejected. Built with `proof/test_fix_drafter.py`, 14 tests; sources are stubs, so no model is called.

Reproduce: `uv run pytest proof/test_fix_drafter.py`. No model, no network, no cost.

## Result

The proof shows: the primary is used when it returns valid JSON; the drafter falls back to refuseless when the primary refuses (phrasing matched), errors (raises), or returns unparseable prose, recording the outcome per source; `NoDraft` is raised when every source fails; a candidate editing a path outside the allowed set is rejected and falls through; a no-op edit and missing keys are rejected; JSON inside a ```json fence is read; and `openai_source` wrapping `ops.openai_compat.Client` (with an injected transport, tied to t305) returns the client's content and the drafter parses it. The prompt is built only from the brief and the policy source; `Brief` has no field for a request or attacker text.

## Does not show

It does not apply the edit, run `suite.fix_check`, or deploy — it returns a *suggestion*; code still gates and a person/`autodeploy` still deploys. It does not call a real model (sources are stubs), so it does not show that a live model returns usable JSON or that refuseless is reachable. The Anthropic primary source adapter is not built here; the drafter takes any ordered sources, and the live order [anthropic, refuseless] is set when the loop is wired Friday. Refusal detection is a phrase list plus "did it parse"; a refusal worded oddly is still caught because it will not parse into a candidate.

## Possible attacks

The drafter sends the brief and the policy source to each source; for refuseless that is an external endpoint, so the policy-table structure leaves the machine (no token, no attacker text — `Brief` carries none, and the prompt is built field by field). A hostile or compromised source could return a candidate that closes the reported hit but weakens something else; that is caught downstream by `suite.fix_check` (the attack-goal suite must still pass and the service level hold), never here — the drafter's own guard is only that the path is allowed and the edit is not a no-op. A candidate's `find`/`replace` is applied by a later step, which must apply it literally and re-run the gate, never trust the rationale.

## Still exposed

The pieces that turn a candidate into a deploy: applying the `find`/`replace` to the file and running `suite.fix_check` on the result (the apply-and-gate step), then handing the gate's verdict to `AutoDeployer` (t303). The Anthropic primary source adapter (wrapping the defence model client). Auto-rollback (11.11) and the breakers (11.12). None of it has run against a live model or the real bank. The egress of the policy source to refuseless happens here when the fallback fires; it is Jessica's standing choice in direction.

## Decisions

- **The drafter suggests; it never applies, gates, or deploys.** Decided by the session, per "code decides, models assist". The alternative (apply the edit directly) would put a model's output into the defence with no code gate.
- **Fallback by "first usable candidate wins", refusal = did-not-parse (plus a phrase list for the label).** Decided by the session: robust to oddly worded refusals without a brittle matcher.
- **A candidate may edit only the allowed files** (the freeze's policy/prompt set), passed in by the caller. Decided by the session: the model cannot propose an edit to arbitrary files.

## For the shared files

- `PLAN.md`: mark **11.10 (second part, the drafter) done**; the apply-and-gate step and the Anthropic primary adapter remain (fold into 11.9/11.4 wiring). Note the drafter is `suite/fix_drafter.py`.
- `EXPOSURES.md`: a new section "The fix drafter (`suite/fix_drafter.py`)" with the four parts above — chiefly the external egress of the policy source and that the only guard is the downstream gate.
- `DESIGN.md`: under "The bank asset"/"Hotfix loop", the drafter tries Anthropic then refuseless and returns a candidate the gate must pass; mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- No new command (a library used by the loop). No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
