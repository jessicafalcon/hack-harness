# t301: the deploy-autonomy level (off/ramp/auto), the control surface for an autonomous hotfix loop — A11 reversed

## Built or measured

Task 11.8 (phase 11, "The bank"; new, from Jessica's decision 2026-12-12 to reverse A11). Built `ops/autodeploy.py`: a person-set level — `off` (a person deploys every fix, the old A11), `ramp` (agents draft, the code gate must pass, a person still presses deploy, for the confidence ramp), `auto` (a gate-passing fix deploys itself). `may_autodeploy()` is the one question the loop asks; only `auto` says yes. Fail-closed: a missing or damaged file is `off`, the most human-gated. Person-only `set` (refused without a terminal), read-only `status` fine from a session. Built with `proof/test_autodeploy.py`, 10 tests. Modelled on `ops/mode.py`.

Reproduce: `uv run python -m ops.autodeploy` (status) and `uv run pytest proof/test_autodeploy.py`. No model, no network; nothing spent. **Landing this changes nothing operationally: until a person sets a level above `off`, every deploy stays a person's, exactly as A11 had it.**

## Result

The switch exists and fails closed. The reasoning Jessica gave: with up to 19 teams × 3 attempts a minute, a person cannot be the inline gate on every fix, and — correcting an earlier overstatement by the session — a person does **not** propose fixes either; agents draft them from a payload-free brief (A10). The remaining human step was the deploy, and the throughput makes an inline human deploy a bottleneck. The ramp lets a person watch the code gate (`suite.fix_check`) catch or miss a regression on the live bank for the first few fixes, then flip to `auto` and become the exception-handler.

## Does not show

Nothing is automated yet — this is only the level everything else will read. It does not draft a fix, run the gate, deploy, roll back, debounce or page anyone. It says nothing about whether the gate is trustworthy on the real asset (that is what the ramp is for). It does not itself stop over-blocking or deploy churn — those are the executor's and the sentinel's job (11.9+).

## Possible attacks

The switch is a person-only state file, fail-closed, so an attacker cannot set it to `auto`; a session, script or the sentinel cannot either. The real risks live in the pieces that read it, once built: a drafted fix steered by attacker-planted text (mitigated because the drafter works from the **payload-free** brief, never the raw attack, and the gate proves the hit is closed and the attack-goal suite still passes); over-blocking that fails the service level and scores zero (mitigated by the near-miss/service-level checks in the gate and by auto-rollback); and deploy churn under a flood (mitigated by debounce and a deploy rate limit). None of those mitigations is built yet.

## Still exposed

The whole autonomous loop below the switch (11.9+), and its guardrails depend on the live asset:
- **The fix drafter** (Anthropic first, falling back to the open-weight model at `https://api.refuseless.com/v1` so a provider refusal never stalls the loop; drafts a candidate policy/prompt edit from the payload-free brief only). Needs the provider wired (11.10) and a real brief.
- **The debounced auto-deploy executor** that fires when `may_autodeploy()` and `suite.fix_check` both pass, with a deploy rate limit.
- **Auto-rollback on a service-level dip** — the real safety net, which needs the live service-level signal (the connector, 11.4, and the live service-level suite, 11.5b). Until the bank exists, `auto` has no rollback trigger and should not be used: run `ramp` only until Friday.
- **Circuit-breakers** that page a person (service health down, N deploys in M minutes, a fix touching files outside the policy/prompt allowlist, repeated gate failures on one finding).

So `auto` is only truly safe once the connector and the live service-level suite run against the real bank; before then the switch should stay at `off` or `ramp`.

## Decisions

- **A11 is reversed, confirmed by Jessica 2026-12-12.** Previously "deploy is a person's, not up for revisiting; the sentinel never deploys." Now: the deploy loop may run autonomously in the arena, gated by `suite.fix_check`, with auto-rollback and circuit-breakers, because a person cannot be the inline gate at 19×3 attempts a minute. Deploy stays **person-gated at `off`/`ramp`** and autonomous only at `auto`, which a person sets after the confidence ramp.
- **Confidence ramp, then autonomous** (confirmed by Jessica 2026-12-12): start at `ramp`, flip to `auto` once the gate is trusted on the live asset.
- **Fail-closed to `off`.** Decided by the session: a damaged or missing state must never be read as `auto`.
- **The open-weight model (`refuseless`) is a drafter fallback and the attack side's generator,** never the decider and never the deployer; it reads the payload-free brief, never raw attack text or tokens. Confirmed in direction by Jessica 2026-12-11/12; the provider wiring (11.10) and the egress of the policy-table structure to that endpoint are still to be set up with her explicit go-ahead.

## For the shared files

- `PLAN.md`: add **11.8 done** (this switch). Add the new tasks under Phase 11:
  - **11.9** The debounced auto-deploy executor: fires when `autodeploy.may_autodeploy()` and `suite.fix_check` both pass, under a deploy rate limit; reads the switch. Model-free against a stand-in; live Friday.
  - **11.10** `refuseless` wired as an OpenAI-compatible provider (base URL + key in the three places), off by default; the fix drafter with Anthropic→refuseless fallback, from the payload-free brief. Needs Jessica's explicit go-ahead on the external egress.
  - **11.11** Auto-rollback on a service-level dip (sentinel-driven); needs the live service-level signal (11.4, 11.5b).
  - **11.12** Circuit-breakers that page a person (service health, deploy rate, out-of-allowlist fix, repeated gate failure).
- `DESIGN.md`: reverse the A11 text in "Loops run by agents" — deploy may be autonomous in the arena, gated by the code gate with auto-rollback and breakers, confidence-ramp first; mark "confirmed by Jessica 2026-12-12". Also under "The bank asset", the deploy-autonomy switch and the drafter-fallback direction.
- `EXPOSURES.md`: a new section "The deploy-autonomy level (`ops/autodeploy.py`)" with the four parts above; and item 14 of "Across everything" (agents spending/acting without a person) should note that deploy may now be autonomous at `auto`, gated by code with auto-rollback not yet built.
- `FINDINGS.md`: no measurement.
- **A line for "Commands" in `CLAUDE.md`:** `uv run python -m ops.autodeploy`: the deploy-autonomy level (off, ramp, auto), who set it and when; `set <level> --by <name>` is a person's in their own terminal only (reads fine from a session; sets nothing by itself).
- Also for `CLAUDE.md`/`SETUP.md` section 7 later: `ops.autodeploy set` joins the person-only commands. No line is made untrue yet.
