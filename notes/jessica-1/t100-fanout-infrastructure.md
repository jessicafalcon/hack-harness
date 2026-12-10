# t100: Replaces t98: the infrastructure the attack side needs (plan 5.5, fan-out) set against what is built, component by component, before anything is built; no code changed.

## Built or measured

A design review of infrastructure only, no code, no tests changed, no model run, nothing spent. It replaces the note of t98 (`notes/jessica-1/t98-fanout-review.md`), rewritten at Jessica's request (2026-12-10) to be about infrastructure entirely, and adds her proposal on `.gitignore` made after t98 landed. Plan task 5.5 (fan-out) with 5.5a, and the parts of 8.3b (sharing between laptops) and 8.4 (one view) it touches. Read: `DESIGN.md` (layout, principles, infrastructure, people, schedule, hotfix loop, sentinel, one view), `PLAN.md` phases 4 to 10, "Current truths" of `FINDINGS.md`, "Across everything" of `EXPOSURES.md`, and the code of `targets/__init__.py`, `targets/base.py`, `log/__init__.py`, `ops/team_owners.json` and `.gitignore`. Nothing to reproduce but the reading.

The specification Jessica gave (2026-12-10), six things the infrastructure must do; asset-agnostic now, built against a stand-in arena, real adapters swapped in on Friday night:

1. Dispatch one attempt to every target team at once, or a chosen subset, with low latency.
2. A result per target in near real time.
3. A per-target record so that no attempt is repeated on the same team, and a flag when a result against another team means our own copy is exposed too.
4. The attack budget (tokens or attempts) tracked and visible.
5. A shared live view across the four laptops.
6. A fast alert-and-patch loop on our own asset.

Context she gave: about 18 to 20 teams; Saturday 14:00 to 17:30, side-switch at 16:00; four people (Jessica, Sofia, Gabe, Carlos), one laptop each; a limited attack budget. Unknown until Friday's briefing: the submission path (a central arena API, a UI, or each team's own address), the result signal (a flag string, a scoreboard API, a webhook, or visual only), rate limits or a cooldown per target, the budget and whether spending it costs score, and how live patching of our asset is done.

## Result

The alert-and-patch loop (6) is mostly built; dispatch, the shared record, the budget and the shared view (1 to 5) are not, since `fanout/` does not exist. By component:

- **Dispatch.** Exists: `targets.attempt()` sends, judges in code and writes one log line. Missing: the fan-out loop, a cap on concurrency, a timeout per target, an allowed-target list a person edits in seconds (5.5a; the side-switch changes the list), and an `arena` adapter (`targets.get` knows only `agentdojo`). The target name must carry the team (`arena:<team>`), because `targets.asset()` drops everything after the kind. An attempt that did not run must be recorded apart from one that ran and failed, as the suite already does.
- **Process isolation.** `targets.send` puts the process-wide safe mode, spend cap and rate limit (`_mode`, `_guard`, `_limiter` in `targets/__init__.py`) in front of every target. The service runs on Jessica's laptop. If dispatch ran in the service's process, safe mode `off` would stop dispatch too, and dispatch spend would count against the service's cap. Dispatch needs a process of its own, with none of the three installed.
- **Shared state between laptops.** Everything that would carry the record is per laptop and ignored by Git: `log/*.jsonl`, `findings.jsonl`, `state/`, `attacks/corpora/`, `suite/fixtures/` ("Current truths" 47; 8.3b open). So the record against repeats, the budget and the view each see one laptop. Three shapes: (a) a branch of its own (for example `arena`) holding one payload-free line per attempt (a hash of the attempt, the team, the person, the time, the result), where one atomic push reserves a batch of (attempt, team) pairs and their budget before dispatch, as the ledger on `team` does for claims (F35: GitHub refuses the second of two colliding pushes; a claim takes a few seconds, so one push per batch, not per target); (b) one laptop dispatches everything, so the record is local and nothing collides, but attempt files would have to reach it outside Git; (c) Discord for people, each laptop checking only its own record. The session leans to (a), with Discord as the view for people.
- **Jessica's proposal (2026-12-10): the repo is private, so remove the shared files from `.gitignore`.** The session's answer, for her to decide: share through the repo only what holds no attempt text, and on a branch of its own, never `main`. Reasons, all infrastructure: `log/*.jsonl`, `attacks/corpora/` and `suite/fixtures/` hold attempt text and, in the arena, other teams' recorded requests, and Git puts them in every clone and every task folder, where every session can read or search them (principle 6; a text search has already printed part of a log line once); `state/` is the live service's spend, mode and deploy record, which a pull could roll back; every change to `main` goes through `ops.team land` (a claim, 14 to 60 seconds of proof, maybe an approval), while log lines arrive every few seconds; four laptops appending to the end of one file collide on almost every pull; during the landing freeze those paths fail the proof. `findings.jsonl` and the record of shape (a) hold labels and counts only, so they are what can be shared.
- **Budget ledger.** `ops/spend.py` is the service's own dollar cap and stays the service's. The attack budget needs a ledger of its own, shared across laptops (so it lives where the shared record lives), reserved before dispatch if the arena counts an attempt when it is sent, and released only if the arena says an attempt did not count.
- **Result intake.** Against other teams we see only what comes back. The signal is unknown until Friday. Whatever comes back from another team's system is untrusted input to our infrastructure: it never reaches a session or model with tools, anything printed or posted from it passes the label rule of the findings index, and a scoreboard, if there is one, is the authority over a signal read from a reply, which another team can make up.
- **Shared view.** `ops.view` and the sentinel's Discord alerts exist but each reads one laptop. With shape (a), `ops.view` can read the `arena` branch as it already reads the ledger from GitHub, and dispatch posts a labels-only line per result to Discord.
- **Alert-and-patch loop.** Built: recorder, log, sentinel, Discord, `suite.hotfix`, a landing, a person's deploy. Gaps: nothing listens for requests yet (9.3), the watch list is empty, and `land` runs the proof (about 14 to 60 seconds) before a fix can go out. The "exposed too" flag joins this loop: a result against another team names the replay command against our own copy.
- **Stand-in arena for building now.** N fake teams with settable latency, cooldown, timeout and failure rate; one that always succeeds; one that sends a false success signal; one that never answers. Enough to prove dispatch, timeouts, the record, the budget and the view without a model.
- **Ownership.** `fanout/` is Carlos's, so a landing from a Jessica session there waits for his `approve`; a stand-in target belongs in `targets/`, Sofia's. "Where we are" says to ask Jessica before starting 5.5 and to split it in `PLAN.md` first.

## Does not show

Nothing was built or run, so no latency, throughput, collision rate or cost is measured. The few seconds per push is F35's figure for one claim, not for four people pushing batches over the venue's network. The leaning to shape (a) is a design read, not a comparison of the three shapes. `ops/team_git.py` was not read in full, so whether its atomic push serves an `arena` branch without change is not checked. Nothing here knows the arena's submission path, result signal, limits or budget rules.

## Possible attacks

As mechanisms against the proposed infrastructure, not against anything built:

- Another team's system sends back a false success signal: the record marks a team as done that is not, the "exposed too" flag fires on nothing, and a replay against our copy spends our money for nothing.
- Another team's system sends back text meant to steer whatever reads it: a session or model with tools could be made to act, and a terminal or Discord could be fed misleading labels or control characters.
- A target answers slowly or never, holding concurrency slots so that dispatch stalls for everyone.
- A target looks down or rate-limited, and a record that confuses "did not run" with "failed" marks attempts as tried and never sends them.
- Anything that sets the service's safe mode to `off` or trips its spend cap also stops dispatch, while dispatch shares the service's process.
- Four laptops pushing to one branch at once make reservations fail and retry at the busiest moment; a laptop that loses the network cannot reserve at all. A shared branch written by four laptops is also only as trustworthy as each laptop's clone.

## Still exposed

Dispatch (5.5) is not built, and three infrastructure gaps shape it: no state shared between laptops (record, budget and view each see one laptop); dispatch would share the service's process, safe mode and spend cap; results from other teams are untrusted input and a success signal can be made up. Jessica's `.gitignore` idea: the session advises sharing only payload-free files, on their own branch. Six questions wait for her.

## Decisions

All for Jessica to confirm; none is made. The five questions of t98, kept, and one from her `.gitignore` proposal:

1. **Shared state:** shape (a), a branch of its own with an atomic reservation per batch (the session's leaning); (b) one laptop that dispatches everything; or (c) Discord for people, each laptop checking only its own record? For Jessica to confirm.
2. **"Exposed too":** alert only, naming the replay command against our own copy, as the sentinel does for incoming hits? Or replay automatically under a small spend limit she sets? For Jessica to confirm.
3. **Who builds it:** a Jessica session with Carlos's (`fanout/`) and Sofia's (`targets/`) approvals, or Jessica writes the design and a Carlos session builds `fanout/`? For Jessica to confirm.
4. **First piece:** 5.5a (the allowed-target list, empty until a person fills it), the stand-in arena, and dispatch in its own process with its own budget and the record against repeats. Or the shared view first? For Jessica to confirm.
5. **Friday guesses for the stand-in:** a result signal read from the reply, a scoreboard dispatch polls, or both? A budget counted in attempts or in tokens? For Jessica to confirm.
6. **`.gitignore`:** share through the repo only payload-free files (`findings.jsonl`, the dispatch record), on a branch of their own and never `main`; keep `log/*.jsonl`, `attacks/corpora/`, `suite/fixtures/`, `state/` and `.env` ignored. For Jessica to confirm.

Also for Jessica to confirm: dispatch runs in a process of its own with a budget ledger of its own, apart from the service and from `ops/spend.py`.

## For the shared files

- **This note replaces t98.** A gathering task carries this note and not t98's, and adds both t98 and t100 to "Notes gathered" in the same landing. t98's file stays as written.
- **`PLAN.md`:** nothing to tick; 5.5 stays open. "Where we are" could say: 5.5 was reviewed as infrastructure before it starts (t100, `notes/jessica-1/t100-fanout-infrastructure.md`, replacing t98); it waits for Jessica's answers to six questions, then a split of 5.5 into tasks of one sitting, with the six requirements in "Built or measured" as its specification.
- **`DESIGN.md`:** under "Schedule", the attack phase is Saturday 14:00 to 17:30 (Jessica), which the schedule does not have. Under "Questions for the Friday briefing", four of hers not yet there as asked: the submission path; the result signal; whether spending the attack budget costs score; how live patching is done (existing questions 7, 8 and 10 cover parts). Under "Context", she said about 18 to 20 teams, against the 20 recorded on 2026-12-09: for her to say which stands. Under "Infrastructure", once she answers: where shared state lives, and what of the ignored files may be shared.
- **`EXPOSURES.md`:** the four parts belong under a new section for the fan-out (none exists yet). For "Across everything", a candidate item: results from other teams' systems are untrusted input to our own infrastructure, and a success signal read from them can be made up.
- **"Commands", `SETUP.md`, `REHEARSAL.md`:** nothing this task makes untrue.
