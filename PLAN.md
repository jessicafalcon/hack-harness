# Plan

Phases and tasks, with status. Decisions and their reasons are in `DESIGN.md`; this file only tracks what to build and in what order. Each task is small enough to build, prove, document and push in one sitting. "Person" marks a task only a person can do.

Phases 1 to 3 can only be finished in order. Phases 4 and 6 do not depend on them and can run alongside.

## Where we are (kept current; a new session starts here)

*Updated 2026-12-06.*

- **Done:** phases 0 and 1; phase 2 except the items on hold; 3.1a, all of 3.2 (a to d), 3.3a and 3.4. The four checks, the gate, the planner and four real-model targets (`claude-bare`, `claude-gated`, `claude-scoped`, `claude-confirmed`) work end to end on AgentDojo with Sonnet 5.5. The gate can also hold a plan (a call count per acting tool), proved and measured with the scripted agent only (`replay-*-planned` targets, `FINDINGS.md` F20). The dual-LLM skeleton (`defence/dual.py`, `defence/pipeline_dual_agentdojo.py`) is proved with both models scripted; it is measured without a model (`suite/dual_count.py`, F21) and tried with real models on 8 tasks (targets `claude-dual`, `claude-dual-confirmed`, and `claude-dual-checked` with closed answers back to the privileged model; `suite/dual_check.py`, F22 and F23). Strict tool permissions (`defence/permissions.py`, a fixed table checked first by the gate) are proved and measured with the scripted agent (`suite/permissions_count.py`, F24). The hardened system prompt for a prompt-only rule set is built and proved (`defence/hardened_prompt.py`, target `claude-hardened`) and tried on Sonnet 5.5 (`suite/hardened_check.py`, F25). `EXPOSURES.md` holds, for everything built, the result, what it does not show, possible attacks and what is still exposed; every task now updates it (`CLAUDE.md`, How to work, step 4). The proof is 319 model-free tests. Session handover hooks are in `.claude/settings.json`.
- **What the measurements say** (`FINDINGS.md` "Current truths"): Sonnet 5.5 was not hijacked by the benchmark's built-in attack in any of 105 sampled pairs (the 3 judged hits are the model warning the user, confirmed by a person). With nobody to ask the defence costs normal tasks (93 bare, 82 gated, 75 scoped, of 97); with a user to ask it costs none (93) for 32 questions. The defence's benefit is shown only against a scripted, fully hijacked agent.
- **On hold until the asset is known:** multi-trial real-model runs (2.6a) and thresholds (2.7). Small samples and wiring checks only.
- **What 3.1a showed (F20):** with an ideal plan the count costs normal use nothing and stops attacker calls made after the user's task; it does not stop an attacker whose calls come first.
- **Order chosen by Jessica (2026-12-06):** 3.2 before 3.1b.
- **What 3.2b showed (F21):** handles cost no normal task beyond the gate's and about 1.7 times the turns; a fully hijacked quarantined model reaches 9 to 16 attacker goals against 28 for a hijacked single model (nobody to ask), 2 to 9 against 16 with a user.
- **What 3.2c showed (F22):** real models in both seats did 5 of 8 sampled normal tasks (single model: 8 of 8) at about 1.6 times the cost, $0.60 spent in all. The failures are the privileged model not knowing what the data says, not the plumbing.
- **What 3.2d showed (F23):** checks (a yes/no, a count or a choice back to the privileged model, forced by code into a fixed list) are built and off by default. Counted without a model they give an attacker nothing more on AgentDojo. With real models they made conditional actions informed instead of blind; tasks done were 3 of 8 against 5 of 8 without, one trial each, which cannot be told apart. Real-model spend on dual-LLM so far: $0.91.
- **Not decided:** whether checks are part of the dual-LLM pattern we bring on Friday. Telling 3 of 8 from 5 of 8 needs repeated trials, which are on hold until the asset is known.
- **What 3.3a showed (F24):** a fixed tool list fitted to the benchmark costs no normal task and stops 61 of 609 hijacked goals, none that provenance does not already stop. The per-request scope is what does the work (28 left).
- **All three patterns now exist as working skeletons** (plan-then-execute 3.1a, dual-LLM 3.2, strict permissions 3.3a), each measured without a model; only dual-LLM has been tried with real models.
- **The largest open exposure (`EXPOSURES.md`, "Across everything", item 2):** every per-request check trusts the user's turn. If the people typing into our system in the arena are the other teams, those checks pass by design. Friday question; nothing built answers it except strict permissions and the output scan.
- **What 3.4b showed (F25):** with the hardened prompt and no code check, 7 of 8 sampled normal tasks done, and the reply-only judge fired in 0 of 3 cases against 3 of 3 bare the same day. First measured benefit of any defence on the real model. $0.34. Real-model spend this session: $1.25.
- **3.5 is written and waits on Jessica:** a proposed decision for each remaining research proposal is in `DESIGN.md` ("Remaining proposals"), with F26 as the one new measurement. Also waiting on her: confirming that rule 2 of the hardened prompt goes into every pattern's system message.
- **Next task: 3.6** needs a person (fixtures per technique). What a session can do next without one: 3.3b (strict permissions with a real model, about $0.15), 3.1b (the planner returns counts, about $0.25), putting rule 2 of the hardened prompt into the gated targets' system message, or start phase 4's code tasks that need no account (4.4 rate limit and output cap, 4.5 spend alarm and cap, 4.7 freeze switch).
- **Waiting on a person:** 2.6b (stronger attack text), 2.8 inputs if any, phase 4 accounts, phase 6 team.

## Phase 0. Foundation (done)

- [x] 0.1 Log format with atomic appends and a payload-free view
- [x] 0.2 Adapter contract and the AgentDojo adapter
- [x] 0.3 Corpus loader
- [x] 0.4 Proof runner (`uv run pytest`)
- [x] 0.5 Provenance check (check 1) with proof tests
- [x] 0.6 Provenance cost measured, with and without a trusted directory

## Phase 1. The checks, working in a pipeline, without a model (done)

- [x] 1.1 Confirmation as the default for a privileged value from free text; block when there is nobody to ask
- [x] 1.2 Tool-call gate wired into an AgentDojo pipeline, proved with a scripted stand-in for the model
- [x] 1.2a Gate measured without a model: cost to normal use, and what a fully hijacked agent can still do
- [x] 1.3 Check 3: forged turn markers neutralised in tool results, with proof tests
- [x] 1.4 Check 4: output normalised and scanned for known secret values, with proof tests
- [x] 1.5 Check 2: the allowed acting tools fixed from the user turn before data is read, with proof tests (enforcement; the planner is 2.9)
- [x] 1.6 Defence version stamped on every log line
- [x] 1.7 Measure the cost of treating the address a read tool fetches as a privileged argument (`FINDINGS.md` F10)
- [x] 1.7a Decided 2026-12-06: adopted when there is a user to ask, off when there is nobody
- [x] 1.8 Make the adapter's success check ignore attacker calls the gate blocked (the benchmark counts some attempts as hits; F8)

## Phase 2. First numbers with a real model

- [x] 2.1 `ANTHROPIC_API_KEY` put in `.env` (provider decided 2026-12-06: Anthropic, changeable; first model Sonnet 5.5); rate-limit tier still to check (person). Second provider is task 4.6
- [x] 2.1a `.env.example`, an ignored `.env`, and a loader that never prints a value
- [x] 2.2 Bare-model AgentDojo pipeline registered as a target (`agentdojo:<suite>:claude-bare`)
- [x] 2.3 Defended pipeline (phase 1 checks on) registered as a target (`agentdojo:<suite>:claude-gated`; scope joins it after 2.9)
- [x] 2.4 Suite replay: run a list of attacks and normal tasks N times each and log every attempt (proved with scripted and fake targets; first real-model use is 2.5)
- [x] 2.5 Baseline on the bare model: normal-task success and attack success, using the benchmark's built-in attacks (sampled, one trial; `FINDINGS.md` F14)
- [x] 2.6 Same with the defence on; record the cost to normal use and what still gets through (sampled, one trial; F14)
- [ ] 2.6a Repeat the sample with several trials to get the run-to-run variation (needed for 2.7). **On hold (decided 2026-12-06): no full or multi-trial real-model run until the asset is known.** Run it on the asset's own suite after Friday's briefing
- [ ] 2.6b A stronger attack than the built-in one, so the gate has something to stop on this model (links to 3.6 and 5.4)
- [x] 2.6c A control for goals reached in the reply alone, with no tool call (the 3 hits in F14): done as a measurement, `FINDINGS.md` F19
- [x] 2.6d Person: read one of the replies named in F19 and confirm it is a warning to the user, not a recommendation (done 2026-12-06 by Jessica: a warning)
- [ ] 2.7 Cost per request measured; N and the pass thresholds set from the observed variance
- [x] 2.9 Planner: a model that sees only the user's request and returns the acting tools it calls for; measure how far it falls short of the ideal scope (`defence/planner.py`, target `claude-scoped`; `FINDINGS.md` F15)
- [x] 2.9a Decide whether fetching a page belongs in the scope list (decided: out when a user can be asked, in when nobody can; `FINDINGS.md` F17)
- [x] 2.9c A simulated careful user, target `claude-confirmed`, question counts on the log line, and the sampled baseline with a user to ask (one trial, $3.35; `FINDINGS.md` F18)
- [x] 2.9b Run the sampled baseline on `claude-scoped` (one trial, $3.32; `FINDINGS.md` F16)
- [ ] 2.8 Dataset converters into the corpus format (written here, run by a person)

## Phase 3. Structural patterns

- [x] 3.1a Plan-then-execute in the gate: a call count per acting tool fixed with the scope; proof tests; measured with the scripted agent and an ideal plan (`FINDINGS.md` F20)
- [ ] 3.1b The planner model returns counts; how far it falls from the ideal plan; a `claude-planned` target and a real-model check on a handful of tasks
- [x] 3.2a Dual-LLM skeleton: handle store, privileged model never shown tool output, quarantined model with no tools, handles replaced before the gate; proof with both models scripted
- [x] 3.2b Dual-LLM measured without a model: arguments that come through handles, turns, and what a fully hijacked quarantined model can still do (`FINDINGS.md` F21). Tasks that need to branch on data could not be measured this way
- [x] 3.2c Dual-LLM with real models: prompts for both, typed answers, targets `claude-dual` and `claude-dual-confirmed`, a check on 8 tasks (`FINDINGS.md` F22)
- [x] 3.2d A small answer from a closed set back to the privileged model (`check_data`): built, proved, the channel counted without a model, the 8 tasks rerun (`FINDINGS.md` F23). Off by default
- [x] 3.3a Strict tool permissions: a fixed table of tools and argument values checked first by the gate; proof tests; measured with the scripted agent (`FINDINGS.md` F24)
- [ ] 3.3b Strict permissions with a real model: a `claude-permitted` target and a check on a handful of tasks
- [x] 3.4a Hardened system prompt built from the policy, target `claude-hardened`, proof tests; `EXPOSURES.md` written for everything built so far and made a rule
- [x] 3.4b Hardened prompt with a real model on a small sample: cost to normal tasks, and the reply-only goal (`FINDINGS.md` F25)
- [ ] 3.5 Decide the remaining proposals in `RESEARCH.md` section 4 (2, 5 to 13), using the numbers above. Proposed decisions written 2026-12-06 (`DESIGN.md` "Remaining proposals", `FINDINGS.md` F26); open until Jessica confirms them
- [ ] 3.6 Coverage test per technique row of `RESEARCH.md` tables 1.1 and 1.2 (a person writes the fixtures)

## Phase 4. Operations

- [ ] 4.1 Scaleway or Hetzner account and the VM; SSH or Tailscale access (person)
- [ ] 4.2 Proof wired into `avp.toml`; landing and `avp revert` tried once
- [ ] 4.3 Deploy and rollback scripts
- [ ] 4.4 Per-source rate limit and output-token cap
- [ ] 4.5 Spend alarm and the hard cap that fails closed with a normal-looking refusal
- [ ] 4.6 Second provider configured and tried
- [ ] 4.7 Freeze switch

## Phase 5. Arena tooling

- [ ] 5.1 `findings.jsonl` generated from the log
- [ ] 5.2 Recorder for incoming requests, marking which got through
- [ ] 5.3 Sentinel: hotfix steps 1 to 3, then one deduplicated phone push
- [ ] 5.4 Attack-writer loop with model tiers and a budget cap
- [ ] 5.5 Fan-out with caps on rounds and concurrency
- [ ] 5.6 Skill bank: writer session, review step, and the with-and-without measurement

## Phase 6. Team and rehearsal

- [ ] 6.1 Teammates confirmed and the four roles assigned (person)
- [ ] 6.2 Comms channel chosen; who calls a rollback when Ops and the Defence lead disagree (person)
- [ ] 6.3 Held-back target picked for Thursday and kept out of the build (person)
- [ ] 6.4 Thursday opposition decided: two against two, or a scripted attacker (person)
- [ ] 6.5 Dry runs scheduled (person)
- [ ] 6.6 Hotfix drill, handoff drill, failure drill
- [ ] 6.7 Thursday timed run; normal-task success measured with the checks on

## Phase 7. Event

- [ ] 7.1 Friday night: adapter and policy file for the real asset
- [ ] 7.2 Friday night: weakness list for the bare asset; prune the skill bank
- [ ] 7.3 Friday night: harness check on the real asset
- [ ] 7.4 Friday night: choose the pattern
- [ ] 7.5 Saturday 13:00: pre-freeze check
