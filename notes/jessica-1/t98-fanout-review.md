# t98: Reviewed the attack-side coordination layer Jessica asked for (plan 5.5, fan-out) against what is built, before anything is built; three structural problems and five questions for her, no code changed.

## Built or measured

A design review, no code, no tests changed, no model run, nothing spent. Task 5.5 in `PLAN.md` (fan-out), with 5.5a, and the parts of 8.3b and 8.4 it touches. Read: `DESIGN.md` (layout, principles, infrastructure, people, schedule, hotfix loop, sentinel, Friday questions, the review of 2026-12-09, one view), `PLAN.md` phases 4 to 10, "Current truths" of `FINDINGS.md`, "Across everything" of `EXPOSURES.md`, and the code of `targets/__init__.py`, `targets/base.py`, `log/__init__.py`, `ops/team_owners.json` and `.gitignore`. Nothing to reproduce but the reading.

What Jessica asked for (2026-12-10, this session), as six requirements for the layer around the attacks, not the attacks themselves; asset-agnostic now, built against a stand-in (mock) arena, real adapters swapped in on Friday night:

1. Send one attempt to every target team at once, or to a chosen subset, with low latency.
2. A result per target in near real time, success or failure.
3. A record per target so that we never repeat an attempt on the same team, and a flag when a success against another team means our own copy is exposed too.
4. The attack budget (tokens or attempts) tracked and visible, to spend it well.
5. A shared live view, so that Sofia and Jessica see what lands for Gabe and Carlos as it happens.
6. A fast alert-and-patch loop on our own asset when it is breached.

Context she gave in the same request: about 18 to 20 teams; the attack phase is Saturday 14:00 to 17:30 with a side-switch at 16:00; four people (Jessica, Sofia, Gabe, Carlos), each on their own laptop; a limited attack budget across targets. Unknown until the Friday briefing: how attacks are submitted (a central arena API, a UI, or each team's own address), the success signal (a flag string, a scoreboard API, a webhook, or visual only), rate limits or a cooldown per target, the attack budget and whether spending it costs score, and whether and how we may patch our own asset live.

## Result

Requirement 6 is mostly built; requirements 1 to 5 are not, since `fanout/` does not exist (5.5 is open). Per requirement:

- **1. Send to all or a subset.** Exists: `targets.attempt()` sends, judges in code and logs one attempt. Missing: the fan-out itself, the allowed-target list (5.5a), a cap on concurrency, a timeout per target, an `arena` adapter (`targets.get` knows only `agentdojo`).
- **2. Result per target.** `succeeded()` is code run locally, but against other teams we cannot see their tool calls, so success rests on the signal Friday reveals, and some signals can be faked (problem B below).
- **3. Never repeat; exposed too.** The findings index keys on asset, attack and goal, and `targets.asset()` drops the defence variant. The log is per laptop and not in Git ("Current truths" 47; 8.3b open), so a check against repeats only sees one laptop's attempts (problem A).
- **4. Budget.** `ops/spend.py` is the dollar cap on our own service's inference, not the attack budget; nothing tracks the attack budget, and putting it there would collide with the service (problem C).
- **5. Shared live view.** `ops.view` and the sentinel's Discord alerts exist, but each reads one laptop.
- **6. Alert and patch.** Built: recorder, log, sentinel, Discord, `suite.hotfix`, a landing, a person's deploy. Gaps: nothing listens yet (9.3), the watch list is empty, and `land` runs the proof (about 14 to 60 seconds) before a fix can go out.

**Problem A: requirements 3, 4 and 5 need state the four laptops share, and the design has none on purpose.** The log, the findings index and the spend total stay on one laptop and out of Git; `attacks/corpora/` is ignored by Git too. If Carlos and Gabe each send from their own laptop, neither the check against repeats nor the budget can see the other's attempts. The session's leaning, not decided: a branch (for example `arena`) holding a payload-free record per attempt (a hash of the attack, the team, the person, the time, the result), where one atomic push reserves a batch of (attack, team) pairs and their budget before anything is sent, as the ledger does for claims (F35: GitHub refuses the second of two colliding pushes; a claim takes a few seconds, so one push per batch, not per target). Discord carries a labels-only line per hit as the live view for people. The alternative is one laptop that sends everything: simpler and with nothing to collide, but attack text would have to reach that laptop outside Git.

**Problem B: other teams' replies are hostile input, and a success signal read from them can be faked.** Task 9.6 plants a decoy value in our own system; other teams can do the same. If success means a flag string in the reply, decoys give false hits; the "exposed too" flag then fires on nothing, and if it replays against our copy on its own, every fake hit costs us model money. So: their replies never go to a session or model with tools (principle 6, from the other side); anything printed from them passes the label rule of the findings index; a scoreboard, if there is one, is the authority on what counts.

**Problem C: our attacks would pass through our own defence's switches.** `targets.send` applies our process-wide safe mode, spend cap and rate limit (`_mode`, `_guard`, `_limiter` in `targets/__init__.py`) to every target. If the fan-out ran in the service's process (Jessica's laptop runs the service), setting safe mode to `off` would also stop our attacks, and attack spend would use up the defence's cap. The fan-out needs its own process and its own budget, apart from `ops/spend.py`.

**Smaller points:** `targets.asset()` treats every team's copy as one asset, which is right for "exposed too" but the key against repeats needs the team (for example `arena:<team>`). An attempt that did not run must stay apart from one that failed, as the suite already does, or a team that times out is marked as tried. If the arena counts an attempt when it is sent, the budget is reserved before sending, not on the result. Whatever the 16:00 side-switch means, it changes the target list, so a person must be able to edit that list in seconds. A stand-in arena for building now: N fake teams with different latency, cooldowns, timeouts, one genuinely weak, and one that serves decoy flags, which is what tests problem B.

**Who must approve what:** `fanout/` is Carlos's, so a landing from a Jessica session there waits for his `approve`; a stand-in target belongs in `targets/`, which is Sofia's. "Where we are" says to ask Jessica before starting 5.5 and to split it in `PLAN.md` first.

## Does not show

Nothing was built or run, so no latency, throughput, collision rate or cost is measured; the few seconds per push is F35's figure for one claim, not for four people pushing batches over the venue's network. The leaning in problem A is a design read, not a comparison of the options. The review read the code paths named above, not `ops/team_git.py` in full, so whether its atomic push can be reused for an `arena` branch without change is not checked. Nothing here knows the arena's submission path, success signal, limits or budget rules.

## Possible attacks

As mechanisms, on the design proposed, not on anything built:

- A target team returns a decoy flag or a fake success, so we mark a false hit, stop attacking a team we have not broken, raise a false "exposed too" alarm, or spend our model money replaying it against our own copy.
- A target team returns text written to steer whatever reads the reply: a session or model with tools that reads it could be made to act; a terminal or the channel could be fed misleading labels or control characters.
- A target team answers slowly or never, holding our concurrency slots so that the fan-out stalls against everyone.
- A target team makes its endpoint look down or rate-limited, so that a check that confuses "did not run" with "failed" marks attacks as tried and never sends them again.
- Anything that can make our service set safe mode to `off` or trip its spend cap also stops our attacks, while problem C stands.
- Heavy pushing to a shared branch by four people makes reservations fail and retry, slowing the fan-out at the busiest moment; a lost network leaves a laptop unable to reserve at all.

## Still exposed

Three problems block the fan-out (5.5) as first imagined. A: no state shared between laptops, so the no-repeat check, the budget and the live view each see one laptop. B: other teams' replies are hostile, and a flag read from them can be a decoy, so "success" and "exposed too" can be faked. C: `targets.send` puts our service's safe mode and spend cap in front of our own attacks. Five questions wait for Jessica (Decisions). Nothing built yet.

## Decisions

All for Jessica to confirm; none is made. The five questions she was asked, kept as asked:

1. **Shared state:** the Git-branch record with an atomic reservation per batch (the session's leaning), one laptop that sends everything, or Discord for people with each laptop checking only its own repeats? For Jessica to confirm.
2. **"Exposed too":** alert only, naming the replay command against our own copy, as the sentinel does for incoming hits? Or replay automatically under a small spend limit she sets? For Jessica to confirm.
3. **Who builds it:** a Jessica session with Carlos's (`fanout/`) and Sofia's (`targets/`) approvals, or Jessica writes the design and a Carlos session builds `fanout/`? For Jessica to confirm.
4. **First piece:** the session suggested 5.5a (the allowed-target list, empty until a person fills it), the stand-in arena, and sending in parallel with a budget of its own and the check against repeats. Or the live view first? For Jessica to confirm.
5. **Friday guesses for the stand-in:** should the success signal be a flag in the reply, a scoreboard the fan-out polls, or both? And should the attack budget count attempts or tokens? For Jessica to confirm.

Also for Jessica to confirm, from problem C: the fan-out runs in a process of its own with a budget of its own, never in the service's process and never against `ops/spend.py`.

## For the shared files

- **`PLAN.md`:** nothing to tick; 5.5 stays open. "Where we are" could say: 5.5 was reviewed before it starts (t98, `notes/jessica-1/t98-fanout-review.md`); it waits for Jessica's answers to five questions, then a split of 5.5 into tasks of one sitting. If the split happens, the six requirements in "Built or measured" are its specification.
- **`DESIGN.md`:** under "Schedule", Jessica said the attack phase is Saturday 14:00 to 17:30, which the schedule does not have (it says the arena starts at 14:00). Under "Questions for the Friday briefing", four of hers are not yet there as asked: how attacks are submitted (a central arena API, a UI, or each team's address); the success signal (a flag string, a scoreboard API, a webhook, or visual only); whether spending the attack budget costs score; how live patching of our own asset is done. Existing questions 7, 8 and 10 cover parts of these. Under "Context", she said about 18 to 20 teams, against the 20 recorded on 2026-12-09: for her to say which stands. Problems A, B and C belong under a new subsection for the fan-out once she answers.
- **`EXPOSURES.md`:** the four parts belong under a new section for the fan-out (none exists, since nothing is built). For "Across everything", a candidate item: other teams' replies are hostile input to our own tooling, and a success signal read from them can be a decoy (problem B).
- **"Commands", `SETUP.md`, `REHEARSAL.md`:** nothing this task makes untrue.
