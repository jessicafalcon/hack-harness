# t303: the debounced auto-deploy executor — pushes gate-passed fixes out when the level is `auto`, paced

## Built or measured

Task 11.9 (phase 11, "The bank"). Added `AutoDeployer` and `Outcome` to `ops/autodeploy.py`: the thing that fires a deploy without a person once the level is `auto`. It is handed a commit and the gate's own yes/no (`suite.fix_check`), and decides only *whether to deploy now*. Two guards stop a flood of fixes from becoming a flood of restarts: a minimum gap that coalesces a burst into one deploy of the newest commit (which, as the tip of `main`, already carries the earlier fixes), covering every finding queued since the last deploy; and a deploy rate limit reusing `ops.limits.rate_only`. It reads the level every time; at `off`/`ramp` it deploys nothing and says a person must. Built with 8 tests added to `proof/test_autodeploy.py` (18 in all). `deployer` is anything with `deploy(commit, *, by)`; a fake records calls, so no git or process runs in the proof.

Reproduce: `uv run pytest proof/test_autodeploy.py`. No model, no network; nothing spent.

## Result

The proof shows: a fix that failed the gate deploys nothing; at `off`/`ramp` a fix is held for a person; at `auto` it deploys, naming the commit and the findings covered; a burst of three inside the gap collapses to one deploy of the newest commit covering all queued findings (the middle commit is never deployed); a rate limit debounces the second deploy and a later `flush` sends it; `flush` with nothing pending says so; and if a person drops the level to `off` mid-burst, the pending fix is held, not auto-deployed. `min_gap_seconds` and `max_per_minute` default to off (no gap, no cap) — arena values a person sets before trusting `auto`.

## Does not show

It does not draft a fix, run the gate, roll back, or page anyone — it is handed the gate's verdict and only paces the deploy. It never runs against a real service here (the deployer is a fake); the real `Deployer` starts a process and the live gap is its start time. It does not itself know whether a fix is good, only whether the gate passed; a wrong gate verdict in means a wrong deploy out. The debounce coalesces by "newest commit wins", which assumes each fix lands as a commit on `main` whose tip carries the earlier fixes — true for sequential landings, not for a commit that reverts one.

## Possible attacks

The executor acts only on a commit plus a gate pass, both produced inside our own pipeline, so an opponent cannot submit to it directly. The risks are downstream of a bad gate verdict (an over-narrow or steered fix that passed `suite.fix_check`) and of the pace values: too loose a rate and a flood of findings becomes a flood of restarts (service gaps, EXPOSURES item 6); too tight and a real fix waits behind the gap while attacks land. Neither auto-rollback nor a circuit-breaker is here to catch a bad deploy — those are 11.11 and 11.12.

## Still exposed

The safety nets below the executor: **auto-rollback on a service-level dip** (11.11), which needs the live service-level signal (the connector 11.4 and the live service-level suite 11.5b) and is the real guard against an over-blocking fix that scores us zero; and the **circuit-breakers** (11.12) that page a person on service health, deploy rate, an out-of-allowlist fix, or repeated gate failures. The pace values are unset. The drafter that produces the commit (11.10) is not built. So the executor should run only at `ramp` (where it holds for a person) until auto-rollback exists and the pace values are set; `auto` without 11.11 has no net.

## Decisions

- **The executor paces but never judges.** It takes the gate's verdict as given. Decided by the session: judging stays in `suite.fix_check` (code), per "code decides".
- **Coalesce by newest commit, accumulate findings since the last deploy.** Decided by the session (the tip of `main` carries prior fixes, so one deploy covers the burst); may reverse if fixes ever land out of order.
- **Pace values default to off, set for the arena.** Decided by the session, like the other limits.

## For the shared files

- `PLAN.md`: tick **11.9 done**; note it should run at `ramp` only until 11.11 (auto-rollback) exists and the pace values are set.
- `EXPOSURES.md`: extend "The deploy-autonomy level (`ops/autodeploy.py`)" (from t301) with the executor's four parts — chiefly that there is no rollback/breaker net yet, so `auto` is unsafe until 11.11.
- `DESIGN.md`: under "Loops run by agents"/"The bank asset", the executor paces deploys (min-gap coalescing + rate limit) and reads the level; judging stays in the gate. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- No new command (the executor is a library used by the loop/sentinel, not a CLI). No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
