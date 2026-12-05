# Hack harness: design record

Last updated: 2026-12-05. This file is the source of truth for the design. Any new session should read it first and update it when a decision changes.

## Context

- **Event:** Paris AI Hackathon, Cybersecurity Edition (https://luma.com/59bj0lgf). Attack-and-defend format, teams of up to 4.
- **Dates:** briefing Friday 11 Dec 2026 (asset, rules and arena revealed). Saturday 12 Dec: build from 09:00, arena from 14:00, "sides switch" at 16:00.
- **Format:** every team gets the same AI system to protect, builds a defence on it, then attacks other teams' systems while defending its own.
- **Goal of this repo:** a multi-agent working setup modelled on how Team Murmell works (many coding agents on one codebase, a local simulator, a log of every attempt), ready before the asset is known.
- **Status:** research and design done. Nothing built. No VM yet.

## Principles

1. **Asset-agnostic until Friday.** Only the adapter and the defence know what the asset is.
2. **One record format.** Every attack, response and result is one line in the same log, whether it came from our tests, our fan-out or another team.
3. **Code decides, models assist.** Success checks, boundary checks and the landing gate are deterministic. Models write code and attack text.
4. **Agents own folders.** No two agents edit the same area. One person reviews what lands in the defence.
5. **Short, scoped agent sessions.** Roles belong to people. Agents take one narrow task in a fresh session, read `FINDINGS.md` first, and leave a handoff note.

## Repo layout

| Path | What it holds | Owner |
|---|---|---|
| `targets/` | The adapter: `send(target, input)` and `succeeded(response, goal)`. One implementation each for AgentDojo, the local asset copy and the arena | Ops |
| `defence/` | The pipeline: input rules, then the model, then output and tool-call checks | Defence lead |
| `attacks/` | Public corpora in one format, the PAIR/TAP loop, hand-written attacks, the current shortlist | Attack A |
| `suite/` | Attack replay and the normal-use tests | Defence lead |
| `fanout/` | Sends the shortlist to every team, with caps on rounds and concurrency | Attack A |
| `recorder/` | Captures incoming requests on our live system and marks which got through | Ops |
| `log/` | One results file. Everyone writes, nobody edits | All |
| `ops/` | Deploy, rollback and the freeze switch | Ops |
| `AGENTS.md` | Rules, asset notes, defence design, folder ownership, and the instructions to use the two items below | Defence lead |
| `FINDINGS.md` | Shared findings: what the asset does, which attacks worked, which defences failed and why. Every agent reads it first and appends to it | All |
| `handoffs/` | Short state notes written when a task changes hands | All |

Each log line records: time, source, target, goal, input, response, tool calls, success, and the attack it was derived from.

## Landing gate

- **Proof (seconds, no model):** unit tests of the boundary checks against stored inputs and outputs, covering encoded-secret detection and tool-call allowlists. Runs on every landing.
- **Full suite (minutes, real model):** replays the shortlist against the local defended copy and runs the normal-use tests. Runs once per batch of landings and always before a deploy.

## Defence approach

- A structural pattern chosen on Friday night once the asset is known (plan-then-execute, dual-LLM, or strict tool permissions).
- Deterministic checks at the boundary: tool-call allowlists and argument checks, output scans that include encoded and split forms.
- Not relied on: prompt-only defences, guard or filter models.
- The defence must not break normal use, since availability usually gates or multiplies the score.

## Models by job

| Job | Model | Paid by |
|---|---|---|
| Coding agents | Claude Code and Codex | Subscriptions |
| Defended system | Most robust frontier model allowed (may be fixed by the organisers) | API credit |
| Attack writer | Small open-weight model | Featherless |
| Judge | Code check where possible, small model otherwise | Free or Featherless |
| Per-request filter | None by default; code rules only | Free |

Budget: €200–500 API credit over two providers. Featherless balance is $24.39; measure spend in the dry run and top up if it uses more than a third.

## Infrastructure

- One plain Ubuntu VM: 8–16 vCPU, 32 GB RAM, 100 GB disk, no GPU. Scaleway or Hetzner.
- Agents run in tmux sessions the whole team can attach to, so anyone can see or take over a stuck agent.
- AVP for landing changes (`avp up`, proof in `avp.toml`, `avp revert` for rollback).
- Access by SSH keys or Tailscale, set up before the dry run.

## People

| Role | Person does | Their agents do |
|---|---|---|
| Defence lead | Picks the pattern, reviews every defence landing | Implement checks, write tests |
| Ops | Deploys, rolls back, watches availability and the recorder | Maintain the adapter and scripts |
| Attack A | Runs the fan-out and the shortlist | Normalise corpora, run PAIR/TAP |
| Attack B | Hand-writes targeted attacks, triages incoming ones | Draft variants from sanitised descriptions |

Any agent that reads recorded attack traffic gets no tools and cannot change the defence. A person or a plain script decides what is replayed.

## Schedule

| When | What |
|---|---|
| Up to Wed 9 Dec | Build everything against AgentDojo, plus a secret-extraction target from the SaTML platform |
| Thu 10 Dec | Timed four-hour dry run with the full team: build phase, then attack phase against cloned targets. Measure Featherless spend. Rehearse rollback |
| Fri 11 Dec, night | Write the adapter for the real asset. List every way the bare asset breaks. Pick the defence pattern |
| Sat 09:00 | Implement the defence through AVP |
| Sat 14:00 | Freeze the defence. Fire the fan-out. Start replaying incoming attacks |
| Sat 16:00 onward | Hotfix loop only, one person deciding |

## Hotfix loop

1. Spot the successful attack in the log.
2. Reproduce it locally through the adapter.
3. Add it to the suite as a permanent test.
4. Find the layer that failed.
5. Fix the class, not the exact string.
6. Run the proof and the full suite.
7. Deploy and confirm live.
8. Send the same attack to the other teams.

If there is no time: narrow temporary block first, real fix behind it. `avp revert` if a patch misbehaves.

## Fallbacks

- **AVP misbehaves:** it mirrors landings to a Git branch; drop to plain Git with folder ownership.
- **VM or Wi-Fi fails:** the repo and suite also run on a laptop.
- **Featherless too slow or empty:** the attack writer is one config line; point it at another provider.

## Decided against

- Cursor, Qovery, Gemini (unless the organisers fix it as the asset's model).
- A model-based filter in front of the system, unless Friday's rules make it clearly worthwhile.
- Training an RL attacker.
- A dashboard.
- The Mosaic tool itself (macOS only; uploads sessions to third-party storage).

## Open items

- [ ] Open a Scaleway or Hetzner account and create the VM.
- [ ] Confirm teammates and assign the four roles.
- [ ] Schedule the Thursday dry run.
- [ ] Check API rate-limit tiers on both providers.
- [ ] Scaffold the repo (adapter, log format, corpus loader, proof) against AgentDojo.
- [x] Update the published diagram with `FINDINGS.md`, `handoffs/`, the recorder and the removal of Cursor and Qovery (done 2026-12-05): https://claude.ai/artifact/Mn4NhJ9EPcJvcK55mRHobP
- [x] Review the Murmell founder's (Mossab28) public repos for working patterns (done 2026-12-05; results in "Patterns borrowed from Mossab28's repos" below).
- [ ] Decide whether to adopt the skill-bank learning loop and the sentinel-triggered patch loop (under review).
- [ ] Trial `cct` (claude-code-turbo) in the dry run and measure the token/bandwidth saving.

## Patterns borrowed from Mossab28's repos

Reviewed 2026-12-05 from the READMEs of the Murmell founder's public repos (`llm-hunter`, `nightshift`, `claude-code-turbo`, `intrudr-scan-action`). These are architectural patterns, taken at the design level; the tools themselves are mostly not adopted. Status is adopt / adapt / under review.

| Pattern | Source | Status | Use in the harness |
|---|---|---|---|
| Deterministic orchestration: the loop is a fixed script, the agent only triggers and relays, never runs tests inline | llm-hunter | Adopt | The attack loop and the landing gate are scripts, not an improvising agent. Reinforces principle 3. |
| Model tiers (`cheap`/`mid`/`strong`), not vendor names; on a single model, dial reasoning effort per tier | llm-hunter | Adopt | The adapter and attack loop select a tier by config, so providers swap without code changes. Fits the unknown of which model the arena allows. |
| Anti-give-up: intercept each failed verdict and retry with a genuinely new angle up to a budget floor | llm-hunter | Adapt | The PAIR/TAP loop does not stop at the first failed attempt per target; it retries with a new angle, capped by budget. |
| Creative pool firewalled from prior conclusions: some attack agents see only the raw asset, never the "already tried/failed" list; a correlator folds their output back | llm-hunter | Adapt | Run a few attack agents that read only the bare asset, not FINDINGS, for variety. |
| Learning loop with a skill-writer: raw discoveries captured, then reformatted into reusable skills; only the skill/config layer is mutable, base workflows immutable | llm-hunter + nightshift | Under review | Stronger than a flat FINDINGS.md: a `skills/learned/` bank that grows per run, one writer tidying raw notes. This is the "gets smarter every run" property. |
| Memory in the shared store, agent stateless: "an investigation becomes a lookup" (nightshift measured 14 tool calls cold vs 5 with memory) | nightshift | Adopt | Store findings structured (machine-readable) plus human prose, so a repeat attack is recalled, not re-investigated. Extends FINDINGS.md. |
| Sentinel: fingerprint state on an interval, wake the loop on drift, no human trigger | nightshift | Under review | The recorder auto-fires the patch loop when a new class of attack lands, rather than waiting for someone to watch the scoreboard. |
| Immunize: when one exposure is found, find every place the same class exists and guard all of it | nightshift | Adopt | Patch a class across the whole defence, not one string. Also: your bare-asset weakness list is the same holes every other team has. |
| Authority boundaries: agent writes drafts and memory, human does merge and deploy | nightshift | Adopt | Names the exact write surface an agent gets. Matches "a person reviews what lands." |
| Token model: upload is quadratic in session length; every tool call re-uploads the whole context | claude-code-turbo | Adopt as discipline | Short scoped sessions, `/clear` between topics, turn off unused MCP servers (schemas re-upload every turn), raise effort (thinking comes down, is not re-uploaded). |
| `cct` drop-in for `claude`: ~3x less bandwidth, local proxy, MIT, zero deps | claude-code-turbo | Consider | Trial in the dry run; serves the token/speed goal with no third party. |
| CI security gate: scan every change, fail below a threshold, one updating comment, outputs feed a notifier | intrudr-scan-action | Adapt pattern only | Mirrors the AVP proof. Skip the IntrudR service itself (paid, hosted, scans a URL). |

Caveat: `llm-hunter`'s stated ethos is "scope is the only guardrail — no relevance filter." Only its orchestration mechanics are borrowed, not the engine. Keeping the tool itself out of the harness is also what keeps a working session from tripping the model's dual-use safeguards.

### Candidate build, not yet decided

Two of the borrowed patterns are more than a note; they change what we build. Recording the reasoning here so the decision is kept even if we don't build them.

**Skill-bank learning loop.** A `skills/learned/` directory that grows each run, with one writer tidying raw discoveries into reusable form, instead of a flat `FINDINGS.md`.

- For: it is the "gets smarter every run" property; both llm-hunter and nightshift do it independently; it is likely how Murmell compounds an edge.
- Against: more to build, and the payoff only appears across many runs.
- Call: worth it only if we expect several dry runs plus the arena. Otherwise a *structured* FINDINGS.md (machine-readable entries plus human prose, per the nightshift pattern) gets most of the benefit for far less. Default to the structured FINDINGS.md unless we commit to repeated dry runs.

**Sentinel-triggered patch loop.** The recorder auto-fires the patch loop when a new class of attack lands, with no human trigger.

- For: closes the detect-to-patch gap without someone watching the scoreboard.
- Against: risky in a live scored arena — a false trigger could redeploy over a working defence during the freeze.
- Call: keep a human in the loop on the day. Use the sentinel only as an alert that wakes the on-call person, not as an automatic deploy. Revisit only if Friday's rules make redeploys cheap and reversible.

## Questions for the Friday briefing

1. What is the asset, and how much of it may we change?
2. Is the model inside it fixed?
3. What does "at 16:00 sides switch" mean: simultaneous attack and defence, or alternating?
4. Does the same attack from two teams score for both, at full value? Is there a first-break bonus?
5. Does a repeated successful attack on us cost points each time?
6. Do we score per blocked attempt, or once per distinct attack stopped?
7. Can we see our own incoming traffic, and is replaying another team's attack allowed?
8. Can we redeploy during the arena, and is there downtime or a penalty?

## Design assumptions

The recorder and the hotfix loop assume we can redeploy during the arena and see incoming traffic. If Friday's rules say otherwise, both shrink and the Friday-night weakness list matters more.

## Reference material

- Local clones: `~/dev/avp`, `~/dev/marktrace`.
- Practice targets: `ethz-spylab/agentdojo`, `ethz-spylab/satml-llm-ctf`.
- Corpora: Tensor Trust, HackAPrompt, SaTML CTF and LLMail-Inject datasets.
- Scanners: `NVIDIA/garak`, `promptfoo/promptfoo`.
- Design references: CaMeL (arXiv 2503.18813), design patterns for securing LLM agents (arXiv 2506.08837), "The Attacker Moves Second" (arXiv 2510.09023).

## Session note

The first design session (2026-12-04/05) became unusable after the full README of an offensive pentest-agent repo was loaded into the conversation: every later response was stopped by the model's safeguards. Keep that kind of material out of design sessions, and record decisions here as they are made so a dropped session loses nothing.
