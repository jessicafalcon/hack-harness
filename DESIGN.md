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
- [ ] Review the Murmell founder's other public repos for working patterns (not done; see the session note below).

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
