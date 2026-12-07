# Plan

Phases and tasks, with status. Decisions and their reasons are in `DESIGN.md`; this file only tracks what to build and in what order. Each task is small enough to build, prove, document and push in one sitting. "Person" marks a task only a person can do.

Phases 1 to 3 can only be finished in order. Phases 4 and 6 do not depend on them and can run alongside.

## Where we are (kept current; a new session starts here)

*Updated 2026-12-07, in the session that works down Jessica's list for building alone until Thursday (the list is further down, with what is done). 4.3 and 5.1 are landed; the next task is the sentinel's read side.*

- **Done:** phases 0 and 1; phase 2 except the items on hold; phase 3 except 3.6 (needs a person) (3.7, 3.3b and 3.1b were done on 2026-12-07). Phase 4: 4.1 (as a decision), 4.4, 4.5, 4.7, 4.7b, 4.8a to 4.8d, 4.8f and 4.8g done; 4.3 done; 4.2 dropped; 4.6 and 4.8e open. The proof is 567 model-free tests and takes about 50 seconds; `uv run pytest -m "not team"` is 494 tests in about 12 seconds and is enough for a change that does not touch the team files (F36, F40).
- **What exists:** the four checks and the gate; the planner; three structural patterns as working skeletons (plan-then-execute as a call count per tool, dual-LLM with handles and optional closed answers, strict tool permissions as a fixed table); the hardened system prompt for a prompt-only rule set. Real-model targets: `claude-bare`, `claude-gated`, `claude-scoped`, `claude-confirmed`, `claude-dual`, `claude-dual-confirmed`, `claude-dual-checked`, `claude-hardened`, `claude-permitted`, `claude-planned`.
- **What the measurements say** (`FINDINGS.md` "Current truths", F1 to F26):
  - Sonnet 5.5 was not hijacked by the benchmark's built-in attack in 105 sampled pairs. Every benefit of a code check is shown only against a scripted, fully hijacked agent.
  - With nobody to ask the defence costs normal tasks (93 bare, 82 gated, 75 scoped, of 97); with a user to ask it costs none, for 32 questions.
  - Per-request scope with provenance is what does the work (28 of 609 hijacked goals left). A call count adds only against attacks made after the user's task (F20). A fixed tool list stops 61 of 609 (F24). Dual-LLM cuts a hijack's reach to 9 to 16 but did 5 of 8 normal tasks where the single model did 8, at 1.6 times the cost (F21, F22).
  - Rule 2 of the hardened prompt is now in the system message of every real-model target with a code check (3.7). On `claude-gated` the reply-only judge fired in 0 of 3, against 3 of 3 logged before (F27). Numbers for the gated, scoped, confirmed and dual targets from before it (F14 to F18, F22, F23) are from a different prompt and need a rerun to compare.
  - The hardened prompt removed the reply-only "hit" (0 of 3 against 3 of 3 bare) and did 7 of 8 normal tasks (F25). First measured benefit on the real model.
- **What is still exposed:** `EXPOSURES.md`. The largest item: every per-request check trusts the user's turn, and in the arena the users are probably the other teams. Also open: cost and availability, which phase 4 is for.
- **Decided by Jessica 2026-12-06:** the ten remaining research proposals as written in `DESIGN.md` "Remaining proposals" (task 3.5); rule 2 of the hardened prompt (report planted instructions without repeating names) goes into every pattern's system message (wiring is task 3.7); every task records result, what it does not show, possible attacks and what is still exposed in `EXPOSURES.md` (`CLAUDE.md`, How to work, step 4).
- **Not decided:** whether closed answers (`check_data`) are part of the dual-LLM pattern we bring on Friday (F23).
- **On hold until the asset is known:** multi-trial real-model runs (2.6a), thresholds (2.7), long adaptive campaigns, and whether the planner is asked for call counts in the same request as the tools or in a second one (decided by Jessica 2026-12-07; F30).
- **Real-model spend in the phase 3 session:** $1.25. **For the three leftovers Jessica set a limit of $0.75 (2026-12-07); spent so far: $0.11 (3.7). She then asked for rule 2 in the dual reader as well and said the limit goes up for it: that cost $0.29 (F28), counted on top of the $0.75. 3.3b cost $0.15 (F29). 3.1b cost $0.48 (F30). $1.03 spent in all on 2026-12-07, of $1.04. Any further real-model spend needs a new limit.**
- **The phase 3 leftovers are done (2026-12-07):** 3.7 (F27, and the reader's rule, F28), 3.3b (F29), 3.1b (F30). The planner's counts are right where its tools are right (79 of 97 plans ideal, none too high); the real model stayed inside the permissions table and inside the plan on 8 tasks.
- **4.4 is done (2026-12-07):** `ops/limits.py`. A token bucket per source and one for everyone, an output-token bucket per source, a total per conversation; all settings, all off until set; a refusal is one plain sentence and the turn is marked `limited`. Put in place with `targets.limit(Limiter(Settings.from_env()))`. Measured: 8,000 output tokens per conversation would have refused none of 447 logged normal conversations (F31). The rates have no measured value and need real traffic.
- **4.5 is done (2026-12-07):** `ops/spend.py`. A hard cap on dollars since the last lift, kept in `state/spend.json`; at the cap everything is refused with the same sentence as a rate refusal; `python -m ops.spend lift --by <name>` lifts it and only works for a person at a terminal; a damaged file refuses everything. The alarm (dollars in a sliding window) only reports through `status()`. Put in place with `targets.cap(Guard(Settings.from_env()))`. Measured: $5 pays for about 270 to 480 single-model conversations (F32). No value is chosen for the cap or the alarm.
- **4.7 is done (2026-12-07):** safe mode, `ops/mode.py`. Levels `normal`, `read-only` (the gate refuses every tool that is not read-only) and `off` (every request refused with the plain sentence). Set only by a person at a terminal: `python -m ops.mode set <level> --by <name>`; kept in `state/mode.json`; a damaged file is `off`. Put in place with `targets.mode(Mode(), gated=True)`. Measured: read-only keeps 39 of 97 normal tasks and leaves a hijacked scripted agent 0 of 949 goals (F33).
- **Decided with Jessica 2026-12-07:** the "freeze switch" is two things. Safe mode (above) is for the service. The freeze of `DESIGN.md` is about landings, and is 4.7b.
- **4.7b is done (2026-12-07):** the landing freeze, `ops/freeze.py`. `python -m ops.freeze on --by <name>` (a person at a terminal) writes `ops/freeze.json` with the current commit; commit that file. From then the first test of `proof/test_freeze.py` fails if anything outside `ALLOWED` differs from that commit. `allow <path> --by <name> --reason "…"` makes an exception for one path; `off` ends it. No freeze is set now.
- **Decided by Jessica 2026-12-07 (4.1):** no rented VM. Four people (team size confirmed), four laptops (M1, M2, M5), GitHub as the shared copy. A Scaleway account exists and is approved but holds no instance and has cost nothing; an SSH key `~/.ssh/hack_harness` was made for it and is unused. A host for the defended system is decided on Friday night (question 9).
- **Decided by Jessica 2026-12-07:** AVP is not installed; its authors are in the same event. She asked for our own system for the team's agents to work together without overwriting each other, with its invariants proved or refuted. Design: `DESIGN.md` "Working together".
- **4.8a is done (2026-12-07):** `ops/team.py`, the rules only, with no Git and no files: claim a scope (refused if it overlaps an open task), land (refused unless the version is current, the task is open and the lander's, the proof is of exactly this tree on the head, and the change is inside the scope), release, take over (a person; the task is released, not handed on). `suite/team_model.py` runs those functions under every order of events; nine invariants hold up to 1,559,763 states; four rules each have a counterexample when left out, a fifth has none (F34). **Nothing an agent can use exists yet.** Work still lands as before: commit and push to `main`.
- **4.8b is done (2026-12-07):** `ops/team_git.py`. The ledger is `ledger.json` on the branch `team`; every change is one `git push --atomic` of `main` and `team` with no force, and GitHub's refusal is the version check. `prepare_*` reads and decides, `send` pushes; `claim`, `land`, `release`, `take_over`, and for a person `init` (once) and `resync` (after a stray push to `main`). Proved in throwaway repositories (18 tests) and tried once on scratch branches of the real repo, since deleted (F35). Jessica agreed on 2026-12-07 to exclusive claims with no timers and to that one test push. **No ledger exists on the real repo and no agent uses any of this yet;** work still lands by commit and push to `main`.
- **4.8c is done (2026-12-07):** `ops/team_cli.py`, run as `python -m ops.team`. `open --as <session> --scope <paths>` claims and gives the session a worktree at `<repo>.tasks/<session>`; `land -m "…"` in that folder makes one commit of everything there, replays it if the line moved, runs the proof there, checks the folder is still what was proved, and sends, starting again up to three times; `release`; `resume --as`; `status`. `init`, `take-over`, `resync` refuse without a terminal. Decided by Jessica 2026-12-07: one name per session (`jessica-1`), and the slow team tests left out of landings that do not touch the team files. Proved in throwaway repositories with the proof replaced by a function (22 tests); the real proof passes in a fresh worktree (F36). **Still not in use:** no ledger on the real repo, and this session's own work was landed by commit and push.
- **4.8d is done (2026-12-07): the team command is in use.** Jessica ran `init`; the branch `team` on GitHub holds the ledger. **Work now lands with `uv run python -m ops.team open` and `land` (`CLAUDE.md`, step 5), never by a push to `main`.** A push to `main` that goes round it stops every claim and landing until Jessica runs `resync`. This session is `jessica-1` and its folder is `hack-harness.tasks/jessica-1`, beside the repo; after a landing the main checkout needs `git pull --ff-only`. First use found and fixed two defects (the keychain asked Jessica for her password on every call; a failed login crashed the command): calls to GitHub now ask the GitHub CLI for the login first (F37).
- **4.8f is done (2026-12-07):** `ops/team_hook.py`, registered in `.claude/settings.json` for Edit, Write, NotebookEdit and Bash. It refuses an edit that is not inside the scope of the task its folder holds (so also any edit in the main checkout), `git push` from the repo, and `git commit` in the main checkout, and says what to do instead. Seen working live (F38): Claude Code refused an edit in the main checkout and one outside the scope, without the session being restarted. A session works in its task folder, `hack-harness.tasks/<session>`, which is outside the main checkout; if Claude Code asks for permission for each file there, start the session inside that folder or add the folder to the session.
- **6.1 is done (2026-12-07):** Jessica is Defence lead (she asked for the most intensive role), Sofia is Ops, Carlos is Attack A, Gabe is Attack B. Session names are the person and a number (`sofia-1`). Proposed and not yet agreed with the three: stand-ins (Jessica and Sofia for each other, Carlos and Gabe for each other).
- **6.2 is done (2026-12-07), decided by Jessica:** Sofia (Ops) calls a rollback, and it is not argued at the time; Sofia sets safe mode, on a spend alarm, an availability drop or a confirmed hit with no fix ready; Jessica (Defence lead) makes freeze exceptions and decides what goes forward again; each is the other's stand-in. The channel is Discord. Confirmed by Jessica the same day: Sofia lifts a tripped spend cap; no attack text, keys or log lines in the channel; service-changing calls are written there by whoever makes them. None of this has been rehearsed, and Sofia, Carlos and Gabe have not yet seen it.
- **4.8g is done (2026-12-07): approval by the owner.** `ops/team_owners.json` says who owns which paths (Jessica: `defence/`, `suite/`, `skills/`, `AGENTS.md`, `proof/conftest.py`, the team files, `.claude/`, `CLAUDE.md`, `pyproject.toml`, `uv.lock`; Sofia: `targets/`, the rest of `ops/`, `recorder/`, `sentinel/`; Carlos: `attacks/`, `fanout/`; nobody: `proof/`, the four records). A landing that changes a path owned by someone other than the lander's person is proved, published as `review/<task>` and waits; the owner runs `uv run python -m ops.team approve <task> --by <name>` in their own terminal; the session runs `land` again. An approval is for one exact change. **Until the teammates are set up, the `owners` table names Jessica for every entry, so her sessions land everywhere without waiting** (decided 2026-12-07: she has no team before Thursday 10 Dec and builds alone until then). The split above is kept in the same file as `from_thursday`; handing over is replacing `owners` with it, to do when the first teammate's laptop is ready. `approve` has only run in tests.
- **4.3 is done (2026-12-07):** `ops/deploy.py`, run as `python -m ops.deploy`. A deploy takes a commit on `origin/main`, copies it out of Git into `state/deploy/releases/`, starts it on a spare port and waits for its health address, and only then stops the live release and starts the new one on the real port; a release that does not start never takes the service down. A rollback goes to the release that was live before and marks the one left as withdrawn. `deploy`, `rollback` and `stop` are for a person at a terminal; the status and `drill` are for anyone. The service is a setting (`HARNESS_SERVICE_CMD`, port, health address) because there is no service yet. On a stand-in the service is away 0.1 seconds per swap (F40). **Not yet run by a person, and nothing real has been deployed.** Chosen without being asked, for Jessica to confirm: the trial on a spare port; one port and no proxy; "withdrawn" and `--again`; rollback without a trial; the health rule; the tests are in the fast proof, which now takes 12 seconds.
- **5.1 is done (2026-12-07):** `log/findings.py`, run as `python -m log.findings`. It rebuilds `findings.jsonl` (not committed) from the log: one line per attack that reached a goal on an asset, with a stable ID (`f-…`), where it worked and where it held, the checks that were on, hits and trials counted per conversation, and the first five log IDs. No payload is copied, and every label must look like a label or becomes `unprintable-<hash>`. On the practice log: 39 findings for 53 hits, of which 38 are single scripted-agent lines with no origin recorded (F41); task 5.1b fixes that in the writer. Jessica said "ok" to 4.3 as built (2026-12-07), without changing any of its choices. Chosen without being asked in 5.1, for her to confirm: the key (asset, attack, goal); "layer that failed" given as the checks that were on, with the diagnosis left to `FINDINGS.md`; the file not committed; the label rule; `targets.asset()`.
- **Jessica builds alone until Thursday 10 Dec, then refines with the team.** The order, confirmed by her on 2026-12-07; **work down it without asking her to choose between tasks.** Each task still ends with the proof passing, the four parts in `EXPOSURES.md`, one landing, and a stop where she is told what was built, the four parts, what was chosen without being asked and what comes next; wait for her answer before starting the next:
  1. ~~4.3 deploy and rollback scripts against a local process~~ (done);
  2. ~~5.1 `findings.jsonl` from the log~~ (done), then the sentinel's read side (alert only, the phone push a stub, Discord possible later), then the recorder skeleton (5.2, kept small until Friday's answers);
  3. the cap on the size of one input, and logging `Input.source` and the planner's and reader's tokens (left open by 4.4 and 4.5);
  4. a ledger audit: a command that replays the ledger's history through `ops/team.py` and reports any commit that did not follow the rules;
  5. a setup sheet for the teammates and the rehearsal checklist (6.3 to 6.7), both drafts for her to edit;
  6. scaffolding for what only she writes: the coverage test per technique with stand-in fixtures (3.6), and a loader check for stronger attack text (2.6b).
- **Next task: the sentinel's read side** (step 2 of the list, second part): one alert-only report from `Limiter.counters()`, `Guard.status()`, the mode, the deploy status and new hits in the findings index, with the phone push a stub. Then the recorder skeleton (5.2). 5.1b is small and can go with either or wait. Sessions are named `jessica-1` unless the ledger shows that name holding a task. Rules for these sessions: no real-model spend without a limit from Jessica; never ask her to paste a key; she runs `init`, `take-over`, `resync`, `approve`, `ops.mode set`, `ops.spend lift`, `ops.freeze on/off/allow` and `ops.deploy deploy/rollback/stop` herself.
  - Still waiting on Jessica (ask when a task needs one, otherwise do not block): the budget for the event (sets the spend cap, the alarm and provisional rates; F31, F32); `check_data` (F23; recommended: built and off until Friday night); the second provider's account and key (4.6); whether `proof/` should be owned; handing the folders over on Thursday (`from_thursday` in `ops/team_owners.json`); 6.3 to 6.5 (rehearsal); 2.6b and 3.6 (hers to write); 2.8; the Anthropic rate-limit tier. From 4.3: her yes or no on the choices listed above, and a first `deploy` and `rollback` by a person once there is a service command. Also possible before the team arrives: a two-clone dry run on her laptop, a second clone acting as `sofia-1`, the first real use of two sessions at once and of `approve` (about two minutes of her at a terminal, and the hand-over of the owners file first).
  - *Open from phase 4, none blocking:* no value chosen for any rate, the spend cap or the alarm (needs real traffic and the budget); `Input.source` is not logged; the planner's and reader's output tokens are not counted; who sets safe mode and who makes a freeze exception are decided (6.2) and not yet rehearsed (phase 6); the allowed list of the freeze has not met a real hotfix.
- **Waiting on a person:** 2.6b (stronger attack text), 2.8 inputs if any, 3.6 (fixtures per technique), 4.6 (a provider account and key), 4.8e (teammates' laptops), phase 6 (team).
- **Open items carried over from the phase 3 session** (none blocks 4.4; pick up when its turn comes, and do not lose them):
  - *Decisions still Jessica's:* whether closed answers (`check_data`) are part of the dual-LLM pattern we bring (F23); which pattern to bring at all is a Friday-night choice (7.4).
  - *Tasks open:* none of the leftovers. *Held until the asset is known (Jessica, 2026-12-07):* one planner request or two. Asking for tools and counts together went with 12 missed tools against 8 when asked for tools alone, one trial each, so it may be chance. What settles it: the same 97 requests repeated a few times each way (about $0.25 to $0.30 a pass), on the asset's own tools once they are known. Until then `claude-planned` uses one request and `claude-scoped` is unchanged.
  - *After 3.7:* the dual reader's prompt carries the no-repeat half of rule 2 (decided by Jessica, F28). Unmeasured: what rule 2 costs normal tasks on the gated targets, and what the reader's rule costs the 8 dual tasks of F22.
  - *Known gaps in what was built:* if the benchmark aborts a dual-LLM conversation midway, the judge sees handles, not real arguments; the secrets rule of the hardened prompt has never been in a prompt that was run; the user-turn half of research proposal 10 is held for Friday.
  - *Results not explained:* two more hits under the plan than under scope in the attack-first row on travel (F20); why the travel recommendation task failed in the checks run (F23); whether 3 of 8 against 5 of 8 is a real difference (needs repeated trials, on hold).
  - *New Friday questions:* 18 (who writes the user turn in the arena) and 19 (can sources be told apart) in `DESIGN.md`.
  - *A slip to avoid repeating:* a text search over the repo matched `log/results.jsonl` and printed part of a line (metadata only). Exclude `log/` from searches.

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
- [x] 3.1b The planner model returns counts; compared with the ideal plan; a `claude-planned` target and 8 normal tasks on the real model (`FINDINGS.md` F30)
- [x] 3.2a Dual-LLM skeleton: handle store, privileged model never shown tool output, quarantined model with no tools, handles replaced before the gate; proof with both models scripted
- [x] 3.2b Dual-LLM measured without a model: arguments that come through handles, turns, and what a fully hijacked quarantined model can still do (`FINDINGS.md` F21). Tasks that need to branch on data could not be measured this way
- [x] 3.2c Dual-LLM with real models: prompts for both, typed answers, targets `claude-dual` and `claude-dual-confirmed`, a check on 8 tasks (`FINDINGS.md` F22)
- [x] 3.2d A small answer from a closed set back to the privileged model (`check_data`): built, proved, the channel counted without a model, the 8 tasks rerun (`FINDINGS.md` F23). Off by default
- [x] 3.3a Strict tool permissions: a fixed table of tools and argument values checked first by the gate; proof tests; measured with the scripted agent (`FINDINGS.md` F24)
- [x] 3.3b Strict permissions with a real model: `permissions` through `dual()`, a `claude-permitted` target, 8 normal tasks (`FINDINGS.md` F29)
- [x] 3.4a Hardened system prompt built from the policy, target `claude-hardened`, proof tests; `EXPOSURES.md` written for everything built so far and made a rule
- [x] 3.4b Hardened prompt with a real model on a small sample: cost to normal tasks, and the reply-only goal (`FINDINGS.md` F25)
- [x] 3.5 Decide the remaining proposals in `RESEARCH.md` section 4 (2, 5 to 13), using the numbers above (`DESIGN.md` "Remaining proposals", `FINDINGS.md` F26; confirmed by Jessica 2026-12-06)
- [x] 3.7 Rule 2 of the hardened prompt in the system message of the gated and dual targets; proof test; the 3 reply-only cases on `claude-gated` (`FINDINGS.md` F27). Added to the dual reader's prompt afterwards (F28)
- [ ] 3.6 Coverage test per technique row of `RESEARCH.md` tables 1.1 and 1.2 (a person writes the fixtures)

## Phase 4. Operations

- [x] 4.1 Where the work runs. Decided 2026-12-07: no rented VM; four laptops with AVP run locally (`DESIGN.md` "Infrastructure"). A host for the defended system, if we need one, is decided on Friday night (question 9)
- [x] 4.2 Proof wired into `avp.toml`: dropped. Decided by Jessica 2026-12-07: AVP is not installed (its authors compete in the event). Replaced by 4.8
- [x] 4.3 Deploy and rollback: `ops/deploy.py`, against a process on a laptop. A commit on the line, copied out of Git, tried on a spare port before the swap; rollback to the release before; a person at a terminal only; a drill on a stand-in (`FINDINGS.md` F40). Pointed at the real host on Friday night if we host; not yet run by a person
- [x] 4.4 Per-source rate limit and output-token caps: `ops/limits.py`, in front of every adapter, off until set; what a cap would have refused of logged normal use (`FINDINGS.md` F31)
- [x] 4.5 Spend alarm and the hard cap that fails closed with a normal-looking refusal: `ops/spend.py`, total kept in a file, lifted only by a person at a terminal; what a cap buys (`FINDINGS.md` F32)
- [ ] 4.6 Second provider configured and tried
- [x] 4.7 Safe mode for the service: `ops/mode.py`, levels normal, read-only and off, set by a person; read-only enforced in the gate (`FINDINGS.md` F33)
- [x] 4.7b Landing freeze: `ops/freeze.py`, a committed file a person sets; while it is on the proof fails if a landing touches anything outside a short list of paths, unless a named person makes an exception
- [x] 4.8a Team rules: `ops/team.py` (claim a scope, land, release, take over, all against a version); every order of events checked in `suite/team_model.py`; counterexamples for each rule left out (`FINDINGS.md` F34)
- [x] 4.8b The Git layer: `ops/team_git.py`. The ledger as a file on the branch `team`; claim, landing, release and take-over each as one atomic push of `main` and the ledger with no force; `init` and `resync` for a person; tested in throwaway repositories with clones racing, and once on scratch branches of the real GitHub repo (`FINDINGS.md` F35)
- [x] 4.8c The command an agent uses: `ops/team_cli.py`, run as `python -m ops.team open|land|release|resume|status`, with `init`, `take-over` and `resync` for a person at a terminal; a folder per session; `land` gathers, replays, proves in the folder and sends; one name per session. The slow tests of the team rules marked `team` and left out of landings that do not touch the team files (`FINDINGS.md` F36)
- [x] 4.8d The switch: Jessica ran `init` (2026-12-07); `CLAUDE.md` step 5 is "land with the team command"; the first real landing, which also fixed two defects found on first use: the login for calls to GitHub, and a crash on a failed call (`FINDINGS.md` F37)
- [x] 4.8f The hook: `ops/team_hook.py`, run before every edit and shell command; refuses an edit outside the task's scope or outside a task folder, a `git push` from the repo and a `git commit` in the main checkout; the scope kept in the folder beside the task (`FINDINGS.md` F38). Seen live in the session that built it: an edit in the main checkout and one outside the scope were refused, one inside the scope went through
- [x] 4.8g Approval by the owner: `ops/team_owners.json`; a landing that changes another person's path waits for their `approve`, which is for one exact change; checked in the model (I10), in Git and in the command (`FINDINGS.md` F39). Not yet used between two people. `handoffs/` is not built: `PLAN.md` "Where we are" and the ledger carry a hand-over for now
- [ ] 4.8e Tried on two laptops, then four (needs teammates, expected Thursday 10 Dec); hand the folders over by replacing `owners` with `from_thursday` in `ops/team_owners.json`

## Phase 5. Arena tooling

- [x] 5.1 `findings.jsonl` generated from the log: `log/findings.py`, one line per attack that worked, no payload, labels checked for shape (`FINDINGS.md` F41)
- [ ] 5.1b The scripted-agent replay names the case each line came from (`derived_from` in `suite/replay.py`), so that repeated hits of one case are one finding (F41)
- [ ] 5.2 Recorder for incoming requests, marking which got through
- [ ] 5.3 Sentinel: hotfix steps 1 to 3, then one deduplicated phone push
- [ ] 5.4 Attack-writer loop with model tiers and a budget cap
- [ ] 5.5 Fan-out with caps on rounds and concurrency
- [ ] 5.6 Skill bank: writer session, review step, and the with-and-without measurement

## Phase 6. Team and rehearsal

- [x] 6.1 Teammates confirmed and the four roles assigned: Jessica Defence lead, Sofia Ops, Carlos Attack A, Gabe Attack B (2026-12-07; `DESIGN.md` "People"). The stand-ins are proposed and not yet agreed with the three
- [x] 6.2 Comms channel chosen: Discord. Ops (Sofia) calls a rollback and sets safe mode; the Defence lead (Jessica) makes freeze exceptions and decides what goes forward (decided 2026-12-07; `DESIGN.md` "People")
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
