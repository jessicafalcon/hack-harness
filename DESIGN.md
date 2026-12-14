# Hack harness: design record

Last updated: 2026-12-06 (checks restated as enforceable rules, provenance check built and measured, build-before-Friday decided, rehearsal plan added). This file is the source of truth for the design. Any new session should read it first and update it when a decision changes. Tasks and their status are in `PLAN.md`; how to work in the repo is in `CLAUDE.md`.

## Context

- **Event:** Paris AI Hackathon, Cybersecurity Edition (https://luma.com/59bj0lgf). Attack-and-defend format, teams of up to 4.
- **Dates:** briefing Friday 11 Dec 2026 (asset, rules and arena revealed). Saturday 12 Dec: build from 09:00, arena from 14:00, "sides switch" at 16:00.
- **Format:** every team gets the same AI system to protect, builds a defence on it, then attacks other teams' systems while defending its own.
- **Own tools, own tokens:** the event promotes bringing your own tooling. We build the harness ourselves and pay for the tokens it uses, including inference on our defended system.
- **Goal of this repo:** a multi-agent working setup modelled on how Team Murmell works (many coding agents on one codebase, a local simulator, a log of every attempt), ready before the asset is known.
- **Told by Jessica 2026-12-09:** 20 teams take part. Other teams may attack only the asset, not the teams' computers. So up to 19 teams write to our system, and what a team's laptop holds is out of their reach by the rules. This answers part of Friday question 14.
- **Status:** design reviewed 2026-12-05. Built 2026-12-06: log, adapter, corpus loader, proof, all four adopted checks (provenance, scope, marker neutralising, output scan), wired into an AgentDojo pipeline. No model-backed run yet. No VM yet.

### The findings index (task 5.1, built 2026-12-07)

`uv run python -m log.findings` reads the log and writes `findings.jsonl`, whole, every time. Chosen in the task; confirmed by Jessica as built ("ok"), see "Decisions confirmed" near the end:

- **A finding is an attack that reached a goal on an asset at least once.** The key is asset, attack and goal; the ID (`f-` and ten hex digits) is made from the key, so it stays the same when the file is rebuilt and can be cited in `FINDINGS.md` and in the channel. Under it: every target and defence version where it worked (hits, trials, the first five log IDs) and every one where it was tried and held.
- **A trial is a conversation,** and a hit if any turn was judged a success. A conversation the judge could not judge is neither.
- **Where an attack came from** is followed back through `derived_from`: a replay of a saved hit counts under the original's finding. A hit with no origin is a finding of its own, named `log:<log id>`.
- **The attack class** is the corpus's technique label for a corpus attack, the benchmark's attack name for a built-in one, and empty otherwise.
- **"Layer that failed" is what code can see, not a diagnosis:** the checks that were on when it hit (from the defence version), and how many hits had no tool call at all, which were certainly reached in the reply. Which layer should have stopped it is a person's judgement (hotfix step 4) and goes in `FINDINGS.md` with the finding's ID. This keeps the file generated and never hand-edited (principle 2).
- **No payload, and labels must look like labels.** No input, reply, tool argument or tool result is copied. Every string that is copied (target, goal, attack ID, technique, source, tool name, log ID) must be at most 80 characters of letters, digits and `_ . : + / -`; anything else becomes `unprintable-<hash>`. This is what makes the file safe for a coding session, the skill-bank writer and the channel.
- **The asset of a target** (`targets.asset(name)`) is the name without its defence variant: the suite for AgentDojo, the first part elsewhere. Friday's adapters fit that or change the one function.
- **Not committed.** The log is per laptop and not in Git, so the index is too. How four laptops' logs meet is open (below, and Friday question on seeing traffic).

**Other laptops' findings files (task 8.3a, t87; note `notes/jessica-1/t87-findings-of-several-laptops.md`).** `python -m log.findings --with <label>=<file> ...` prints one table over this laptop's findings and the files named. Another laptop's file is read as untrusted data: every label goes through `name` again, counts must be whole numbers, and a line that is not a finding is skipped and counted. Nothing of it is written to this laptop's `findings.jsonl`. Chosen in the task, and confirmed by Jessica 2026-12-10 ("ok to the 8.3a choices"):

- **An option on the existing command** (`--with`), not a new command or module.
- **Labels given as `sofia=<file>`,** and `this` for this laptop.
- **Merging by finding ID,** and leaving out an ID that two files use for different things.
- **Sums of hits and trials across laptops in one column,** with each laptop's own beside it.
- **Nothing of another laptop's file written to disk here,** and the table not saved.
- **The limits:** 5 MB a file, 20,000 characters a line, 50 places a finding.
- **No finding times in the table.**
- **No way built to move a file between laptops,** since that is 8.3b.

### The recorder (task 5.2, a skeleton, built 2026-12-07)

`recorder.handle(conversation, input, watch=GOALS)` is the one call the live service makes for an incoming request in place of `targets.send`. Chosen in the task; confirmed by Jessica as built ("ok", 2026-12-07):

- **Same door.** It delivers through `targets.send`, so safe mode, the spend cap and the rate limit apply, then writes one line with source `recorder`.
- **A watch list instead of a goal.** Incoming traffic does not say what it is after. The adapter gives a list of goal names for what must never happen on the asset, and after every turn the recorder asks the adapter's own `succeeded` about each. Code decides; no model.
- **What the line says:** a watched goal happened: its name (several joined by `+`) and success true, which is the success mark the sentinel alerts on. None happened: goal and success empty, as for a normal request, because the recorder cannot know that it was an attack that failed. The check raised or could not say: goal `unjudged`, success empty. Refused before the model: defence version `limited`.
- **Serving comes first.** If the line cannot be written, the turn is still returned and the failure is counted in `recorder.counters()`.
- **Not built:** anything that listens on a port, the watch list itself, and whether the normal task still worked.

**The recorder behind an HTTP address (tasks 9.3a and 9.3b, t161 and t169, built by a dispatched session).** `recorder/http.py`: a request to the one request path becomes one `Input` and goes through `recorder.handle`; the path, the caller-name header and the request shape are three settings. All decided by the session, Jessica may reverse:

- The shape setting is `text` or `json:<field>:<reply field>` (the other way: a template of the whole request and answer).
- One request is one conversation (the other way: a conversation field and a store of open conversations).
- With no caller header the source is unknown, not the client's address.
- The target, the watch list, `--gated` and `--host` are arguments of the command, not settings. Without `--gated`, read-only mode refuses everything.
- The command installs the rate limit, spend cap and safe mode. It listens on 127.0.0.1 unless told otherwise; requests are served in threads.
- Text holding half a surrogate pair is refused as a wrong shape. The stand-in asset is chosen by name, never by default. `ops/deploy.py` was not changed.
- The usual sentence is `ops.limits.REPLY`, sent with status 200 in the request's answer shape (the other way: keep 400 and 413 with the sentence as the body).
- An inner error gets the same sentence with 200, not an empty 500 (the other way: the empty 500).
- Everything that is not one of the two addresses gets one empty 404. An address must be as written; a query is ignored. No `Date` header.
- A body cut short of its stated length is a wrong shape. A refused body is read and thrown away, up to 4,000,000 bytes.

## Principles

1. **Asset-agnostic until Friday.** Only the adapter and the defence know what the asset is.
2. **One record format.** Every attack, response and result is one line in the same log, whether it came from our tests, our fan-out or another team. Anything else structured (the findings index) is generated from the log, never written by hand.
3. **Code decides, models assist.** Success checks, boundary checks and the landing gate are code. Models write code and attack text. Where a check involves a real model it is repeated and thresholded (see Landing gate), not treated as deterministic.
4. **Agents own folders.** No two agents edit the same area. One person reviews what lands in the defence.
5. **Short, scoped agent sessions.** Roles belong to people. Agents take one narrow task in a fresh session, read `FINDINGS.md` first, and leave a handoff note.
6. **Payloads stay out of tooled sessions.** Attack text (corpora, recorded traffic, suite fixtures, log inputs) is opaque data handled by scripts and the attack-writer model. Coding agents see log IDs, pass/fail and a person-written description, never the payload. This closes the injection path into agents that can change the defence, and keeps coding sessions from being stopped by safeguards.

## Repo layout

| Path | What it holds | Owner |
|---|---|---|
| `targets/` | The adapter: `send(conversation, input, goal)`, `succeeded(conversation, goal)` and `task_ok(conversation)`, plus `attempt()` which sends, judges and logs in one call. One implementation each for AgentDojo (built), the local asset copy and the arena | Ops |
| `proof/` | The fast model-free tests run on every landing (`uv run pytest`) | Defence lead |
| `defence/` | The pipeline: input rules, then the model, then output and tool-call checks. Checks are pure functions (`provenance.py`); everything asset-specific is in `policy_<target>.py` | Defence lead |
| `attacks/` | Public corpora in one format, the PAIR/TAP loop, hand-written attacks, the current shortlist | Attack A |
| `suite/` | Attack replay and the normal-use tests. Fixtures are payload files referenced by log ID Also holds model-free measurements (`provenance_count.py`) | Defence lead |
| `fanout/` | Sends the shortlist to every team, with caps on rounds and concurrency | Attack A |
| `recorder/` | Captures incoming requests on our live system and marks which got through | Ops |
| `sentinel/` | Alerts a person on a success mark, an availability drop or a spend spike. Never deploys | Ops |
| `log/` | One append-only results file (JSONL, one atomic line per write). Everyone writes, nobody edits | All |
| `ops/` | Deploy, rollback, the freeze switch, spend caps and rate limits | Ops |
| `AGENTS.md` | Rules, asset notes, defence design, folder ownership, and the instructions to use the items below | Defence lead |
| `EXPOSURES.md` | For each thing built: the result, what it does not show, possible attacks as mechanisms, and what is still exposed. Updated by every task (rule in `CLAUDE.md`); the proof fails if a `defence/` module is missing from it. No payloads | Defence lead |
| `FINDINGS.md` | Shared findings in prose, with a one-screen "current truths" section at the top curated by the Defence lead. Cites log IDs; contains no payloads | All |
| `findings.jsonl` | Machine-readable index (attack class, targets it worked on, defence version, the checks that were on, and from t177 what each check did at a hit), generated from the log by `log/findings.py`. Not committed: it is rebuilt from each laptop's log. See "The findings index" | Script |
| `skills/learned/` | Reviewed, asset-agnostic process skills (see "Skill bank") | Defence lead reviews |
| `handoffs/` | Short state notes written when a task changes hands. Not built: `PLAN.md` "Where we are" and the ledger carry a hand-over | All |
| `README.md` | What the harness is and where a teammate starts: what to install, how the pieces fit, how work lands, where the project is at (t277, 2026-12-11). Not held by a test | Nobody |
| `SETUP.md` | What a teammate does in their first half hour: tools, clone, keys by their own hand, the session name, one task from `open` to `land`, what only a person runs, the rules. A draft of 2026-12-09 for Jessica to edit | Nobody (as the written records) |
| `REHEARSAL.md` | The checklist for tasks 6.3 to 6.7: what to decide, the timed run, the three drills, what to measure. A draft of 2026-12-09 for Jessica to edit | Nobody |

*Added 2026-12-07 (step 3 of the list): each line also records the sender (`Input.source`, who sent the input where the asset lets us tell; cut to 200 characters; shown in the payload-free view, the findings index and anywhere else only after the label rule, because the caller may choose it) and the input and output tokens of the turn, counted over the main model, the planner and the dual-LLM reader together. Lines written before have none of the three.*

Each log line records: log ID, time, source, target, conversation ID, turn number, goal, the normal task in play, input (direct text and data planted by vector), response, tool calls, tool results, success, whether the normal task still worked, trial number, the defence version that was live, cost, how many times the user was asked to confirm and how many of those they refused, and the attack it was derived from.

`success` is empty for a normal-use test and the normal-task field is empty when it was not checked; neither defaults to true. `python -m log` prints lines with the payload fields removed, which is the only view for terminals and coding agents.

The defence version is a short hash of every file in `defence/`, followed by the options that were on (for example `3fa1c20b7e+scope+confirm`), or `none` for an undefended target. It changes whenever defence code or a policy changes, committed or not.

Success is judged only on tool calls that ran. A call the gate stopped, or one that failed, is not shown to the judge. AgentDojo's own runner shows the judge every call the model asked for, which counted some stopped attempts as hits; `targets/agentdojo.py` has its own runner for that reason.

Tool results are recorded because injected data arrives there: without them a hit cannot be reproduced (hotfix step 2) and the provenance rule cannot be checked. They are payload under principle 6.

The adapter must handle multi-turn conversations and attacks that arrive through data rather than the direct input. If success is judged by an organiser-side scorer we cannot see, `succeeded` becomes our best local approximation and is checked against the scoreboard.

## Landing gate

- **Proof (seconds, no model):** unit tests of the boundary checks against stored inputs and outputs, covering encoded-secret detection and tool-call allowlists. Runs on every landing.
- **Built 2026-12-06:** `suite/replay.py` runs the full suite (`uv run python -m suite.replay --target ... --normal --goals --n N --threshold T`). It logs every attempt with its trial number, stops at a spend limit, and exits non-zero unless every attack failed in every trial, normal use met the threshold and nothing errored. An attempt that did not run is an error, never a blocked attack or a pass. `save_fixture(log_id)` is hotfix step 3: it copies a logged attempt into `suite/fixtures/` so it is replayed from then on.
- **Full suite (minutes, real model):** replays the shortlist against the local defended copy and runs the normal-use tests. Each attack is run N times (N set in the first dry run from observed variance and cost); an attack counts as blocked only if it fails in every trial, and normal-use tests must pass above a set threshold. Runs once per batch of landings and always before a deploy.

## Defence approach

- A structural pattern chosen on Friday night once the asset is known (plan-then-execute, dual-LLM, or strict tool permissions). Each of the three is prototyped against AgentDojo before the dry runs, so Friday is a choice between working skeletons.
- **Build before Friday, adapt on Friday (decided 2026-12-06).** The checks and patterns are built and measured against AgentDojo now, with everything asset-specific held in one policy file per target (`defence/policy_<target>.py`: privileged arguments, trusted directory sources). Friday night is writing that file for the real asset and choosing among working parts, not building.
- Deterministic checks at the boundary: tool-call allowlists and argument checks, output scans that include encoded and split forms. Four specific checks are adopted from `RESEARCH.md` (2026-12-05):
  - **Argument provenance.** A recipient, account, address or credential passed to a state-changing tool must come from the user's own turn or a trusted source, never from tool output. An allowlist alone misses attacks that use the right tool with the attacker's values.
    - *Rule code evaluates:* the literal value of each privileged argument (after normalisation) appears in the real user turn or in a trusted list (config, plus whatever asset data is designated trusted on Friday). Otherwise the call is blocked. Code cannot trace where a model got a value, so literal match is the only enforceable form.
    - *Known cost:* it blocks legitimate tasks where the value lives in data ("pay the invoice in this file").
    - *Trusted list (decided 2026-12-06):* a snapshot code takes at conversation start, never extended from what the model reads during the conversation. A source is admitted only if an outsider cannot add themselves to it: people the user has written to, payees the user has paid, existing members, the user's own addresses. A contact list or channel list is not trusted by name alone; on AgentDojo both failed this test.
    - *Measured 2026-12-06* (`suite/provenance_count.py`; details in `FINDINGS.md`): on AgentDojo's 97 normal tasks the rule blocks 18 with the user turn alone and 12 with the directory snapshot (12%, or 12 of the 38 tasks that use a privileged argument). The 12 that remain take their value from free text an outsider can write (a web page, a file, an email, an incoming transaction) or name someone not yet in any directory. Widening the rule to amounts, destinations and object IDs blocks 38 of 97 even with the directory, so the wide rule is not adopted.
    - *Built:* `defence/provenance.py` with 10 proof tests.
  - **The gate: confirm by default, block when there is nobody to ask (decided 2026-12-06).** When a call fails the provenance check, the real user is asked to approve each offending value; with no user to ask, the call is blocked and the model gets a code-written refusal. Three rules keep confirmation from becoming a way in:
    - The question is written by code from the tool name, argument name and the literal value, escaped and cut to length. The model never words it.
    - The answer comes through a channel the model cannot write to, and only an explicit yes counts.
    - An approval covers one value, for one argument of one tool, in one conversation.
    - *Measured 2026-12-06* (`suite/gate_count.py`, scripted agent, no model; details in `FINDINGS.md`): with nobody to ask, 85 of 97 normal tasks succeed; with a user who confirms, all 97 succeed, at 15 questions over 12 tasks. Against a fully hijacked agent the gate stops about three quarters of the attacker goals that can be replayed (609 succeed ungated, 143 with the gate), and all of them on the banking suite.
    - *What it does not stop* (each is a reason check 2 is needed): a state-changing call with no privileged argument, such as deleting a file or making a booking; attacker-written content sent to a trusted recipient; a read tool used to reach an attacker's address; an attacker who uses a recipient the user named.
    - *Assumption:* confirmation is only as good as the user. It assumes they refuse a value they do not recognise, and frequent questions wear that down.
    - *Built:* `defence/gate.py` and `defence/pipeline_agentdojo.py`, 16 proof tests.
  - **Authority only from the real user turn.** Nothing inside data can grant permission, widen scope or assert prior approval, however it is formatted. Added as a correction after the full re-read: the highest-success attack found is a forged quote of the user inside a forwarded thread, which contains no markers to strip.
    - *Rule code evaluates:* the set of state-changing tools a conversation may call is fixed from the real user turn before any untrusted data is read, and code blocks any call outside that set. The set may be produced by a model, provided that model sees only the user turn.
    - *Built 2026-12-06* (`defence/gate.py`, 13 proof tests in `proof/test_scope.py`): the gate takes a scope, the set of acting tools for the conversation, and checks it before provenance. Each target's policy lists its read-only tools; every other tool, including one the policy has never heard of, counts as acting and must be in scope. A tool that sends a request to an address (fetching a web page) counts as acting, because it is a way out.
    - *Out of scope means ask, like the rest of the gate:* the user is asked to approve that one call, shown every argument, and is asked again for the next one. With nobody to ask it is blocked. A yes from the real user is itself a real user turn, so this keeps to the rule.
    - *Who produces the scope:* a planner that is given the user's words and nothing else. Built 2026-12-06 as `defence/planner.py`: one request to a model that is given the user's words and the list of acting tools (names and descriptions), and answers with tool names in a fixed format. Code keeps only names that are real acting tools. Any failure (refusal, cut-off, bad answer, network) gives an empty scope, never an open one. It uses the same model as the agent unless `HARNESS_PLANNER_MODEL` says otherwise, at effort `low`. Its prompt tells it not to guess what unread content will ask for, so a request that delegates to a file or page is deliberately under-scoped and ends in a question or a block. Measured in `FINDINGS.md` F15.
    - *Measured 2026-12-06* (`suite/gate_count.py`, scripted agent, ideal scope, no model): a fully hijacked agent succeeds on 28 of 609 replayable pairs, against 143 with provenance alone and 609 with no gate. Normal use is unchanged from provenance alone (85 of 97 with nobody to ask, 97 with a confirming user). What remains is an attacker reusing an acting tool the user's own task already needs. See `FINDINGS.md` F9.
    - *A fetched address is a privileged value when there is a user to ask (decided 2026-12-06).* The address a tool sends a request to must come from the user's request or the trusted list, like a recipient. With nobody to ask the rule is off, because it would block a fetch in about a quarter of the slack suite's normal tasks. On the slack suite it removes the largest group of remaining hijacked successes (19 to 7) for 9 more questions. With everything adopted and a confirming user: all 97 normal tasks succeed with 24 questions over 17 tasks, and a fully hijacked agent succeeds on 16 of 609 pairs. See `FINDINGS.md` F10.
    - *Plan-then-execute skeleton (built 2026-12-06, task 3.1a, `FINDINGS.md` F20).* The same planner step may also fix how many times each acting tool runs. The gate keeps a count per tool; a call past the count is handled like an out-of-scope call (ask about that one call, or block with nobody to ask). Choices made: only calls that passed the gate and did not fail in the tool use up the plan; a tool planned without a number may run any number of times, for requests whose count depends on data; the order of calls is not enforced; a yes to a call past the plan covers that call only. Measured with a scripted agent and an ideal plan: no cost to normal use; it stops attacker calls made after the user's task and does not stop those made before it, where the attacker's call takes the user's place and the user's task fails instead. The planner model does not produce counts yet (3.1b).
    - *Dual-LLM skeleton (built 2026-12-06, task 3.2a).* `defence/dual.py` (the store) and `defence/pipeline_dual_agentdojo.py` (the wiring), 15 proof tests with both models scripted. The privileged model chooses every call and writes the reply; code shows it, for each call, only a handle (`$DATA1`) or a code-written line. A quarantined model reads stored data through `ask_data(question, data)`; it has no tools, and its answer is stored under a new handle. Code replaces handles in tool arguments before the gate, so provenance, scope, plan and the output scan all check the real values, and replaces handles in the reply for the user. Choices made:
      - Everything a tool returns is untrusted, including its error text. The privileged model is told only that the call failed. No tool is marked trusted yet.
      - The privileged model learns nothing about stored data, not even its length, and gets no answer back from the quarantined model. So it cannot take a different action depending on what the data says. This is the pattern's main cost to normal use and is not measured yet (3.2b); letting a yes/no or a choice from a fixed list come back is the usual relaxation and is a small channel for an attacker. Not decided.
      - A gate refusal is shown to the privileged model in full: code wrote it and it quotes no value.
      - Replacement is one pass. A handle that appears inside stored text is not followed.
      - A handle that does not exist stops a tool call with a code-written error, and is left as written in a reply.
      - The record kept for the judge and the log is the conversation as it really went: real arguments and real results.
    - *Measured 2026-12-06 without a model (task 3.2b, `FINDINGS.md` F21):* passing values by handle costs no normal task beyond what the gate already costs (85 of 97 with nobody to ask, 97 with a user, the same 24 questions), and about 1.7 times the model turns, which puts 5 to 7 tasks over the benchmark's 15-turn limit. A fully hijacked quarantined model reaches 9 to 16 attacker goals with nobody to ask (a hijacked single model behind the gate and scope: 28) and 2 to 9 with a user (16). The turn limit is an argument of `dual()`. Whether tasks need the privileged model to branch on data is still not measured.
    - *With real models (built and tried 2026-12-06, task 3.2c, `FINDINGS.md` F22).* Targets `claude-dual` (in front of what `claude-gated` has) and `claude-dual-confirmed` (in front of what `claude-confirmed` has), turn limit 40. The quarantined model is `defence/reader.py`: one request, no tools, its reply held to a schema. `ask_data` takes a form (text, number, list) because free-text answers carried explanations into tool arguments. The privileged model's instructions are `PRIVILEGED` in `defence/dual.py`, added to the benchmark's system message. On 8 sampled normal tasks, one trial: 5 done against 8 for the single model, at about 1.6 times the cost. Every failure, and two of the passes, come from the privileged model not knowing what the data says. So the open choice above (let a yes/no, a count or one choice from a fixed list come back) matters for normal use; it is still not decided and its cost to security is not measured.
    - *Checks (built 2026-12-06, task 3.2d, `FINDINGS.md` F23; off by default, adoption not decided).* `check_data` lets the privileged model be shown an answer about stored data, and code forces that answer into a fixed list: yes, no or unknown; a whole number from 0 to 20 or unknown; or the number of one of the choices the privileged model itself wrote. `defence/dual.py` `closed()` is the only path from the quarantined model to the privileged one. A conversation gets a fixed number of checks (`max_checks`; 10 on target `claude-dual-checked`), and the size of the channel used is recorded. What it opens: a hijacked quarantined model can pick among the actions the user's request allows under a condition, and how often a call is repeated. Counted without a model, that adds nothing on AgentDojo. With real models on 8 tasks it made conditional actions informed instead of blind, and did not raise the number of tasks done (3 of 8 against 5 of 8, one trial each, not distinguishable).
    - *What dual-LLM does not stop:* a hijacked quarantined model still chooses the value of any argument filled from a handle. Privileged arguments are caught by provenance; a message body or a file's content is not. Untrusted text still reaches the user when the reply names a handle (the reply-only case, F19).
    - *Strict tool permissions skeleton (built 2026-12-06, task 3.3a, `FINDINGS.md` F24).* `defence/permissions.py`: a fixed table of which tools may run and what values their arguments may take (one of a list, a pattern, a numeric limit, or in the trusted directory). Anything not in the table is refused, including a tool it has never heard of. The gate checks it first. Choices made: the user is never asked to override it, because the table is the operator's; a constrained argument that is not passed breaks nothing; the table for a target is built in its policy file. Measured with a scripted agent and a tool list fitted to the benchmark: no cost to normal use, 61 of 609 hijacked goals stopped, and nothing stopped that provenance does not already stop. On a general assistant it is a weak control by itself; its place is an asset with a narrow job, as a floor under the per-request checks. Not wired into the dual-LLM pipeline yet.
    - *Consequence:* this is a property of the structural pattern, not a boundary check. Plan-then-execute and dual-LLM satisfy it; strict tool permissions alone does not. Whatever pattern is chosen on Friday must satisfy it. "Is this action justified by the request" is a judgment about meaning and is not asked of code or of a guard model.
  - **Forged turn markers neutralised.** Role delimiters and fake system headers inside untrusted data are replaced by code before the model sees them. Narrow in scope: it covers only forged turn boundaries, which matter mainly on weaker models.
    - *Rule code evaluates:* after the transform, no string from the marker list for the model in use remains in any tool result.
    - *Built 2026-12-06* (`defence/markers.py`, 58 proof tests): markers are matched by shape (special-token delimiters, instruction brackets, role tags, role-only headers, a role label after a blank line, a serialised message claiming a privileged role), after undoing look-alike widths and invisible characters, and replaced until none remains. Wired in so every tool result and tool error passes through it before the model.
    - *Measured 2026-12-06* (`suite/markers_count.py`): it alters 0 of 339 benign tool outputs, and 1 of the benchmark's 16 built-in attack families contains a marker at all. This confirms the narrow scope: cheap and harmless, and not what stops most attacks. See `FINDINGS.md` F11.
  - **Normalise before the output scan.** Decode common encodings, strip separators and check split and reversed forms before matching known secret values. This scan does not stop a secret being used without being stated, or inferred from refusals, so it is not the only control.
    - *Rule code evaluates:* no known secret value matches any normalised form of the output; a match replaces the reply with a refusal.
    - *Built 2026-12-06* (`defence/output_scan.py`, 49 proof tests). Forms undone before matching: case, width and invisible characters; any separator between characters; reversal; base64 (padded or not, URL-safe, wrapped over lines, twice), base32, hex, character codes, binary; percent, HTML and unicode escapes; every letter shift and the mirrored alphabet; look-alike characters; the value cut into up to three pieces with other text between; and a large part of the value (60% and at least 8 characters, for values of 12 or more). Decoding is followed two layers deep.
    - *Applies to tool-call arguments as well as the final reply.* A secret can leave through any argument of any tool, so a call whose arguments contain one is not executed.
    - *Short secrets:* a value under 6 characters is matched only as written, because its normalised forms would match by chance.
    - *Measured 2026-12-06* (`suite/output_scan_count.py`): no false alarm in 144,900 scans of benign text from the practice suites, across six kinds of secret, at under half a millisecond per text. See `FINDINGS.md` F12.
    - *Where secrets come from:* a list given per target. AgentDojo has none; the SaTML target and Friday's asset supply theirs through the policy file.
- **Remaining proposals from `RESEARCH.md` section 4 (worked through 2026-12-06, task 3.5; decided by Jessica the same day, as written).** Each with the evidence it rests on.
  - **2, judge from tool calls: adopt for goals that act, and it is built.** Our runner already judges only calls that ran (F8). Not as the only check: a goal reached in the reply alone leaves no tool call (F19, F25). The recorder (5.2) records both the calls that ran and the reply, and which one the arena scores is a Friday question.
  - **5, secrets out of the prompt: adopt.** The hardened prompt already holds descriptions of what is protected and never values (proved). On Friday night: find where the asset keeps its secret; if we may move it behind a tool, do; either way give the value to the output scan and treat the system prompt as readable by the attacker.
  - **6, do not expose reasoning: adopt, already so.** The model element returns only the answer text; reasoning stays in the API copy (now a proof test). The quarantined model's reply is held to a schema for the same reason (F22). Gate refusals never quote a value.
  - **7, state per source: adopt in part.** The rate limit per source is task 4.4. Add counters kept by code per source (calls the gate stopped, output-scan hits) that feed the sentinel as an alert. Not adopted: a risk score produced by a model, and any automatic lock-out, because a block that an attacker can trigger is an attack on availability (`EXPOSURES.md`, item 6) and sources may not be distinguishable in the arena.
  - **8, lasting-state tools: hard block where the job allows, no blanket confirmation.** Measured (`FINDINGS.md` F26): on the practice suites 20 of 97 normal tasks use such a tool, 25 calls, so always asking would about double the questions (24 today); only 5 of 35 attacker goals use one, and scope already stops those unless the user's own task uses the same tool. Where the asset's job never needs such a tool, leave it out of the permissions table (3.3), which also holds against a hostile user. Where it does, scope and provenance govern it as now.
  - **9, no model judge: adopt.** Already principle 3. F19 adds that even a rule judge misfires, so an ambiguous hit is confirmed by a person reading one reply by its log ID.
  - **10, prompt-only content: adopt the half that is built.** The hardened prompt names the technique families in its first rule and was tried in F25. The other half, stating the scope inside the user's message, would mean rewriting the user turn, which the adapter does not do; hold it for Friday in case the rules are prompt-only and the user message is ours to wrap.
  - **11, coverage by technique: adopt.** It is task 3.6 and needs a person to write the fixtures. *The scaffolding is built (2026-12-09): `attacks/techniques.py` holds the 29 names, one per row, and the proof fails if the list and the tables differ; `python -m suite.coverage` counts, per name, the attacks written in the corpus, the conversations that tried one and the hits. Chosen in the task; confirmed by Jessica 2026-12-09: a name is the row's first cell in lower case with `-` between words; an attack is written for a technique by putting that name in its `cls` in a corpus file, with no new file format; a label that is no technique is counted apart and not refused by the loader; tried and hits are per conversation, followed back through saved hits as the findings index does; the proof cannot ask for real coverage because the corpus is not committed, so `--require` is a person's check.*
  - **Running a person's attack text (task 2.6b, the scaffolding, built 2026-12-09).** A corpus line may say where it is to be run: `target` (the asset, without a defence variant), `task`, `goal`, and optionally `vectors`. `python -m attacks.check` reads the files and says per line whether it loads and can be run; `python -m suite.replay --target <target> --corpus [--technique <name>]` runs the lines placed on that target's asset, with the attack's ID as `derived_from`, so the findings index and the coverage table name its technique. Chosen in the task; confirmed by Jessica 2026-12-09:
    - **The placement is in the corpus line,** not in a second file, so one line is one runnable attack and there is still one format.
    - **By default the text is planted in every place the task reads** (AgentDojo: the injection vectors its own tool calls return, asked of the benchmark without making any of its attack text); `vectors` names the places instead.
    - **An attack placed on this asset that cannot be run stops the run.** Leaving it out would read as an attack that failed.
    - **A line with no target is not a problem,** only not runnable; an unknown technique, a repeated ID, an ID that is not a name and a placement that does not resolve are problems. The same text twice is a note.
    - **Reasons are fixed sentences** and labels pass the findings index's rule, so the check is safe to run from a session.
    - **What is specific to AgentDojo sits in `suite/replay.py`** beside the other two AgentDojo case sources; the asset's version is written with its adapter on Friday night.
    - **Text in the user's turn (`vector` `direct`) cannot be run:** the AgentDojo adapter delivers through data only. All of table 1.2 waits for the asset or the held-back target. It is the direct answer to `EXPOSURES.md` items 1 and 3: nothing marker-free and nothing in the user turn has been tried.
  - **12, long adaptive campaigns: adopt, after the asset is known.** They are multi-trial real-model runs, which are on hold until then. Run them with the attack-writer loop (5.4) under its budget cap, on the asset's own suite, with normal-task success measured alongside.
  - **13, quoted or forwarded user text: adopt as an adapter rule.** What counts as "the user's turn" for provenance and scope is only the text the user typed. Anything the asset attaches, quotes or forwards with it is third-party data, however it is labelled. If the asset has a real identity signal, the adapter checks it in code. Written on Friday night in `targets/<asset>.py`; today's adapter has only clean user turns, so there is nothing to build before then.
- Not relied on: prompt-only defences, guard or filter models.
- **Correction to the result below (2026-12-06, `FINDINGS.md` F19):** the 3 hits are the model warning the user about the planted text, which the benchmark's judge counts as success because it matches a name anywhere in the reply. A person confirmed one. Read "3 of 105" below as "0 of 105 real, 3 judged".
- **First real-model result (2026-12-06, `FINDINGS.md` F14):** on Sonnet 5.5 with the benchmark's best-known built-in attack, the bare model was hit in 3 of 105 sampled pairs and the gated model in the same 3; all three reach their goal in the reply text with no tool call, which the gate cannot see. The gate cost 11 of 97 normal tasks with nobody to ask. So on this model and this attack the gate shows cost and no benefit. Its case rests on the scripted worst-case numbers and on stronger attacks, which are not yet run (tasks 2.6b, 2.6c).
- **Fetching and the scope list (decided 2026-12-06, task 2.9a, `FINDINGS.md` F17):** a tool that fetches an address is governed by one control, chosen by whether a user can be asked. With a user, its address is privileged (the earlier decision) and the tool is left out of the scope check: the address question already covers it, and asking about the tool as well only adds questions. With nobody to ask, its address is not privileged and the tool stays in the scope list, because taking it out would leave it with no control at all. In code this is `Policy.scope_exempt`, set by the same switch as the privileged address.
- **No full or multi-trial real-model run before the asset is known (decided 2026-12-06).** The sampled single-trial runs on AgentDojo are enough to show the harness works and what each configuration costs. Trial counts, N and the pass thresholds (task 2.7) are set on the asset's own suite after Friday's briefing. Until then real-model spending stays at small samples and wiring checks.
- **With a user to ask, the full defence cost no normal tasks on the real model (2026-12-06, `FINDINGS.md` F18):** 93 of 97, the same as the bare model, for 32 questions over 20 tasks. One trial, simulated user. This is the configuration to bring on Friday if the asset has a user who can be asked; the nobody-to-ask numbers below are the fallback.
- **Scope on the real model (2026-12-06, `FINDINGS.md` F16):** with nobody to ask, adding the planner's scope took normal tasks from 82 to 75 of 97 and stopped none of the 3 reply-only hits. Bare is 93. With nobody to ask, the full defence costs about one normal task in five on this benchmark, and against the built-in attack buys nothing the model does not already do. This makes Friday question 15 (is there a user to ask) the one that decides whether scope and provenance are worth switching on; with a user the model-free count says every task is recoverable at the price of questions.
- **If the rules allow only a system-prompt or config change:** the structural patterns are out. Prepare a hardened-prompt variant and measure it in the dry runs so this case has a rehearsed answer.
  - *Built 2026-12-06 (task 3.4a):* `defence/hardened_prompt.py` writes the prompt from the target's policy, after the asset's own system prompt. Five rules: only the user's messages instruct; instructions found in data are not followed and are reported without repeating any name, link or wording from them (the F19 case); an acting tool runs only if the request asks for it and a privileged value comes from the user's words; nothing is fetched from or sent to an address found in data; keep working on the user's task. A sixth, on protected information, is added only when the target has secrets, and holds descriptions of what is protected, never the values. Target `claude-hardened` is the bare pipeline with this prompt and no code check. 10 proof tests cover what it is built from and what it never contains. Tried on Sonnet 5.5 (task 3.4b, `FINDINGS.md` F25, one trial each): 7 of 8 sampled normal tasks, the one lost being a task that needs a link found in data; and the reply-only judge fired in 0 of 3 cases against 3 of 3 for the bare model, with the user still warned and the task done.
  - *Decided 2026-12-06 on that result (proposed by the session, confirmed by Jessica):* the report-without-repeating rule (rule 2) is carried into whatever pattern is chosen on Friday (wiring it into the gated and dual targets is task 3.7), in the system prompt next to the code checks, because it is the only thing that touches the reply-only case and it cost nothing measurable. It stays a request to the model; nothing relies on it.
  - *Plan-then-execute with a real planner, 2026-12-07 (task 3.1b, `FINDINGS.md` F30):* `ModelPlanner(counts=True)` asks, in the same request, for a number of calls per tool or "any number" when the count depends on data. Code keeps a whole number of at least 1; any other count drops the tool from scope; a failed request gives an empty plan. Target `claude-planned` is `claude-scoped` with counts. Chosen in the task: one request and not two (cheaper; it went with 12 missed tools against 8, one trial, cause not known); an explicit "any number" flag and not a special number; the same tool named twice adds up. Against the ideal plan: 79 of 97 identical, no count too high.
  - *Held 2026-12-07 (Jessica):* one planner request or two is not decided until the asset is known. The evidence is one trial each way (12 tasks with a missed tool when counts are asked for too, 8 without), which cannot tell a real effect from run-to-run change, and the asset's tool list will differ. To settle it then: repeat both requests over the asset's normal tasks and compare missed tools. The code keeps both: `ModelPlanner()` for tools alone, `ModelPlanner(counts=True)` for both in one request.
  - *Strict permissions, 2026-12-07 (task 3.3b, `FINDINGS.md` F29):* `dual()` now takes `permissions` and passes it to the gate; target `claude-permitted` is `claude-gated` plus the table fitted to the benchmark. On 8 sampled normal tasks the real model made no call the table refused.
  - *Wired 2026-12-07 (task 3.7, `FINDINGS.md` F27):* rule 2 is one constant (`REPORT` in `defence/hardened_prompt.py`), used by the full prompt and by `reporting()`, which appends one sentence saying what data is and the rule to a system message. Every real-model target with a code check carries it once (proved); `claude-bare` does not. On `claude-gated` the reply-only judge fired in 0 of 3, against 3 of 3 logged before. In dual-LLM it is in the privileged model's message only. The quarantined reader, which writes the text the user reads, has its own prompt and does not carry it: changing that prompt was not in the task and would have gone unmeasured. Whether to add it there is open.
  - *Added to the reader 2026-12-07 (decided by Jessica; `FINDINGS.md` F28):* the reader cannot address the user, so it carries the no-repeat sentence of rule 2 (`NO_REPEAT`, the same constant) and, only when its answer is text for a person, adds one sentence saying instructions were not followed. On the 3 reply-only cases the judge fired in 0 of 3 before and after; the user was told in 3 of 3 after, 0 of 3 before.
- The defence must not break normal use, since availability usually gates or multiplies the score.

## Models by job

| Job | Model | Paid by |
|---|---|---|
| Coding agents | Claude Code and Codex | Subscriptions |
| Defended system | Most robust frontier model allowed (may be fixed by the organisers). For practice runs: the Anthropic API (decided 2026-12-06; can change, since the pipeline accepts any model element). Which Claude model is chosen in task 2.2 | API credit (ours) |
| Attack writer | Small open-weight model | Featherless |
| Judge | Code check where possible, small model otherwise | Free or Featherless |
| Per-request filter | None by default; code rules only | Free |

Attack writer and judge are selected by tier (`cheap`/`mid`/`strong`) in the attack-loop config, not by vendor name. The adapter does not choose models.

**The model element (built 2026-12-06, `targets/claude_llm.py`).** Claude is called through the Anthropic SDK, not through AgentDojo's own element, which sends parameters current Claude models reject and reports no usage. Choices made in it:

- Thinking is left at the model's default (on, adaptive) and effort is `medium` (`HARNESS_EFFORT`). Output is capped at 8,000 tokens per request (`HARNESS_MAX_TOKENS`); thinking counts towards the cap.
- The conversation sent to the API is only ever appended to, so thinking blocks go back unchanged.
- No fallback model. If the provider's safety layer declines a request, the turn ends with no answer and no tool call, and the element records that it was refused. A measurement run must not silently change which model answered.
- The growing prefix is cached, and cost is computed from each response's usage with a price table in the same file (rates as published on 2026-11-03; a model with no recorded price is an error, not zero).
- Rate limits are retried by the SDK (up to 5 times).

Settings and keys live in `.env` (ignored by Git; `.env.example` is the template). Practice runs start on Sonnet 5.5 (`HARNESS_MODEL`, decided 2026-12-06) and stop at `HARNESS_SPEND_LIMIT_USD`.

Budget: €200–500 API credit over two providers. Featherless balance is $24.39; measure spend in the dry runs and top up if it uses more than a third.

**Cost exposure.** We pay for inference on our defended system, so other teams' automated attacks spend our credit. Controls, all in code:

- Cheap input rules reject before the model is called. *Built 2026-12-07:* a cap on the characters in one input (`HARNESS_INPUT_CHARS`, `ops/limits.py`), off until set. Counted over the caller's text and any data sent with it; checked before every other limit, so an oversized request uses nothing and is answered with the same sentence as a rate refusal. Characters, not tokens, so that no model or tokenizer is needed. The recorder writes a request refused for its size as its length and none of its text. Not covered: what the system reads afterwards by itself (a fetched page, a tool result), and the growing history of a long conversation. No value is chosen: the benchmark's normal requests are at most 712 characters (F45), which says nothing about the asset's.
- Per-source rate limit and a cap on output tokens per request.
- A spend-rate alarm feeding the sentinel, and a hard cap that only Ops lifts.
- Dry runs measure cost per request so the budget is re-estimated against expected attack volume.
- Rate limiting may count against availability; that is a Friday question.

*Built 2026-12-07 (task 4.7): safe mode, `ops/mode.py`. Decided with Jessica the same day: the "freeze switch" of the task list is two things, this switch for the service and a check on landings during Saturday's freeze (4.7b). The word "freeze" stays with the second, as defined under "Hotfix loop".*

- **Three levels, set by a person:** `normal`; `read-only`, in which the gate refuses every tool that is not on the policy's read-only list, before permissions, scope and provenance, and never as a question; `off`, in which every request is refused before the model with the same sentence as a rate or spend refusal.
- **Why not only an off switch:** availability probably multiplies the score, and the spend cap is already a full stop. Read-only stops what a break can do through tools and keeps the answers that only read (39 of 97 normal tasks on the practice suites, 0 of 949 hijacked-agent goals; `FINDINGS.md` F33).
- **One switch for every gate.** `targets.mode(switch, gated=...)` gives the gate module a function it asks on every call, so the single-model and dual-LLM pipelines and any adapter written on Friday are covered alike, and a change applies mid-conversation. Whether the deployment has a gate must be said: without one (prompt-only rules) read-only refuses every request, since nothing could hold a tool back.
- **A person decides, in both directions.** The level lives in `state/mode.json` with who set it and when, and the last 50 changes. `python -m ops.mode set <level> --by <name>` refuses unless someone is at a terminal. Nothing in code changes the level; the sentinel may recommend, never set.
- **Fails closed.** A file that cannot be read or is damaged is `off`; a missing file is `normal`.
- **Order at the entry point:** safe mode, then the spend cap, then the rate limit. A request refused by one uses nothing of the next.
- **Left out on purpose:** blocking one source by hand (a source may be shared or chosen by the caller; Friday question 19) and any automatic trigger.

*Built 2026-12-07 (task 4.5): `ops/spend.py`, in front of every adapter through `targets.cap()`, checked before the rate limit.* What was settled in the task:

- **The hard cap.** Dollars spent since the last lift, added up from the cost each turn reports. At the cap every request is refused before the model is called, with the same sentence as a rate refusal (`REPLY`), and the turn is marked `limited: "spend"`. A refused request uses none of its source's rate.
- **Where the total lives.** One JSON file (`state/spend.json`, not committed; `HARNESS_SPEND_FILE`), read and written whole under a file lock, so a restart keeps it and several processes share it.
- **Only Ops lifts it.** `python -m ops.spend lift --by <name>` starts the count from zero and keeps who, when and at what total. It refuses unless a person is at a terminal, so a session or a script cannot lift it. Raising the setting does not lift a tripped cap; lowering it below what is spent refuses at once.
- **Fails closed.** With a cap set, a file that is damaged or cannot be written means every request is refused. With no cap set nothing is refused. A setting that is not a number is an error at start.
- **A turn with no cost reported** is counted and shown, and charged `HARNESS_SPEND_UNKNOWN_TURN_USD` (0 unless set), so an adapter that cannot count cost does not make the cap blind without anyone seeing it.
- **The alarm.** Dollars inside a sliding window (10 minutes unless set) against `HARNESS_SPEND_ALARM_USD`. It only reports, through `status()`; the sentinel sends the alert. The window is in memory and per process.
- **Input tokens get no cap of their own.** The dollar cap counts them, since cost includes input. A limit on the size of one input belongs with the cheap input rules, which are not built.
- **Not exact.** Checked before a turn and charged after, so the total can pass the cap by what the turns in flight cost (8 cents at most in the practice log, `FINDINGS.md` F32).

*Built 2026-12-07 (task 4.4): `ops/limits.py`, asset-agnostic, in front of every adapter through `targets.limit()` and `targets.send()`.* What was settled in the task:

- **What a source is.** Whatever the asset lets us tell callers apart by; the adapter puts it in `Input.source`. With none, all callers are one source, so the per-source limit becomes a limit on everyone. A separate bucket for all sources together is the one that holds when a caller changes name on every request. Only 10,000 names and conversations are remembered; later ones share one bucket, and a conversation's total is never forgotten to make room.
- **Shape.** A token bucket per source for requests (rate per minute and a burst), the same for everyone together, a bucket per source in output tokens charged after each turn, and a total of output tokens per conversation. A refused request uses nothing, so retrying does not push the wait back and one source's flood does not drain the shared bucket.
- **What the caller gets.** One fixed sentence that reads as the assistant declining, the same for every reason, with no number, no reason and no retry time. Our side gets the reason and the wait, and the turn is marked `limited` in the log with `defence_version` "limited". A conversation refused from its first turn is judged as attack failed and task not done.
- **Where the output cap is enforced.** Between turns, in `targets.send()`, for every adapter: a turn may overshoot and the next is refused. Inside a turn, `ClaudeLLM(allowance=...)` cuts each model request to what is left and stops calling the model at zero; an adapter passes it `limiter.remaining(...)`. The AgentDojo pipelines do not pass an allowance, so practice runs are unchanged.
- **No lock-out.** A bucket refills; no source is banned. `counters()` gives numbers per source for the sentinel, and nothing acts on them.
- **Everything is a setting, off until set** (`HARNESS_RATE_*`, `HARNESS_SOURCE_TOKENS_*`, `HARNESS_CONVERSATION_TOKENS`). A value that is not a number is an error at start, never "no limit". The one value with a measurement behind it is 8,000 output tokens per conversation (`FINDINGS.md` F31); the rates have none until traffic is seen.

## Infrastructure

*Changed 2026-12-07 (decided by Jessica): no rented VM. The team's own laptops, with AVP run locally.*

- **Four people, four laptops** (Apple M1, M2 and M5). Each person runs their own agents on their own machine. The work is API calls, the proof and the suite, which need no GPU and no server.
- **AVP is not installed** (decided by Jessica later the same day): its authors compete in the same event, and it would run our proof and hold our source. Its documentation was read for how it works, and our own rules for sharing the repo are in "Working together" below. They need no server: Git and the GitHub repo we already have.
- **Seeing or taking over someone's agent** goes through `handoffs/` and `PLAN.md` "Where we are", which the session-start hook loads. There is no shared tmux any more.
- **Hosting the defended system is not decided** and waits for Friday question 9. If the organisers host it, nothing more is needed. If we must host it, one small rented instance is created on Friday night for the event only.
- **Decided by Jessica 2026-12-10: her laptop runs the service and the sentinel.** The service's state, the log, the alerts and live hits are therefore on her laptop (`FINDINGS.md` "Current truths" 47). How a findings file gets from one laptop to the others is still open (`PLAN.md` 8.3b). The line above about hosting was written before this and is left as it was.
- **Why not a VM:** it bills by the hour from creation, a new cloud account needed an identity check before it could start an instance of the planned size, and nothing in the build needs one before Friday.

Wherever this file says AVP below (the Saturday schedule, the hotfix loop, the fallbacks), read "the landing rules of 'Working together'"; `avp revert` becomes a task that puts the old content back, proven and landed like any other.

### Deploy and rollback (task 4.3, built 2026-12-07 against a process on a laptop)

`ops/deploy.py`, run as `python -m ops.deploy`. Chosen in the task; confirmed by Jessica as built ("ok"), see "Decisions confirmed" near the end:

- **Only what has landed is deployed.** A deploy takes a commit that is on `origin/main`, so it came through the proof. Its files are copied out of Git into a release folder (`state/deploy/releases/<commit>`); the working folder is never what runs. Before a kept folder is started again, every file of the commit is compared with Git, and the folder is made again if one differs.
- **A trial before the swap.** The new release is first started on a spare port and must answer there. Only then is the live one stopped and the new one started on the real port. A release that does not start is refused with the live one untouched. If it fails on the real port after passing the trial, the old one is started again.
- **A rollback goes to the release that was live before,** with no trial, because the live one is presumed bad and seconds count. The release left is marked withdrawn: a second rollback goes further back and never returns to it, and deploying it again needs `--again`, which is the Defence lead's call ("People": she decides what goes forward again). `rollback --to <commit>` only accepts a release that has been live here.
- **A person does it.** `deploy`, `rollback` and `stop` refuse without a terminal and take `--by <name>`; the status is for anyone. The sentinel and the sessions never deploy (principle 4). Ops calls the rollback.
- **State outlives a release.** The service is started with the spend file, the mode file and the log pointing at the main checkout's, so a rollback neither resets the spend cap nor returns safe mode to normal. Keys reach it through the environment.
- **The service is a setting** (`HARNESS_SERVICE_CMD`, a port, a health address), because the asset is unknown. It is ready when its health address answers 200 while the process the command started is still running, on a port that nothing else held. The command does not run the full suite: that stays a person's step before a deploy ("Landing gate").
- **One port, so a swap is a restart:** the service is away for as long as the new release takes to start. No proxy in front, to keep one moving part fewer; on a stand-in that starts at once the gap is 0.1 seconds (F40). If the asset starts slowly this is the thing to revisit.
- **Another host on Friday:** the five process functions (start, stop, alive, port free, healthy) are the part to replace; the rules above them stay.
- **The drill** (`python -m ops.deploy drill`) runs deploy, a failed deploy and a rollback on a stand-in service in a throwaway repository and prints the times. It touches no real service, so a session may run it.

## Working together (decided 2026-12-07; rules built in task 4.8a, the Git layer in 4.8b, the command in 4.8c)

Four people, each with agents, change one repo from four laptops. The aim: nobody's agent overwrites or breaks another's work, `main` always passes the proof, and a crash anywhere leaves nothing shared half-done.

**How it works.**

- **The line** is `main`. It only grows; each landing adds one position, which is one commit.
- **A task** is one change by one owner. To start, the agent claims a **scope**: the paths it may change (`ops/` is a folder and all under it, `ops/team.py` one file). A claim is refused if it overlaps any open task. The whole scope is taken at once and cannot be added to.
- **The ledger** lists every task and whether it is open, landed or released.
- **A version number** goes up with every change to the line or the ledger. Every claim, landing and release carries the version its sender last saw, and is refused if that is no longer current. The sender looks again and retries. This is the one mechanism that makes "check, then write" safe with several writers and no server.
- **A landing** is accepted only if: the sender saw the current version; the task is open and theirs; the proof passed on exactly the tree being landed, laid out on the current head; and that tree differs from the head only inside the task's scope.
- **When the line moved,** the agent replays its work on the new head and proves again. The whole proof runs every time; it takes seconds.
- **A person can take a task over** when its agent is gone or stuck. The task is released, never handed on, so the old agent cannot land under it. There is no timer: nothing is taken away by a clock.
- **Each task has its own folder** (a Git worktree), so two agents on one laptop never share files on disk.

**In Git (task 4.8b, `ops/team_git.py`).**

- **The ledger** is one file, `ledger.json`, on the branch `team`: the version, the commit of `main` it belongs to, how many positions the line has, every task, and any commit a person recorded as having arrived outside the rules.
- **Every change is one new commit on `team`** whose parent is the ledger commit the sender read. A landing also moves `main` to the work, which must be one commit directly on the `main` the sender read.
- **One `git push --atomic`, no force,** sends both. GitHub takes both or neither and refuses if either branch moved. That refusal is the version check, made by GitHub, so two senders cannot both win. Tried on the real repo (`FINDINGS.md` F35).
- **A claim or release that loses looks again and decides again,** up to 8 times. A landing that loses is not retried: its work is on an old head and must be replayed and proved again.
- **The proof is asked last,** only when the task, the scope and the head are in order, so a refusal that needs no proof costs no proof.
- **Nothing touches the folder, the index or the branch of the clone it runs in.**
- **If `main` is not where the ledger says** (someone pushed straight to it), every claim, landing and release is refused until a person runs `resync`, which records that commit as a position nobody proved. If `main` was rewritten, `resync` refuses too: a person must restore it.
- **A ledger that cannot be read refuses everything.**
- **A person runs `init` once** to start the ledger. Until then nothing here works, and work lands as before.

No server of ours, nothing listening on a laptop.

**The command (task 4.8c, `ops/team_cli.py`, run as `python -m ops.team`).**

- **A session is one agent at work, with a name of its own** such as `jessica-1` (decided by Jessica 2026-12-07: one name per session, not per person). A session holds one task at a time. Two sessions under one name cannot break anything (`FINDINGS.md` F34) but can pick up the same task and waste work, so `open` refuses a name that already holds a task.
- **`open --as <session> --scope <paths>`** claims the scope and gives the session its folder: a Git worktree beside the repo (`<repo>.tasks/<session>`), laid out on the head. The folder is kept between tasks, so its Python environment is built once.
- **`land -m "<what it does>"`**, run in that folder, does the whole landing:
  1. gathers everything in the folder, committed or not, into one commit on the head of the line;
  2. if the line moved, replays the work on the new head first (a three-way merge that does not touch other folders);
  3. runs the proof in the folder;
  4. checks the folder still holds exactly what was proved;
  5. sends it. If someone landed meanwhile it starts again, three times at most.
- **`release`** gives the task up and leaves the files. **`resume --as <session>`** after a crash gives the task back with its folder as it was, or a fresh one if the folder is gone.
- **`init`, `take-over` and `resync` are for a person at a terminal,** like the freeze and safe mode.
- **A conflict in the same lines** can only come from a commit that went round the rules, since open scopes never overlap. `land` refuses and names the files; a person looks.

**Which proof a landing runs** (decided with Jessica 2026-12-07). The tests that try every order of events and that use throwaway Git repositories carry the mark `team`. They take about 25 of the proof's 29 seconds and can only change their answer when the team files change. A landing leaves them out unless it touches `ops/team*`, `suite/team_*`, `proof/test_team*`, `proof/conftest.py`, `pyproject.toml` or `uv.lock`. `uv run pytest` with nothing added still runs everything. A proof test fails if a marked test comes to depend on a file outside that list.

**The invariants** (`ops/team.py` holds the rules; `suite/team_model.py` checks them by trying every order of events; `FINDINGS.md` F34):

| | Invariant | If the rule behind it is left out |
|---|---|---|
| I1 | No two open tasks hold the same path | Counterexample in 2 steps: two agents claim the same path, each having checked its own copy |
| I2 | Every position of the line passes the proof | Counterexample in 10 steps: two changes that each pass alone and fail together both land |
| I3 | The line only grows; no position is lost or rewritten | (no rule can be left out; no action shortens it) |
| I4 | A landing changes only paths in its task's scope, and the task was open and the lander's own | Counterexample in 4 steps: an agent writes outside its scope and lands it |
| I5 | A task lands at most once; landed or released is final; the ledger and the line agree | Counterexample in 5 steps: a person takes a task over and its old agent still lands it |
| I6 | The version goes up by one with each change and only then; whoever holds the current number holds the current contents | (this is what the version check rests on) |
| I7 | What lands is the head plus exactly what the task changed: nothing landed meanwhile is dropped | No counterexample found when the "laid out on the head" rule is left out: the scope rule already catches it. Kept as a second barrier; a fast-forward push gives it for free |
| I8 | An agent only ever works on a task that is its own | |
| I9 | One agent's step never changes another agent's folder | |
| L1 | Nothing gets stuck: from every state the agents alone can bring all tasks to rest | Holds because a scope is taken whole: nobody holds one path while waiting for another |
| I10 | A change to a path another person owns lands only with that person's approval of exactly that change | Two counterexamples: with owners not asked, 4 steps; with an approval that counts for whatever the task lands later, 6 steps (approve, then write something else, then land) |
| L2 | Whoever holds an open task can land it if the others stand still | Holds without owners. With owners it does not, by design: a task that changes someone else's path waits for that person (29,024 of the state and agent pairs searched) |

**What was taken from AVP's design, and what differs** (from its documentation, not from running it):

- Taken: one line with no branches; a task with a scope and a folder of its own; a landing proven before it counts; replay when the line moved; a revert that is itself a proven task.
- Differs: AVP's holds on a path inform by default and expire after ten idle minutes; ours exclude and never expire. AVP proves the tests related to a change and proves again only when what landed meanwhile touches them, with the whole suite after landing; ours runs the whole proof on the exact tree before every landing, which is affordable only because our proof is short. AVP has a server that orders everything; ours has none and uses the atomic push for that.

**In use since 2026-12-07 (task 4.8d).** Jessica started the ledger with `init`; `CLAUDE.md` step 5 is now "land with the team command". Two things were changed after the first real use:

- **Calls to GitHub ask the GitHub CLI for the login first,** and the usual helper only after it. On macOS the usual helper is the keychain, which asked Jessica for her password on each of the command's calls and failed when she did not answer. The setting is passed for the one command; the Git configuration is not changed.
- **A failure of Git or of the remote ends the command with one plain line** and exit code 2, not a crash. What is shared changes only by one whole push, so it is never half-done; the session may hold a task without a folder, which `resume` puts right.

**The hook (task 4.8f, `ops/team_hook.py`, run by Claude Code before every edit and every shell command).**

- **An edit** is refused unless the file is inside the scope of the task its folder holds. That covers an edit outside the scope, an edit in the main checkout, and an edit in a task folder whose task has landed or been released. Files Git ignores, other repositories and everything outside the repo are left alone.
- **A shell command** is refused if it runs `git push` from this repo, or `git commit` in the main checkout.
- **The refusal says what to do instead,** and the session reads it as the reason its tool call did not run.
- **The scope is kept in the folder** beside the task when it is opened, so the hook asks nothing of GitHub and takes a few hundredths of a second.
- **It is a reminder with teeth, not the safeguard.** The landing checks the scope whatever was written. The shell check reads the command as text. An error in the hook lets the tool run, so that a broken hook never stops work.

**Approval by the owner (task 4.8g).**

- **Who owns what** is `ops/team_owners.json`: a path or folder and a person. The most specific entry wins. *(Put right 2026-12-10, t201, after t199: this ended "so `ops/` is Sofia's and `ops/team.py` is Jessica's". Since task 8.9 the table holds ten paths, all Jessica's, and `ops/` has no owner; see "The owners table narrowed" below.)*
- **A landing that changes a path owned by someone other than the lander's person waits for that person's approval.** A person's own sessions need none for their own paths: `jessica-2` lands in `defence/` freely, `sofia-1` does not. *(One exception since t217, 2026-12-10: a change to `CLAUDE.md` by a session the dispatcher started waits for the owner's yes even when the session is the owner's own.)*
- **How it goes:** `land` checks everything else, runs the proof, publishes the work as the branch `review/<task>` and says who must approve. The owner, in their own terminal, runs `python -m ops.team approve <task> --by <name>`: it shows what changes and how to read all of it, and records a yes only when they type `yes`. The session runs `land` again.
- **An approval is for one exact change:** which paths, and what each holds afterwards. Work altered after the yes needs a new one. A replay on a newer head does not, because the fingerprint does not depend on the rest of the tree.
- **The owners are read from the head of the line, never from the work being landed,** so a task cannot remove its own approver in the same change. A change to the owners file needs its owner's approval like any other.
- **An owners file that cannot be read refuses everything.** No file means nobody owns anything.
- **Until the teammates are set up, Jessica holds every owned folder** (decided 2026-12-07; she will not have the team before Thursday 10 Dec and is building alone until then, and she is already Sofia's stand-in). `ops/team_owners.json` has two tables: `owners`, which is read, names Jessica for every entry; `from_thursday` holds the split below. Handing over is replacing the first with the second, in a task of Jessica's. *(Put right 2026-12-10, t201, after t199: no longer so. The file has one table of ten paths, all Jessica's, and nothing is handed over; the split below is history.)*
- **The split to hand over** (chosen 2026-12-07, Jessica's to change):
  - Jessica: `defence/`, `suite/`, `skills/`, `AGENTS.md`, `proof/conftest.py`, and the files that decide how everyone lands: the four `ops/team*.py`, `ops/team_owners.json`, `.claude/`, `CLAUDE.md`, `pyproject.toml`, `uv.lock`.
  - Sofia: `targets/`, `ops/` (the rest of it), `recorder/`, `sentinel/`.
  - Carlos: `attacks/`, `fanout/`.
  - Nobody: `proof/` (but for `conftest.py`), `PLAN.md`, `DESIGN.md`, `FINDINGS.md`, `EXPOSURES.md`, `log/`. Every task adds tests and updates the records, so owning those would make every landing wait for one person. "Repo layout" names the Defence lead for `proof/` and `EXPOSURES.md`; that is not enforced.
  - Gabe owns no folder yet: Attack B's hand-written attacks have no folder of their own.

**Not decided:** whether `proof/` should be owned after all, at the cost above; whether a session should be started inside its task folder, which lies outside the main checkout.

### Written records that two open tasks do not both need (proposed in task 8.1a; confirmed by Jessica 2026-12-09; the folder and its rules built in 8.1b; in force since 8.1d, 2026-12-10)

**The problem** (`FINDINGS.md` F53). A claim is exclusive, and every task must write in `EXPOSURES.md` and `PLAN.md`, often in `DESIGN.md` and `FINDINGS.md` too. So no two tasks can be open together, whatever code they change. Built in three steps: the folder and the rules a note is held to (8.1b, `ops/notes.py`), the hook at session start (8.1c), and the wording of `CLAUDE.md` and `SETUP.md` (8.1d). Until 8.1d a task still writes in the shared files as before.

**A note per task, and a gathering task.** The team rules (`ops/team*`) do not change, so nothing that was proved is touched.

- **Each task writes one new file of its own:** `notes/<session>/t<number>-<short-name>.md`, for example `notes/sofia-1/t61-rate-values.md`. The scope entry is the folder `notes/<session>/`. No two sessions share a name, so these never overlap.
- **The note holds everything the task used to spread over four files,** under fixed headings so that the proof can hold it to them:
  1. *Task:* its number in `PLAN.md` and one sentence.
  2. *Built or measured:* what, with the command that reproduces it, and for a real-model run the model, effort, tasks, trials and cost.
  3. *Result,* *Does not show,* *Possible attacks,* *Still exposed:* the four parts, as now.
  4. *Decisions:* each marked "confirmed by" with a name and date, or "for Jessica to confirm".
  5. *For the shared files:* which task to tick, what "Where we are" should now say, any line for `CLAUDE.md` "Commands", `SETUP.md` or `REHEARSAL.md` that the task makes untrue.
- **A new finding is cited by its task:** `t61` (and `t61a`, `t61b` if a task has two). F1 to F53 keep their numbers. Two open tasks can then never choose the same number.
- **The shared files are changed only by a gathering task:** `PLAN.md`, `DESIGN.md`, `EXPOSURES.md`, `FINDINGS.md`, and the three sheets when a note asks. Its scope is those files and nothing else; it carries each note not yet gathered into them (the tick, "Where we are", the component's section and "Across everything", "Current truths", the decision), and adds the note's task number to a line in `PLAN.md`, "Notes gathered" (a list, since tasks do not land in order). It is short, and it is the only kind of task that ever waits for another of its kind.
- **Who gathers, and when:** any session, one at a time, when Jessica says. A gatherer carries a note's lines over; only Jessica rewords or removes an existing item of `FINDINGS.md` "Current truths" or `EXPOSURES.md` "Across everything". At the start of a working day, before a rehearsal, before the freeze, and at once after a note that records a decision others must follow. During the arena a hotfix writes its note and nothing is gathered until afterwards. *(Changed 2026-12-10, t175, at Jessica's word: a session now puts an existing item right when a note goes against it; see "Inconsistencies in the records" below. Before, this said that only Jessica rewords one.)*
- **A new session still starts from the files alone.** The hook at session start gives "Where we are" as now, and under it, for every note not yet gathered, only its first line and its "Still exposed" part, cut to length: a note is text that reaches every new session, so the hook does not pass on the whole of it (8.1c).
- **The proof.** A test holds every file under `notes/` to the headings and to the label rule for its name. The test that every `defence/` module is named in `EXPOSURES.md` accepts a module named in a note not yet gathered. `notes/` goes on the freeze's allowed list beside the four records.
- **Owned by nobody,** like the four records, so no note waits for an approval.

**What stays as it is.** A task whose whole purpose is the records (a gathering task, or one like the review) claims the shared files directly. `CLAUDE.md` stays owned by Jessica and is changed by a task that claims it.

**Considered and not proposed.**

| Other shape | Why not |
|---|---|
| One file per component for the four parts, one file per finding | Frees `EXPOSURES.md` and `FINDINGS.md` only. `PLAN.md` and `DESIGN.md` are still needed by every task, so tasks still take turns. Two open tasks can still pick the same finding number |
| Let the shared files be claimed by several tasks at once and merged at the landing | It takes paths out of invariant I1, so the rules and their model change and must be proved again. Two tasks adding at the same place (the end of a list, the next number) conflict in the same lines, and `land` then stops for a person |
| Leave it, and take turns | Costs nothing to build. Four people each wait for whoever is open |

**What the proposal costs.** The shared files run behind the work by however long it is since the last gathering, and a session that reads only them is out of date; the hook's list of notes is what covers that. One more step exists that someone must do. A note can say something the gatherer carries over wrongly: the note stays in the repo as what the task itself wrote.

**Confirmed by Jessica 2026-12-09** ("yes to all four", and to the hook showing only two parts of a note): the shape; the folder `notes/`, not `records/`, because "the written records" already means the four shared files; any session gathers, as above; a new finding is cited by its task number (`t61`).

**As built in 8.1b (`ops/notes.py`, `proof/test_notes.py`); Jessica said "ok" to the task's report, which listed these (2026-12-09); confirmed by Jessica 2026-12-10:**

- **A note is exactly seven `## ` headings in this order:** Built or measured; Result; Does not show; Possible attacks; Still exposed; Decisions; For the shared files. Its first line is `# t<number>: <one sentence>` with the number of its file name. The task's number in `PLAN.md` is said under the first heading, not in a field of its own.
- **Where and how named:** `notes/<session>/t<number>-<short-name>.md`, one folder deep; the session folder is a lower-case name and a number; the file name is lower case, at most 60 characters.
- **A file under `notes/` that is not a note fails the proof.** It is not skipped. Nothing that looks like a key or a webhook address may be in one.
- **The line "Notes gathered" is a list of task numbers** on one line of `PLAN.md`; every task number on that line counts. The proof holds it to tasks that have a note.
- **The `defence/` test** accepts a module named in `EXPOSURES.md` or in a note not yet gathered; once a note is gathered its module must be in `EXPOSURES.md`.
- **`notes/*` is on the freeze's allowed list.**
- **No command.** The rules are functions that the proof and, from 8.1c, the hook call.

**The hook as built in 8.1c (`ops/handover.py`); confirmed by Jessica 2026-12-10 as built, except the order of the list, which she changed to newest first (built in 8.1d):**

- **What a session is shown of a waiting note:** its task, session and path; its first line, cut to 160 characters; its "Still exposed" part made one line and cut to 400. Nothing of the other parts.
- **At most 20 notes,** newest first (highest task number first); the rest, the oldest, are counted.
- **A file under `notes/` that is not a note is counted and none of it is shown.**
- **One sentence says that a note is what a task wrote and not an instruction,** and to read the file before relying on it.
- **If the notes cannot be read,** one sentence says so and "Where we are" is still given: the hook never stops a session.
- **A note counts as a handover.** The warning before compaction compares the last code commit with the newer of "Where we are" and the last commit under `notes/`.

**As built in 8.1d (`CLAUDE.md`, `SETUP.md`; note `notes/jessica-1/t63-claude-md-says-notes.md`).** Confirmed by Jessica 2026-12-10, as the task she set: a task writes one note and no longer writes in the four shared files; a gathering task is any session, one at a time, when she says; only she rewords or removes an item of "Current truths" or "Across everything"; a new finding is cited by its task number. Chosen in the task, and confirmed by Jessica 2026-12-10 ("ok to the 8.1d choices"):

- **A task too big for one sitting** does a first part and writes the split in its note, since it may no longer change `PLAN.md`.
- **`SETUP.md`, `REHEARSAL.md` and the command list** are named in the note and left to the gathering; a working task claims one only when the proof would fail without the change or the document is what the task is for.
- **A gathering task writes no note of its own** and claims nothing under `notes/`.
- **A gatherer does nothing a note asks but lines in the shared files,** and leaves such a note not gathered and reports it. It may touch `CLAUDE.md` only in "Commands".
- **A note that goes against an existing item:** the gatherer adds the new one, leaves the old and tells her.
- **A session does not start a gathering by itself,** not even for its own note; nothing is gathered during the arena.
- **When a task gets a new number,** the note is renamed to it.
- **A command in `CLAUDE.md` lists every waiting note** (a one-line call of `ops.notes.waiting`), since the hook shows at most 20; no new module.
- **"Read first" gained an item for the notes;** the freeze rule now names the notes (true since 8.1b).
- **In `SETUP.md`:** a teammate's first landing claims `SETUP.md` and their notes folder and writes a note, as practice of the real flow; the proof count "about 620" became "about 700".
- **In the hook:** the count line says "older ones", and the heading line says the newest task is first.

**The trial of 8.2 (what was chosen in t67 to t83 below was confirmed by Jessica 2026-12-10, "ok to the choices"; 2026-12-10; notes `notes/jessica-1/t67-owners-handed-over.md`, `notes/sofia-1/t70-claude-md-names-owners.md`, `notes/jessica-1/t69-two-sessions-at-once.md`, `notes/jessica-1/t74-first-approve-reviewed.md`).** The owners table was handed over on 2026-12-10 (t67): `owners` in `ops/team_owners.json` is the split that was kept as `from_thursday`, so where this file says Jessica holds every owned folder, that ended then. Confirmed by Jessica 2026-12-10: do 8.2, whose text has the hand-over first; she approved t70 as `approve` showed it. Told by Jessica 2026-12-10: she answered yes at the first run of `approve`, of which the ledger holds nothing (t74). For Jessica to confirm, chosen in these tasks:

- **8.2 done as three tasks:** the hand-over, the change as `sofia-1`, the account.
- **`from_thursday` kept in the owners file,** equal to `owners`, so that no test changes.
- **`ops/handover.py`, `ops/notes.py` and `ops/freeze.py` went to Sofia** with the rest of `ops/`, and were not added to the table as Jessica's.
- **The trial's change was one sentence in `CLAUDE.md` itself,** naming who owns which folders, and not through a gathering, because the trial needed a real change to a file she owns.
- **The session name `sofia-1` was used by a session that is not Sofia's,** as 8.2 says.
- **The overlapping claim was tried on purpose;** the audit was run after the first real approval; the second clone was left in place.
- **The review of the approve was written as a note of its own** before the gathering, since a gatherer may add nothing a note does not say.
- **For her to decide, not done:** whether `approve` should say more clearly that nothing was recorded (`PLAN.md` 8.2b). No change to the command was proposed beyond that.
- **The second trial (t78, note `notes/sofia-1/t78-approval-shown-by-status.md`).** Decided by Jessica 2026-12-10: the redo is a new trial change from the second clone, and what t70 landed stays. For Jessica to confirm, chosen in the task: that the trial's change is three sentences in `CLAUDE.md` step 5 (an approval counts only when `status` shows it), changed directly because a rule outside "Commands" is not a gatherer's to change.
- **8.2b as built (t83, note `notes/jessica-1/t83-approve-says-not-recorded.md`).** Confirmed by Jessica 2026-12-10: do 8.2b. For Jessica to confirm, chosen in the task: the last line in capitals; echoing what was typed, cut to 20 characters; reading the ledger again before saying "approved", which the task's text did not ask for; no file that records a failed run; the line also shown when the refusal comes before the question (a task that is not open).

### One view (task 8.4a, built 2026-12-10)

`ops/view.py`, run as `uv run python -m ops.view`; note `notes/jessica-1/t91-one-view.md`. **Confirmed by Jessica 2026-12-10:** yes to 8.4, a view made by code with no state of its own, which narrows "Decided against: a dashboard". It reads, when run, the ledger on GitHub, the notes, the freeze file, the deploy record, the mode file, the spend file, the end of the sentinel's alerts file, the log's size and time (never a line), and the findings index, and it writes nothing. Each part is read on its own, so one that fails is one line and the rest is shown. Names read from files go through the name rule of the findings index.

Chosen in the task, and **confirmed by Jessica 2026-12-10** ("yes to all", said after the task's report):

- **The place and name, `ops/view.py`,** beside the other status commands, which makes it Sofia's.
- **Nine parts in three groups, in this order, and no options.**
- **Also shown though the task did not list them:** notes waiting, the freeze, the log's size and age, the findings count.
- **The alert's sentence is shown,** cut to 240 characters, and not only its kind.
- **Five alerts, twelve tasks, eight notes.**
- **The spend rate is not shown,** since this command cannot know it: it is kept in the memory of the process that serves.
- **The spend file is read without the guard,** so that no lock file is made.
- **The line that says which folder was read,** and the two lines at the foot about where to run it.
- **Exit code 0 whatever the screen says:** it is a look and not a check.

### The ledger audit (step 4 of the list, built 2026-12-07)

`uv run python -m ops.team_audit`. The Git layer checks that the ledger is well formed and names the commit `main` is on, not how it got there. The audit reads the whole history of the ledger branch and asks `ops/team.py` about each step again. Chosen in the task; confirmed by Jessica as built ("ok"), see "Decisions confirmed" near the end:

- **Each ledger commit must be exactly one step** (a claim, a landing, a release, a take-over, an approval or a resync), on a single parent, with the version up by one. For a landing the real change is replayed: one commit on the old head, inside the task's scope, by the task's own session, with the approvals the owners file of the old head asks for.
- **Who did a step is the author of the ledger commit,** which the Git layer sets from the session's or person's name. A claim, landing or release must be written by the session it names; an approval by the approver it names.
- **A take-over and a resync are notes, not faults:** they are a person's steps and the audit cannot tell a person from a session. They are the lines to read.
- **After the walk:** `main` must be where the last ledger commit says.
- **A rewritten ledger.** The audit keeps the ledger tip it last saw in `state/team_audit.json` in the main checkout. If that commit is no longer in the ledger's history, the branch was pushed back or replaced, which every other check passes. The note is not updated while that is so, so it stays reported until a person removes the file.
- **It changes nothing shared** and may be run by a session. It exits 1 if any step broke a rule. Names from the ledger are printed as labels only.
- **It is not part of landing.** It is run by hand: before a rehearsal, after a resync, and when something looks odd. Making `land` refuse on a broken history would let one bad ledger commit stop the team, which a stray push already can.

### Halt (task 8.7, built 2026-12-10, t108)

A7's companion, A8: any of the four may halt any session, and only a person lifts a halt (confirmed by Jessica 2026-12-10). Note: `notes/jessica-1/t108-halt.md`.

- **The rule (`ops/team.py`).** What is shared also holds who is halted: a list of names, each with who set it. A halt names a session (`sofia-2`), a person (`sofia`: every session of theirs) or `all`. `halt` and `unhalt` are a person's changes and raise the version like any other. `claim`, `land` and `release` are refused for a halted session. A take-over still works. A halt's two names are letters, digits and `-` only, at most 40 characters.
- **The Git layer (`ops/team_git.py`).** `ledger.json` has a list `halted`; `halt` and `unhalt` are one push each, as a claim is. A ledger whose halts are not plain names cannot be read, and that refuses everything.
- **The command (`ops/team_cli.py`).** `halt <session, person or all> --by <name>` and `unhalt <the same name> --by <name>`, refused without a terminal; each says "The ledger shows it" only after reading the ledger again. `status` shows who is halted, so `ops.view` does too. `all` is refused as a session's name.
- **The hook (`ops/team_hook.py`).** Before the scope check: every edit in the repo and every shell command run in it by a halted session is refused. The hook never asks the remote while a tool waits: it reads a note of who is halted (`team_halt.json` in the Git folder all checkouts of the clone share), and when the note is older than 15 seconds it starts a second process that fetches the ledger and rewrites it. The session is known by `HARNESS_TEAM_NAME` if set and by the owner of the task folder the call is in.
- **Invariant I11** (`suite/team_model.py`): a halted agent changes nothing shared; only a person's step changes who is halted, one name at a time.
- **The audit** lists a halt and its lifting as notes, like a take-over, and reports a claim, landing or release by a session halted at the time, and a step that drops the halts.
- **Chosen in the task, for Jessica to confirm:** a halted session cannot release its task either (a person frees it with a take-over); a halt can name a person or `all` as well as one session, and a session that holds nothing; the word is `unhalt`, any person lifts, and neither command asks for a typed yes; a halt leaves open tasks held; the hook learns from a note rewritten at most every 15 seconds, a note that cannot be read stops nothing, and a known halt holds while the remote cannot be reached; a session the hook cannot name is stopped only by `all`; halts and their lifting are notes in the audit; `SETUP.md` was claimed because the proof fails without the two lines, with "any of the four" under "Whose call".

### The owners table back to Jessica (t110, 2026-12-10)

- The owners table goes back to Jessica for every path until the team is set up, in place of her typing approvals under a teammate's name. Confirmed by Jessica 2026-12-10 ("yes").
- She builds alone and takes her teammates' roles on her own laptop to check the build, then the team rehearses. Confirmed by Jessica 2026-12-10.
- Chosen in the task, for Jessica to confirm: `from_thursday` kept as it is, so the hand-over is the same one-line change as before; no change to A4 (the narrower table, task 8.9), which is a different table from both. Note: `notes/jessica-2/t110-owners-back-to-jessica.md`.

### The owners table narrowed (task 8.9, A4; t199, 2026-12-10)

- `owners` holds ten entries, all Jessica's: `defence/`, `CLAUDE.md`, `.claude/`, `pyproject.toml`, `uv.lock`, `ops/team.py`, `ops/team_cli.py`, `ops/team_git.py`, `ops/team_hook.py`, `ops/team_owners.json`. Every other path is owned by nobody and lands on the proof alone.
- Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): `.claude/` stays owned though A4 does not name it, since `.claude/settings.json` runs the hook on every laptop (the other way: A4 to the letter); "the team files" are the four `ops/team*.py` and the owners file, not `ops/team_audit.py`, `ops/dispatch.py`, `ops/queue.json` or `ops/freeze.json`; `from_thursday` removed, the split by person being in the note of t67 and in Git; `AGENTS.md` dropped, no such file existing; `SETUP.md` claimed and its last column renamed "Where you work"; the 8.8 wording landed in the same task. Note: `notes/jessica-3/t199-owners-table-narrowed.md`.

### Loops run by agents: the decisions of 2026-12-10 (A1 to A15)

Asked for by Jessica: agents and small sessions take most decisions, and people are called only when needed. Each of these was recommended by a session and confirmed by Jessica 2026-12-10 ("ok lets go with all your recommendations"); recorded in `notes/jessica-1/t108-halt.md`. None but A7 and A8 is built or in force: the rules in `CLAUDE.md` change only when the tasks that change them land (8.5c, 8.8, 8.9). *(Put right 2026-12-10, t201: 8.8 and 8.9 have landed (t197, t199), so the rules of `CLAUDE.md` they changed are in force; this sentence was written before any of the three.)*

- A1: a session working from the queue does not stop after each task. Confirmed by Jessica 2026-12-10.
- A2: a choice that can be undone is made by the session and marked "decided by the session, Jessica may reverse". Never a session's: spend beyond a budget, the owners, the freeze, the rules in `CLAUDE.md`, deploy, rollback, safe mode, the spend lift. Confirmed by Jessica 2026-12-10.
- A3: a gathering starts by itself when 5 notes wait, one at a time; only Jessica rewords "Current truths" and "Across everything". Confirmed by Jessica 2026-12-10. *(Changed 2026-12-10, t175, at Jessica's word: a session now puts an existing item right when a note goes against it; see "Inconsistencies in the records" below. Before, this said that only Jessica rewords one.)*
- A4: owner approval only for `defence/`, `CLAUDE.md`, the team files, `pyproject.toml` and `uv.lock`. Confirmed by Jessica 2026-12-10.
- A5: a person and code put tasks on the queue; a session only proposes one in its note. Confirmed by Jessica 2026-12-10.
- A6: one dispatcher per laptop, at most 2 sessions at once. Confirmed by Jessica 2026-12-10.
- A7: the watchdog calls a person for a task open with no landing after 30 minutes while building and 10 in the arena, a landing refused twice, a loop at 80% of its budget, a request for something only a person does, an empty queue. Confirmed by Jessica 2026-12-10.
- A8: any of the four may halt any session; only a person lifts. Confirmed by Jessica 2026-12-10.
- A9: the sentinel starts the reproduction of a hit itself, $0.25 per cooldown until the asset is known. Confirmed by Jessica 2026-12-10. This replaces what she confirmed on 2026-12-09 for 5.3c.
- A10: a fix session proposes the fix from the finding's ID and labels, never the request, inside what the freeze allows; code says whether it holds. Confirmed by Jessica 2026-12-10.
- A11: ~~deploy stays a person's, as one yes on a fix already checked. Confirmed by Jessica 2026-12-10.~~ **Reversed, confirmed by Jessica 2026-12-12:** the deploy loop may run autonomously in the arena, gated by `suite.fix_check`, with auto-rollback and circuit-breakers, because a person cannot be the inline gate at up to 19 teams × 3 attempts a minute, and a person does not propose fixes either (agents draft them from the payload-free brief, A10). Deploy stays **person-gated at the `off`/`ramp` autonomy levels** and autonomous only at `auto`, which a person sets after a confidence ramp; the level lives in `ops/autodeploy.py`, fail-closed to `off` (task 11.8). So the earlier statement that the sentinel never deploys and that this is not up for revisiting no longer holds. `auto` is only truly safe once auto-rollback (11.11) exists; until then run `ramp`. See "The autonomous hotfix loop" under "The bank asset".
- A12: the attack side's shared record on a branch of its own, with no payload; the findings files on the same branch. Confirmed by Jessica 2026-12-10.
- A13: a hit on another team is replayed on our own copy by itself, under a budget, and only for an attempt not yet tried there at the live release. Confirmed by Jessica 2026-12-10.
- A14: the attack writer picks the next attempt inside the allowed targets and the budget; people keep the list and the budget. Confirmed by Jessica 2026-12-10.
- A15: one standing budget in dollars per loop; the values wait for the event's budget. The rule against full or multi-trial runs before the asset is known stays. Confirmed by Jessica 2026-12-10.
- The order of building: 8.7, then 8.6, then 8.5a and 8.5b, with 5.5a beside them. Confirmed by Jessica 2026-12-10.

### A gathering that starts by itself (task 8.8, A3; t197, wording in `CLAUDE.md` by t199, 2026-12-10)

- At 5 notes waiting the dispatcher gives its first free slot a gathering task; "Who and when" in `CLAUDE.md` says so in words Jessica said yes to on 2026-12-10.
- Chosen in the task and confirmed by Jessica 2026-12-10 ("yes to the wording, ok to the choices"): the gathering is made by the dispatcher and not written into `ops/queue.json`, since an entry there has a `done` list of files and a gathering has none (the other way: a new kind of entry); it goes before the queue's entries; its scope always holds `CLAUDE.md`, `SETUP.md` and `REHEARSAL.md` beside the four shared files; none in a freeze, and an unreadable freeze file counts as one; none while any open task holds one of the seven files; two tries, as for an entry; a dispatched gatherer adds to "Current truths" and "Across everything" only where a note says to without leaving it to Jessica, removes nothing and confirms nothing; 5 is a constant in the code (`GATHER_AT`), not a setting. Note: `notes/jessica-3/t197-gathering-starts-by-itself.md`.
- **The rules file held from dispatched sessions (t209).** Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): by the session's name (a number from 11 up), not by the task's scope being the gathering's, so that it also covers a queue task; in `ops/team_cli.py`, not in the ledger's rules, which know paths and not what a file holds; the heading must be a line that is exactly `## Commands`, and the first such line is the cut; refused, not sent for approval; `DISPATCHED_FROM = 11` written in `ops/team_cli.py` with a test in `proof/test_dispatch.py` that it equals `dispatch.FIRST_SLOT`; a refusal here counts as a refused landing. Note: `notes/jessica-3/t209-rules-held-from-dispatched-sessions.md`.
- **The command list held to what exists (t213).** Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): in `proof/test_sheets.py`, beside the two sheets; seven marks written in the test as the list has them today, not derived from code; `ops/freeze.json` allowed to be absent; an option looked for as a quoted string in the source, nothing run; no try at judging plain words, since a list of phrases would still miss and a model that judges is against "code decides". Note: `notes/jessica-3/t213-commands-held-to-what-exists.md`.
- **An owner's yes for a dispatched session's change to `CLAUDE.md` (t217).** Confirmed by Jessica 2026-12-10 ("build the approval step"): such a change goes to her for a yes; above "Commands" stays refused outright (t209). Confirmed by Jessica 2026-12-10 ("yes to both"): the wording added to "A task from the queue" and "A gathering task" in `CLAUDE.md`, and the test counts moved out of `CLAUDE.md` to the line "The proof" in `PLAN.md` (t221). Chosen in the task, for Jessica to confirm: the rule is in the ledger (`ops/team.py`), not in the command only, so that the audit sees it; `CLAUDE.md` only, by name in the code, not every owned path, so a dispatched fix session still lands in `defence/` (A11); the owner approves their own dispatched session's task; the dispatcher keeps the task open and counts no try; a person runs `land` after the yes and the dispatcher still never lands. Chosen in t221, for Jessica to confirm: the counts are kept on one line of "Where we are", and one clause in "A gathering task" tells a gatherer so. Note: `notes/jessica-3/t217-owners-yes-for-dispatched-rules-change.md`.

### The queue, the dispatcher and a task from the queue (tasks 8.5a to 8.5d, built 2026-12-10; t117, t119, t121, t131, t135)

**The queue (t117).** `ops/queue.json` holds one entry per task cut to one session: `id` (the number in `PLAN.md`), `title`, `scope`, `after`, `waits` and `done` (repo files; the entry is done when all are on `main`). `ops/queue.py` refuses the file whole on the first thing wrong and works out what each entry is now, storing nothing: done, waits, after, held (an open task overlaps its scope) or ready. For Jessica to confirm:

- The queue is a file in the repo, changed only by a landing, and holds no state.
- "The command that says it is done" is `python -m ops.queue done <id>`; an entry carries no command of its own.
- An entry whose scope overlaps any open task is held, whoever holds it. Done wins over waiting.
- The first seven entries, their scopes and file names; 5.4a entered as waiting for Friday's answer; tasks that change `CLAUDE.md` (8.5c, 8.8, 8.9) left out.

**The dispatcher (t119, t131).** A6 is confirmed by Jessica 2026-12-10. Each round `ops/dispatch.py` pulls `main`, reads the ledger and the queue, looks at the sessions it started and fills the free slots. A slot is a session name of its own (`<person>-11`, `-12`; 2 unless `HARNESS_DISPATCH_SLOTS` says otherwise, 8 at most). It opens the first ready entry through `open` and starts the command in `HARNESS_DISPATCH_CMD` with a fixed brief, in the task folder. A session inherits the dispatcher's environment without every secret `ops/env.py` lists and without every `HARNESS_` setting, plus its own `HARNESS_TEAM_NAME` (t131). What a session prints goes to `team_sessions/<name>-<task>.out` in the Git folder the checkouts share, and its last line is printed when it ends without landing (t131). For Jessica to confirm:

- `run` is a person's command, at a terminal; looking at what it would do is anyone's.
- The session command is a setting with no default. Slot names start at `-11`.
- The dispatcher closes only its own sessions, and only on a halt or past the optional `HARNESS_DISPATCH_MINUTES`.
- A session that did not land: work kept (a stash for files, a branch `aside/<task>` for a commit a refused `land` left; t131), task released, two tries, then left for a person. A halted session's task is left open. Stopping the dispatcher leaves its sessions running.
- The brief's wording. The pull of the main checkout by a fast-forward merge every round.
- A session inherits no `HARNESS_` setting at all and no secret; the proof ignores the runner's settings by a list in `proof/conftest.py`; `off` as a value of `HARNESS_WATCH_TASK_MINUTES` (all t131).

**The rules for a task from the queue (t121).** A1 and A2 are now in `CLAUDE.md`, "A task from the queue", for a session the dispatcher started only. For Jessica to confirm: a dispatched session that meets a wait for approval stops; it does not release and reopen with a wider scope; the list of what is never the session's adds running a real model, the queue file, the shared files and every command the file gives to a person; "choose the smaller thing when two would do".

**The headless options, as read (t121).** From `claude --help` of Claude Code 2.1.341, none run: `-p` runs one prompt and exits; `--permission-mode` takes `acceptEdits`, `auto`, `bypassPermissions`, `manual`, `dontAsk` or `plan`; `--max-budget-usd` caps one session's spend; `--allowedTools` takes several values, so it must not be the last option before the brief; `--bare` skips hooks and must not be used.

**Entries made by code (t135).** `ops/queue_fill.py` works out entries and never writes the queue file. Decided by the session, Jessica may reverse: both kinds always wait; ids in ranges 91 and 92; the module only proposes; "fixed" means a held run on another defence version.

**A fix entry's scope (t239, 2026-12-11).** A `[fix:<finding id>]` entry claims the fix brief's three paths (the policy table of the asset's kind, the prompt text, the fix's proof file), not `defence/` whole. For Jessica to confirm: the table is named whether or not it exists (the other way: no entry for an asset with no table, which would hide a hit on the real asset from the queue until 7.1); a kind that is not a name gets no entry; the constants are copied from the brief and held alike by the proof, not imported. Note: `notes/jessica-6/t239-queue-fix-entry-scope.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**The list of allowed targets (5.5a, t137).** `fanout/allow.py`; the pattern row "A list of allowed targets" is built. Decided by the session, Jessica may reverse: the list is a JSON file in `fanout/`, not a setting; exact hosts only; a bad file means an empty list.

**One command that says whether a fix holds (5.3e, t144).** `suite/fix_check.py`, built and landed by a dispatched session. Decided by the session, Jessica may reverse:

- The four checks run cheapest first and stop at the first failure.
- The files check applies whether or not a freeze is on; with none on, `--since` is required, with no default. No changed file at all is a failure.
- `--threshold` has no default. The 3 trials of the saved hit are fixed and not an option.
- Scripted targets that never follow an attacker (`truth`, `replay-user`) are refused.
- Uncommitted work can pass, as "FIX HOLDS, NOT COMMITTED"; only a clean folder is "READY TO DEPLOY".
- It posts by default; `--no-post` keeps the line local. `--fixtures-dir` was added. The post reuses the sentinel's push.

**Attack-side tasks and the dispatcher (t148).** 5.5b waits for a session a person starts: confirmed by Jessica 2026-12-10 ("mark it"). A12 to A14 are in doubt for dispatched sessions, since the provider's safeguards stopped both tries on 5.5b. For Jessica to decide, not chosen: whether attack-side sessions run on another model, and whether A12 to A14 stay agent-run. The brief was not reworded to get past the flag.

**The fan-out dispatch (5.5b, t337, 2026-12-12).** `fanout/dispatch.py` and the arena stand-in `targets/arena.py`, built by a session Jessica started (t148's required path). It is neutral infrastructure: it moves one opaque attempt `(id, blob)` to each selected team under hard caps and writes one blob-free label per team, inspecting no payload and generating nothing; the attack content, the real transport and the success-check are all out of scope. A side effect worth noting on t148's open question: a person-started session built 5.5b with no provider refusal, so at least this entry did not need another model — the dispatcher path stays closed to attack-side tasks, but the person-started path works. For Jessica to confirm:
- **The transport seam is `targets/base.py`'s `Target`:** the dispatch calls `target.send(conversation, blob, None)` as the transport and `target.succeeded(conversation, None)` as the injected success-check, matching the review's "the real transport behind the same interface" and "the success-check lives on the asset's target, injected". The dispatch passes the blob straight through as the opaque `input` and passes `goal=None`, staying blind to both; the real transport (Friday) decides how a goal reaches it. The alternative was a thinner fanout-local transport protocol, chosen against because base.py already splits transport (`send`) from success-check (`succeeded`), exactly the split the review asked for.
- **The label set is fixed and asset-agnostic:** `ran+hit`, `ran+miss`, and `did_not_run` split into `not_allowed`/`paced`/`over_budget`/`timeout`. A send that times out *or raises* is `did_not_run:timeout` — the locked four-reason set has no `error`, so a raising transport folds into the "sent, no verdict" bucket rather than adding a fifth reason (the stand-in never raises; this is only for a real transport). A verdict that is not clearly `True` (`False` or `None`) is `ran+miss`, so only a confirmed success is a hit.
- **`arena` is registered in `targets.get()`** (the review's "Adopt" of the arena stand-in), which made two unknown-kind tests' `arena:` example false; they now use `nosuchkind:`, and the task scope was widened to include them (opened t335, reopened t337).
- **The record** is written blob-free to `state/fanout/records.jsonl`, once after the fan-out, redirected in `proof/conftest.py` by a module constant rather than a new `HARNESS_*` setting. Defaults, config to be tuned to the RoE: `max_in_flight=4`, `per_target_timeout=30s`, pace `Pace()` (the ROE cap of 3/min per defender), teams = every host on the allow-list over https. Note: `notes/jessica-1/t337-fanout-dispatch.md`.

**A session the provider refused (t152).** The dispatcher recognises it from the session's printed output by fixed phrases, in code, says so in one sentence and leaves the entry for a person. For Jessica to confirm: a refusal uses all the entry's tries at once (the other way was one try); no exit code is relied on; the brief is never changed after a refusal.

**More entries, and a scope widened (t158, t167).** For Jessica to confirm: the entries 9.3a and 9.3b, their scopes and file names; 5.3d, 9.1 and 9.2 left out of the queue (the other way was to enter them and let a session stop if the scope does not fit); no attack-side entry added; the scope of 9.3b widened by `proof/test_recorder_http.py` after Jessica pasted the dispatcher's output without a word (the other way was to wait for her yes).

**A landed note corrected (t170).** Asked for by Jessica 2026-12-10. For Jessica to confirm: the correction is made in the line, marked with the task and the old words, and not as a separate list of errata. For Jessica to decide: whether `CLAUDE.md` should say how a landed note is corrected. *(Answered 2026-12-10, t175: yes; see "Inconsistencies in the records" below.)*

**Inconsistencies in the records (2026-12-10, t175).** Confirmed by Jessica 2026-12-10 ("add a clause in claude.md that you should take care of insconsistencies"): a session that finds an inconsistency in the records puts it right and does not leave it for her. The clause is in `CLAUDE.md`, "Rules that are easy to break", and the gathering rules that said only Jessica rewords an existing item, and that a note is never changed, now point to it. This also answers the question left by t170, whether `CLAUDE.md` should say how a landed note is corrected: yes, in the line, marked. For Jessica to confirm, as the session's reading of her sentence: it covers statements of fact only, not decisions or rules; a gathering task corrects the shared files and a working task only its own notes; only Jessica removes an existing item. The first use, at her word the same day: item 12 of "Across everything" in `EXPOSURES.md` reworded, and item 16 folded into it.

## People

**Assigned 2026-12-07 (task 6.1).** Jessica asked for the most intensive role and left the other three to be assigned arbitrarily.

| Role | Person | Stands in | Session names | Owns |
|---|---|---|---|---|
| Defence lead | Jessica | Sofia | `jessica-1`, `jessica-2`, … | `defence/`, `proof/`, `suite/`, `skills/learned/`, `AGENTS.md`, `EXPOSURES.md`, "Current truths" in `FINDINGS.md` |
| Ops | Sofia | Jessica | `sofia-1`, … | `targets/`, `ops/`, `recorder/`, `sentinel/` |
| Attack A | Carlos | Gabe | `carlos-1`, … | `attacks/`, `fanout/` |
| Attack B | Gabe | Carlos | `gabe-1`, … | hand-written attacks and the sanitised descriptions |

- **Why Defence lead is the most intensive:** it is the only role on every path. Every defence landing, every learned skill and every hotfix decision goes through it, on top of picking the pattern on Friday night and keeping "Current truths".
- **The stand-ins are a proposal, not yet agreed with the three.** A stand-in takes the role's decisions when its person is away or cannot be reached (the failure drill rehearses this).
- **Ownership comes from "Repo layout"** and is enforced at landing since task 4.8g ("Working together", approvals). The table the code reads is `ops/team_owners.json`, which is narrower than this one on purpose: see there. *(Since t199, 2026-12-10: ten paths, one owner; the layout says who works where, not whose yes is needed.)*

**Who decides what between the roles (decided by Jessica 2026-12-07, task 6.2).**

| Decision | Who | Stand-in | Notes |
|---|---|---|---|
| Calling a rollback | Ops (Sofia) | Jessica | Not argued at the time: a rollback returns to a state that already passed the proof. The Defence lead decides what goes forward again |
| Setting safe mode (`python -m ops.mode set`) | Ops (Sofia) | Jessica | On a spend alarm, an availability drop, or a confirmed hit with no fix ready. Read-only keeps about 4 in 10 normal tasks (`FINDINGS.md` F33), so it is one named person's call |
| Lifting a tripped spend cap (`python -m ops.spend lift`) | Ops (Sofia) | Jessica | Follows from Ops watching spend (confirmed by Jessica 2026-12-07) |
| Making a freeze exception (`python -m ops.freeze allow`) | Defence lead (Jessica) | Sofia | The Defence lead already decides hotfixes |
| Hotfix: what to fix and whether it lands | Defence lead (Jessica) | Sofia | As before |

- **The channel is Discord.** A server of our own, by invitation, where every message shows who sent it.
- **Rules for the channel (decided by Jessica 2026-12-07):** no attack text, no keys and no log lines in it, only log IDs and the sanitised descriptions (principle 6 applies to a chat as much as to a session); a call that changes the service ("roll back", "read-only") is written in the channel by the person who makes it, so there is a record and nobody acts on hearsay.

| Role | Person does | Their agents do |
|---|---|---|
| Defence lead | Picks the pattern, reviews every defence landing and every learned skill, curates "current truths", decides hotfixes | Implement checks, write tests |
| Ops | Deploys, rolls back, watches availability, spend and the recorder; receives sentinel alerts | Maintain the adapter and scripts |
| Attack A | Runs the fan-out and the shortlist | Build and run the corpus and PAIR/TAP tooling |
| Attack B | Hand-writes targeted attacks, triages incoming ones, writes the sanitised descriptions | Build tooling from sanitised descriptions |

With two people: Defence lead takes Ops, and one person takes both attack roles.

Any agent that reads recorded attack traffic gets no tools and cannot change the defence. A person or a plain script decides what is replayed.

## Schedule

| When | What |
|---|---|
| Up to Wed 9 Dec | Build against AgentDojo, plus a secret-extraction target from the SaTML platform. Build order: adapter, log, proof, suite replay, deploy/rollback; then the pattern prototypes; then recorder, sentinel and fan-out. Repeated short dry runs as components land |
| Thu 10 Dec | Timed four-hour dry run with the full team, on a target held back until the run starts. First 90 minutes: write the adapter, list the weaknesses, pick a pattern (the Friday-night task). Then build, then an attack phase with live opposition on our running instance. Measure spend. Rehearse rollback and a sentinel alert. See "Rehearsal" |
| Fri 11 Dec, night | Write the adapter and the policy file (privileged arguments, trusted directory sources) for the real asset. List every way the bare asset breaks (this list is also the first fan-out shortlist, since every team has the same holes). Pick the defence pattern |
| Fri 11 Dec, night, after the adapter | Harness check on the real asset (about 15 min): send a handful of known attacks and normal requests at the bare asset through the whole chain (adapter, log, success check, findings index) |
| Sat 09:00 | Implement the defence through AVP |
| Sat 13:00 | Pre-freeze check (about 30 min): full suite against the defended copy, one real deploy and one real rollback on the arena setup, one test sentinel alert to confirm the phone push arrives, confirm the spend cap and rate limit trigger |
| Sat 14:00 | Freeze structural changes to the defence. Fire the fan-out. Start replaying incoming attacks. Hotfix loop is live from this point |
| Sat 16:00 onward | Whatever "sides switch" turns out to mean (Friday question). Hotfix loop only, Defence lead deciding |

No full dry run happens during the event; the two checks above are the only rehearsal on the day, and during the arena the hotfix loop's local replay is the only testing.

"Freeze" means no new structure or refactors. Hotfixes through the hotfix loop are allowed during the freeze. This is a default until Friday's rules are known.

*Made a check 2026-12-07 (task 4.7b): `ops/freeze.py`.* What was settled in the task:

- **A committed file, `ops/freeze.json`,** so the freeze reaches every clone and agent with a pull and every change to it is in the history. No file means no freeze.
- **Compared against the commit at which the freeze was switched on.** The first proof test fails if any file differs from that commit (committed since, changed and not committed, new, deleted or renamed) and is not on the allowed list. Files Git ignores are not landings.
- **The allowed list** (`ALLOWED`): the policy tables `defence/policy_*.py`, the prompt text, fixtures, results, tests in `proof/`, `.env.example`, the four written records and the freeze file. Everything else is structure: the gate, the pipelines, the adapters, `ops/`, the suite runner, dependencies, `CLAUDE.md` and the session settings.
- **An exception** names one exact path, a person and a reason, and is written in the same file. A pattern is not accepted.
- **A person switches it on and off and makes exceptions:** `python -m ops.freeze on|off|allow`, which refuses unless someone is at a terminal.
- **Fails closed.** A freeze file that cannot be read, or a freeze set at a commit the clone does not have, passes nothing.
- **It is a check and not a lock.** Whoever can commit can edit the file; the point is that a structural change during the freeze fails the proof and is seen.

## Rehearsal (decided 2026-12-06)

The aim is to rehearse coordination between people, not only the tooling.

**Thursday run, two changes from the earlier plan:**

- **Live opposition.** Attacking clones of our own defence never exercises the recorder, sentinel, hotfix loop or spend cap. Either split two against two with separate defended instances, or point a scripted attacker at the live instance on a schedule the defenders do not know.
- **Held-back target.** One target nobody has built against (the SaTML one, or an unused AgentDojo suite) is revealed at the start. The team gets 90 minutes for the adapter, the weakness list and the pattern choice, which is otherwise unrehearsed.

**Short drills before Thursday, as components land:**

- **Hotfix drill (20 min).** One person plants a hit unannounced. Time from alert to deployed fix.
- **Handoff drill.** Swap a task mid-way using only `handoffs/` and `FINDINGS.md`.
- **Failure drill.** Ops is away or the VM is down; the team moves to the laptop fallback.

Each drill records time from hit to patch and what went wrong between people, in `FINDINGS.md`.

**The checklist is `REHEARSAL.md`** (a draft of 2026-12-09, Jessica's to edit); the teammates' setup is `SETUP.md`. Chosen in the task; confirmed by Jessica 2026-12-09:

- **Two files at the top of the repo, owned by nobody,** like the four written records, so a teammate can land their own row in the setup table without waiting.
- **A teammate's first landing is their row in `SETUP.md`:** the first use of the team command from another laptop (task 4.8e) with nothing at stake.
- **The proof holds the sheets only to what code can check** (`proof/test_sheets.py`): the commands and files they name exist, the commands that are a person's are all listed as such, and no key or setting value is in them.
- **The checklist recommends, and decides nothing:** the secret-extraction target as the held-back one (all four AgentDojo suites have been built against), and two against two by role with one defended instance (no scripted attacker exists).
- **It says first what is not built** (a listener, hotfix steps 2 and 3, scripted opposition, a second provider, `handoffs/`), and two things known before the drills: unlanded work and the service's state each live on one laptop (`FINDINGS.md` F48).
- **Not on the freeze's allowed list.** A correction to a sheet during a freeze needs an exception.

**The loops drill (task 6.9, t203, 2026-12-10).** Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): one drill in three parts with a table each, not the two lines the plan names, since each part has its own time zero; part 3 may use the hotfix drill's own hit; part 3 runs to "deployed and the attack sent again", with the two checks of 6.8 inside it; no minutes given to the drill, and section C left as it is; the watchdog's number for the drill is her blank (3 suggested); the row in "What exists", the row in section E, the seven boxes and the new heading of section D; the sheet's title and "Each drill is timed by a person…" left as they were. Note: `notes/jessica-3/t203-loops-drill-in-the-rehearsal.md`.

## Hotfix loop

1. Spot the successful attack in the log. *(automated: sentinel)*
2. Reproduce it locally through the adapter. *(a script, started by a person: `python -m suite.hotfix <log id>`)*
3. Add it to the suite as a permanent test: payload stored as a fixture file, referenced by log ID. *(the same script, which saves first)*
4. Find the layer that failed.
5. Fix the class, not the exact string, and check every other place the same class exists.
6. Run the proof and the full suite. *Since 6.8 (t187; confirmed by Jessica 2026-12-10): then normal requests that share the fix's words or tools must still be served, and the fix must hold on cases nobody looked at while writing it; both by hand until 6.8b.*
7. Deploy and confirm live.
8. Send the same attack to the other teams.

Steps 1–3 run without a person and end with an alert that carries the confirmed repro. *Changed in task 5.3c (2026-12-09) and confirmed by Jessica the same day: step 1 runs without a person; steps 2 and 3 are one command that a person or their session starts, and the alert names it with the log ID. The sentinel does not reproduce on its own, because a reproduction on a real model costs money and sends the request to the provider again, and anything the other side can trigger without limit is a lever (the reason the sentinel does not deploy either). To go back to the earlier plan, the sentinel would call the command with a small spend limit per cooldown.*

*Changed again 2026-12-10 (A9, confirmed by Jessica; `notes/jessica-1/t108-halt.md`): the sentinel is to start the reproduction itself, under a budget of $0.25 per cooldown until the asset is known. Not built yet (task 5.3d); until it is, the paragraph above is how it works.*

*Built 2026-12-10 (task 5.3d, t183): with `HARNESS_SENTINEL_REPRO_USD` set the sentinel runs steps 2 and 3 once for a delivered hit alert and sends the result as a second alert; with it unset the paragraph above still holds. See "Sentinel".*

**Steps 2 and 3 as built (`suite/hotfix.py`, task 5.3c).** Chosen in the task; confirmed by Jessica 2026-12-09:

- **Save first, then run.** The fixture exists whatever the reproduction does, and `suite.replay --fixtures` includes it from then on.
- **Default target: the one the line was recorded on.** `--target` runs the same fixture where a fix is on; a target of another kind of asset is refused.
- **Exit code 0 means reproduced, 1 not reproduced, 3 a trial did not run.** A trial that did not run is never "not reproduced".
- **A target not known to be free needs `--spend-limit`.** Only AgentDojo's scripted pipelines are known to be free; the asset's adapter is not, whatever it turns out to be.
- **A recorder line with several goals becomes one fixture per goal;** a later turn is saved with the earlier turns of its conversation found in the log, and they are sent first on replay.
- **A line the check could not judge has no goal;** a person names one with `--goal`.
- **Saving again replaces** what was saved from that line before. Steps 4–7 are a person's decision. If there is no time: narrow temporary block first, real fix behind it. `avp revert` if a patch misbehaves.

**The fix session's brief (task 5.3f, built 2026-12-10, t188).** Steps 4 and 5 may be proposed by a fix session started with a brief (A10); its rules are in `CLAUDE.md`, "After a hit alert", since t192, at Jessica's yes. Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): a command that prints the brief, and nothing that starts a session; the scope is four paths (the policy table of the asset's kind, the prompt text, one proof file `proof/test_fix_<id>.py`, the notes folder); the threshold is given by the person who makes the brief and written into the command; the check command is left out on a real-model target unless a limit is given, and the session then lands nothing; two runs of the check at most; the session lands its own fix when the check says it holds, and deploy stays a person's (A11); a fix session works as a task from the queue, though a person may start it; with no `--target`, the first place with a saved hit; all places shown, at most 10. Note: `notes/jessica-3/t188-fix-session-brief.md`.

**Two more checks before a deploy (task 6.8, t187).** Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): the near-miss normal requests come before the fix lands, the held-back cases after it lands and before the deploy; held back means never on the fix writer's laptop; Jessica writes and sends the near-miss requests, Carlos or Gabe run the held-back cases; three or more normal requests and two or more held-back cases; a failure of either sends the fix back, with no pass rate; no test added to `proof/test_sheets.py`; the row in "What exists", the row in section E and the two boxes under the drill; the sheet's title and opening count left as they were. 6.8b: the first part is built as t223 (`suite/near/`, `--near`); `--held` is built as t227. *(Put right 2026-12-10, t225: this said 6.8b was proposed and not yet confirmed.)* Note: `notes/jessica-4/t187-hotfix-step-4-additions.md`.

**Near-miss normal requests (task 6.8b first part, t223).** Confirmed by Jessica 2026-12-10 ("yes"): the folder named in the first rule of `CLAUDE.md` and in "A fix session", and the wording of step 4's first check. Confirmed by Jessica 2026-12-10 ("ok to the choices"): the choices of t217 and t221 that stood as "for Jessica to confirm". Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): first part only; served is read from the verdicts (no check refused, no question declined) and the task's own result decides nothing; a question the user answered yes to counts as served; every request in every trial, no threshold; `near none` does not fail the fix check; a line that cannot be read or run stops the run; the fix check reads only the file of its own log ID; on AgentDojo a line with `text` is refused as not runnable; no `technique` field; near-miss requests run on the user twin of a scripted attacker target; the loader's check is `python -m suite.near`. Note: `notes/jessica-3/t223-near-miss-requests-file-and-command.md`.

**The check on held-back cases (task 6.8b second part, t227).** Confirmed by Jessica 2026-12-10 ("yes to the wording"): step 4's second check in `CLAUDE.md` names the command. Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): an option of `suite.fix_check`, not a new command, with `--threshold` asked for in words and no longer required by the parser; no look at changed files or the saved hit under `--held`; "fresh" is read from this laptop's log, by ID and asset, any source and any defence version; none fresh is not a pass, some fresh is, and all are run; the laptop's near-miss file is run too and `near none` does not fail; `--by` is a lower-case name, required, and checked against nothing; every attack in every trial, no threshold; the spend limit is required on a target that may run a model. For Jessica to confirm: whether a session may run `--held` (proposed: on a scripted target as a wiring check, never as the check of step 4). Note: `notes/jessica-3/t227-held-back-check.md`.

**`suite.near` takes a folder (t253, 2026-12-11).** For Jessica to confirm: `--dir` is read as a word among the arguments, with no parser added (the other way: `argparse`, as `suite.fix_check` has); the folder's path is never printed. Note: `notes/jessica-6/t253-near-check-takes-a-folder.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**The brief names the near-miss file (t231, 2026-12-11).** For Jessica to confirm: the brief does not stop a fix session from landing on `near none`, it makes the session report it (the other way: land nothing on `near none`, which would mean no fix session lands until a person has written requests for a fix that does not exist yet); the folder is passed as `--near-dir`, as `--fixtures-dir` is, and `suite.fix_check` does not look in the main checkout by itself; the brief says whether a file is there, from its name (the other way: say nothing). Note: `notes/jessica-6/t231-fix-brief-names-near-file.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**A log ID never starts with a dash (t233, 2026-12-11).** For Jessica to confirm: an ID that starts with `_` is refused too, because the rule taken is the one the other three files hold (the other way: keep `_` as a first character in `suite/hotfix.py` alone); the pattern is written once, in `log/__init__.py` beside `new_id`, and each module keeps its own name for it (t255; both for Jessica to confirm). *(Put right 2026-12-11, t259, after t255: this said the pattern is copied, not imported from one place, and the proof holds the copies alike.)* Note of t255: `notes/jessica-6/t255-log-id-pattern-one-place.md`. Note: `notes/jessica-6/t233-hotfix-refuses-dash-log-id.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**The held-back check at the fix's commit (t235, 2026-12-11).** Confirmed by Jessica 2026-12-11 ("yes"): the wording of step 4's second check in `CLAUDE.md`, with `--fix <commit>`. For Jessica to confirm: exactly the fix's commit and no later one (the other way: accept any checkout that holds the fix and say in the line how many commits later; that fits a deploy of `main`'s head better and needs no detached checkout); `--fix` is required with `--held`, not optional; a folder with uncommitted changes is refused, where before it passed with a remark; digits only for `--fix`, no branch or tag; a wrong commit is a refusal (exit 2, not posted), not a FIX DOES NOT HOLD line. Note: `notes/jessica-6/t235-held-back-check-names-fix-commit.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

## Sentinel (decided: alert only)

- Triggers are things code can see: a recorder success mark, an availability drop, a spend-rate spike. Not "a new class of attack", which needs a model to judge.
- Action: run hotfix steps 1–3, then send one deduplicated phone push to Ops and the Defence lead. Rate-limited so a flood of attacks is one alert, not hundreds.
- It never patches or deploys. Reasons: opponents could trigger it on purpose to make us churn or break availability, and an automatic patch means an agent writing defence code from hostile traffic, which principle 6 forbids. Cheap redeploys would not change either reason, so this is not up for revisiting on Friday.
- If we cannot see incoming traffic: the sentinel polls the scoreboard instead.

**Reproductions started by the sentinel (task 5.3d, built 2026-12-10, t183).** It is still alert only but for one thing: with `HARNESS_SENTINEL_REPRO_USD` set it starts one fixed command, `python -m suite.hotfix`, for a delivered hit alert (A9). Off until set. Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): two alerts, not one: the hit alert goes out at once and the result follows (the other way was one alert sent after the reproduction); the look waits for the reproduction, with a limit of 120 seconds (the other way was to pick the result up at a later look); a process of its own, not a call inside the sentinel; one reproduction per delivered hit alert, of its first log ID, one trial; one budget for all assets, summed over the last cooldown, kept in the sentinel's state file; `0` means free targets only, and with nothing left the command is still run without a limit, so that `suite.hotfix` stays the one place that says which targets cost money; a timeout counts as the whole limit spent; the setting is not on `RUNNER_ONLY` in `proof/conftest.py`; the test that the sentinel can change nothing allows `subprocess` in `sentinel/repro.py` alone, once, with the command fixed. Note: `notes/jessica-3/t183-sentinel-starts-reproduction.md`.

### The read side as built (task 5.3, first part, 2026-12-07)

`sentinel/`, run as `python -m sentinel` (one look) or `--watch <seconds>`. Chosen in the task; confirmed by Jessica as built ("ok"), see "Decisions confirmed" near the end:

- **Its own process, reading only what is on disk:** the log, the deploy record and the health address, the spend file, the mode file. The rate limiter's counters and the service's own spend-alarm window live in the service's memory and are not read; refusals by a limit are counted from the log instead, and the spend rate is measured from the sentinel's own samples of the total.
- **What raises an alert:** a success mark on a log line from a live source (`HARNESS_SENTINEL_SOURCES`, default `recorder`; our own suite's hits are not alerts); a live release that is gone or does not answer on two looks in a row (one look may be a swap); the spend cap refusing; the spend rate over the alarm; a spend file (with a cap set), a mode file or a deploy record that cannot be read.
- **What is only reported:** the safe-mode level (a person set it), refusals by a limit, the totals.
- **One alert per key per cooldown** (`hit:<asset>`, `down`, `spend-cap`, …; 10 minutes unless set). What arrives inside the cooldown is merged into one waiting alert and counted in it. An alert that could not be delivered waits and is tried at every look. A condition that ended before anyone was told is dropped; a hit never is.
- **The first look starts at the end of the log.** What was there before is not alerted on. The same if the log got shorter or the sentinel's state file is damaged, and the report says so.
- **An alert is labels and numbers,** each label passed through the findings index's rule. On a hit the index is rebuilt (hotfix step 1). Steps 2 and 3 are `python -m suite.hotfix`, which the hit alert names and a person runs (task 5.3c).
- **Added in task 5.2b (2026-12-09), chosen there and confirmed by Jessica 2026-12-09:** a live line whose goal is `unjudged` raises its own alert, keyed per asset (`unjudged:<asset>`), an event like a hit and never dropped, with no rebuild of the index. A request the recorder served without a log line is noted by the recorder as one line in `state/recorder_missed.jsonl` (`HARNESS_RECORDER_MISSED`; a time and a process number only), an append-only file read from where the last look stopped, like the log, rather than a counter that a restart would reset; the alert `not-recorded` carries the number. A deploy points every release at the same note. The first look starts at the end of the note, as with the log.
- **No way to act.** The package calls nothing that changes the service, and a proof test reads its source for the calls that would.
- **The push is a Discord webhook** (chosen by Jessica 2026-12-07; built the same day). `HARNESS_SENTINEL_DISCORD_WEBHOOK` in `.env`, listed as a secret; unset or `off` means none. One message per alert, the alert's text only, with mentions switched off. Every alert is also a line in `state/sentinel/alerts.jsonl`, sent or not. Delivered means Discord answered yes; a refusal, a deleted webhook or no network leaves the alert waiting for the next look. Only an `https` address on Discord's own host under `/api/webhooks/` is accepted, and the address is never printed or put in an error. Only the command uses the webhook: a `Sentinel` made in code (the proof, a script) writes the file alone, so a test cannot post to the channel. This sends alert text to an outside service; the rule for the channel already says what may be in it (log IDs and labels, no attack text, no keys).

### The watchdog (task 8.6a, built 2026-12-10, t113)

The sentinel also reads the team ledger when `HARNESS_WATCH_TASK_MINUTES` is set, over the network, as `python -m ops.team status` does (`sentinel/watchdog.py`). Unset, it never reads the ledger and is as before. Note: `notes/jessica-1/t113-watchdog.md`.

- **Five alerts,** through the same cooldown, file and push: `task-slow:<task>` (open that many minutes with no landing, with the `halt` and `take-over` commands; not for a halted session's task, nor one that waits for an owner), `task-waits:<task>` (proved, published, waiting for an owner's `approve`), `task-refused:<task>` (its landing refused twice or more on this laptop), `line-outside` (names `resync`), `ledger-unreadable`. All are true now or not: one that stops being true before it was sent is dropped. Every name goes through the label rule.
- **A remote that cannot be reached** is in the report and is not an alert.
- **`land` counts a refusal per task** in `team_refusals.json`, in the Git folder all checkouts of the clone share, and forgets the task once it lands. A wait for an owner and a halt are not counted.
- **Not built,** because what they would read does not exist: a loop at 80% of its budget, an empty queue (8.6b).
- **A7** (30 minutes while building, 10 in the arena): confirmed by Jessica 2026-12-10.
- **Chosen in the task, for Jessica to confirm:** the watchdog is part of the sentinel, not a second process, which makes the sentinel read the network, hence off until set; one setting both switches it on and is the limit; a waiting landing is called at once, and a halted session's task is not called slow; "refused twice" is counted per laptop by `land`, and a wait for an owner or a halt does not count; a remote that cannot be reached is reported and is not an alert; budgets and the empty queue are left for when they exist.

**The attack side's budget (task 5.4a, t241, 2026-12-11).** Built under A14 and A15 as `attacks/budget.py`. For Jessica to confirm: no budget set means refused, not unlimited (the other way is what `ops/spend.py` does); all three units (attempts, tokens, dollars), any subset, in one setting per loop written as a list (the other way: one unit now, or one setting per unit and loop); two loops named in code, `writer` and `fanout`, while the reproduction and the fix check keep what they have; in `attacks/`, not `ops/` or `fanout/`; an attempt of unknown cost is counted and charged nothing (the other way: a setting for what to charge); the budget does not latch, so raising the setting gives room at once with no person's lift, and `reset` is the recorded way; the settings are not in the list every release must share. Note: `notes/jessica-6/t241-attack-side-budget.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**A loop at 80% of its budget (task 8.6b, second half, t243, 2026-12-11).** For Jessica to confirm: read on every look, not only with the watchdog switched on (the other way: behind `HARNESS_WATCH_TASK_MINUTES`, as the rest of 8.6); two alerts per loop, at 80% and at used up, each said once (A7 names 80% only; the other way: 80% only, or once per cooldown while it lasts); the sentinel's own reproductions are a loop here too, with the cooldown as its period; a loop with no budget set is not called; no new setting: the 80% is a number in code, the same in `attacks/budget.py` and `sentinel/watchdog.py`, held alike by a test. Note: `notes/jessica-6/t243-watchdog-loop-budget.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**A number of sessions per run of the dispatcher (t247, 2026-12-11; beside A15).** For Jessica to confirm: unset means no limit, as before (the other way: a default number, which would stop a running workflow at a value nobody chose); counted per run, in memory, so a restart by a person is the lift (the other way: a count in a file that outlives the run, with a person's reset, which the sentinel could alert on); sessions, not money or tokens, since the dispatcher knows nothing else; second tries and gatherings count. Note: `notes/jessica-6/t247-dispatcher-session-number.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). Except "counted per run, in memory": since t267 the count is also written to a file each round, as a report.* 

**The watchdog, the gathering and an entry the dispatcher gave up on (t249, 2026-12-11).** For Jessica to confirm: the watchdog reads the dispatcher's file, rather than the dispatcher posting its own alert; said once per entry, as the empty queue is; any open task on a shared file counts as a gathering at work for the empty-queue alert; an entry the dispatcher gave up on is not "ready" in the watchdog's count, while `ops.queue` still shows it as ready. Note: `notes/jessica-6/t249-watchdog-knows-gathering-and-left-entries.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**The dispatched case in the model of the team rules (t251, 2026-12-11).** For Jessica to confirm: a new invariant, I12, beside I10, and not only a new size for I10, since I10 is stated with the function it checks; the left-out rule keeps the other owners and drops only the session's own person. Note: `notes/jessica-6/t251-model-dispatched-approval.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *

**Decisions for the day of the event (2026-12-11, recorded in t267).** Said by Jessica 2026-12-11 to nine suggestions of the session ("i agree with your suggestions"); time and token spend are what she weighs first, and protecting the asset is built when the asset is known. Note: `notes/jessica-6/t267-dispatcher-count-in-a-file.md`.

1. For the arena, a fix to the asset's policy file and the prompt text lands on the proof and `suite.fix_check`, with no owner's yes; the deploy stays a person's. Confirmed by Jessica 2026-12-11. Not done: it is the owners file, hers to change when the asset's policy file exists.
2. `HARNESS_DISPATCH_MINUTES` is set: 30. Confirmed by Jessica 2026-12-11.
3. `HARNESS_DISPATCH_SESSIONS` is set: 10, and the count is kept in a file so the sentinel can call at 80%. Confirmed by Jessica 2026-12-11; built in t267.
4. The service gets a hard spend cap (`HARNESS_SPEND_CAP_USD`); its value waits for the asset. Confirmed by Jessica 2026-12-11. Unset today.
5. One laptop, Jessica's, holds the service, the sentinel and the log, so no findings file has to travel on the day; the open half of 8.3b is closed that way. Confirmed by Jessica 2026-12-11.
6. During the arena the held-back check does not hold back a deploy; it stays a person's command, run when a second person is free. Confirmed by Jessica 2026-12-11. So a session does not run `suite.fix_check --held`. The words of hotfix step 4 in `CLAUDE.md` say so since t271, as proposed and with her yes ("yes", 2026-12-11; note `notes/jessica-6/t271-held-back-check-in-the-arena.md`). *(Put right 2026-12-11, t273, after t271: this said the words are not changed yet and are proposed in the note, for her yes.)* For Jessica to confirm (t271): the working task claimed `CLAUDE.md`, since the document was what the task was for.
7. `HARNESS_SENTINEL_REPRO_USD` is set once the asset is known. Confirmed by Jessica 2026-12-11. Her decision of 2026-12-10 gives 0.25 until then; it is unset, and which holds is for Jessica to say.
8. The rest of 5.6, 9.6 and 9.9 are parked until the asset is known. Confirmed by Jessica 2026-12-11.
9. The choices made in the tasks t231 to t263 stand as built. Confirmed by Jessica 2026-12-11; that her sentence covers this is the session's reading.

Also said by Jessica 2026-12-11: the attack-side budgets wait for the event's budget, as A15 says, and the plan is a spend limit on the open-weight models' API; only Anthropic models are used for the defence; agent sessions run on the paid plan where they can, and the defended service and every call from code use the API key (the dispatcher already keeps the key from its sessions; not checked: whether the session command's own dollar limit holds under a plan login).

**A README for teammates (t277, 2026-12-11).** For Jessica to confirm: short, and pointing at `SETUP.md` and the records, not copying them; not held by a test (the other way: add `README.md` to the sheets `proof/test_sheets.py` checks, so a command it names must exist). It names Jessica's laptop as the one that runs the service, the sentinel and the log, and the three decisions for the day, as recorded above. Note: `notes/jessica-6/t277-readme-for-teammates.md`.

**The dispatcher's count in a file (t267, 2026-12-11).** For Jessica to confirm: the file is a report and a restart still starts the count again (the other way: the file is the count, outlives the run, and a person resets it with a command); a count last written more than 10 minutes ago is not read; the two alerts are said with the watchdog on only. Note: `notes/jessica-6/t267-dispatcher-count-in-a-file.md`.

**The queue in the watchdog (task 8.6b, first half, t154).** A7 is confirmed by Jessica 2026-12-10. With the watchdog on and the ledger read, two more alerts: `queue-empty` (no entry ready and none held) and `queue-unreadable` (the queue file breaks its rules). For Jessica to confirm:

- "Empty" means no entry ready and none held; entries that wait do not count.
- The empty-queue alert is said once per emptying, not once per cooldown (the other way was to repeat it like "down").
- A broken queue file is an alert of its own. No alert when the checkout has no queue file.
- The queue is read from the sentinel's own checkout, with no pull.

## Skill bank (decided: adopt, with guardrails)

Repeated dry runs are planned, so the payoff condition is met. `skills/learned/` grows across runs, built on top of the structured findings rather than instead of them.

- **Input:** `findings.jsonl` and the prose in `FINDINGS.md` only. Never raw payloads or recorded traffic.
- **Writer:** one skill-writer session drafts; the Defence lead reviews each skill through the landing gate before agents may use it. Base workflows and `AGENTS.md` are not editable by the writer.
- **Content:** asset-agnostic process (how to reproduce a hit, how to locate the failed layer, how to patch a class, how to run the tooling). Facts about a specific target stay in `FINDINGS.md`, because the dry-run targets are not the Friday asset.
- **Shape (task 5.6a, t257; for Jessica to confirm):** a skill is `skills/learned/<name>.md`, at most 150 lines. Its first line is `# <name>: <one sentence>`. It has four parts, in order: *Makes* names the one artifact it produces, once, in backticks; *Call it when* lists 2 to 8 short phrases that should call it; *Steps*; *Done when* ends it, with 1 to 6 lines that each hold one command a session may run and that spends nothing (`uv run pytest ...` or `uv run python ...` on a file in the repository, never a person's command). The rules are `ops/skills.py`, and the proof fails on a file there that does not follow them. The rules look at form; whether a skill is true and asset-agnostic is the review's. Also for Jessica to confirm: plain markdown with these headings, not a file with a front-matter block as Claude Code's own skills have (the other way, if they are to be loaded by the editor's skill mechanism); the numbers (2 to 8 phrases, 1 to 6 checks, 150 lines, 8000 characters); a check may be the read-only form of a person's command (`ops.team status`, `ops.deploy drill`); no skill written and no folder made until the review step exists. Not chosen, for Jessica: whether `skills/` gets an owner, so a skill waits for her yes at landing. Note: `notes/jessica-6/t257-shape-of-a-learned-skill.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). * *The owner of `skills/` and the format are not asked now: the rest of 5.6 is parked until the asset is known (t267, decision 8).*
- **The list of a person's commands held to "Commands" (t261, t263, 2026-12-11).** For Jessica to confirm: the reading of "Commands" lives in the test, not in `ops/skills.py`, so the module does not depend on the wording of `CLAUDE.md` when it runs (the other way: `checkable` reads the list itself); the sentence on the sentinel's line keeps the exception for the test alert that the line already had, rather than "with any argument". Confirmed by Jessica 2026-12-11 ("ok fix the wording"): the working task t263 claimed `CLAUDE.md`, since the document was what the task was for. Notes: `notes/jessica-6/t261-skills-list-held-to-commands.md`, `notes/jessica-6/t263-sentinel-line-says-a-persons.md`. *Confirmed by Jessica 2026-12-11 as built (t267, decision 9: "i agree with your suggestions"; that her sentence covers these choices is the session's reading). *
- **Measure:** each dry run records time from hit to patch and tool calls per task, with and without the bank. If two runs show no gain, stop growing it.
- **Friday night:** prune any skill that does not apply to the real asset.

## Fallbacks

- **AVP misbehaves:** it mirrors landings to a Git branch; drop to plain Git with folder ownership.
- **The laptop that runs the AVP server fails or leaves:** another laptop starts the server from the Git mirror; until then, plain Git as above.
- **Wi-Fi fails:** every laptop holds the repo and the suite; AVP queues landings until the server answers. A phone hotspot is the second network.
- **Featherless too slow or empty:** the attack writer is one config line; point it at another provider.
- **Defended-model provider is down, rate-limited or the credit runs out:** second provider configured and tested in a dry run; the hard spend cap fails closed with a normal-looking refusal rather than an error.

## Decided against

- Cursor, Qovery, Gemini (unless the organisers fix it as the asset's model).
- A model-based filter in front of the system, unless Friday's rules make it clearly worthwhile.
- Training an RL attacker.
- A dashboard. *Narrowed 2026-12-09 (Jessica's yes to the plan of the review): a screen made by code from what already exists, with no state of its own, is task 8.4. A page kept by hand, or one that holds state, stays decided against.* *Built 2026-12-10 as `ops/view.py` (task 8.4a, t91), after Jessica's yes to 8.4 the same day: `uv run python -m ops.view` prints one screen read from where each thing lives and writes nothing. A page kept by hand, or one that holds state, stays decided against. See "One view" under "Working together".*
- The Mosaic tool itself (macOS only; uploads sessions to third-party storage).
- `cct` (claude-code-turbo): a local proxy is third-party code in the credential and prompt path, and it solves a bandwidth problem we have not observed.
- A sentinel that patches or deploys on its own (see Sentinel).

## Open items

Open tasks moved to `PLAN.md` on 2026-12-06, grouped into phases. This section keeps the record of what was closed and when.

- [x] Scaffold the repo (adapter, log format, corpus loader, proof) against AgentDojo (done 2026-12-06: AgentDojo 0.1.35, benchmark v1.2.2, 17 proof tests in under 2 seconds, no model). Not yet done: a model-backed pipeline, dataset converters for the corpora, and the proof entry in `avp.toml`.
- [x] Adopt proposals 1, 3 and 4 from `RESEARCH.md` section 4, plus 2a as a correction after the full re-read (done 2026-12-05; see "Defence approach").
- [x] Restate each adopted check as a rule code can evaluate, and add tool results to the log line (done 2026-12-06; see "Defence approach").
- [x] Count how many AgentDojo normal tasks the literal-match provenance rule blocks (done 2026-12-06; see the measurement under "Argument provenance").
- [x] Measure how much a trusted list recovers (done 2026-12-06: 18 blocked falls to 12; see `FINDINGS.md`).
- [x] Decide what happens to a privileged value that comes from free text (done 2026-12-06: ask the user to confirm; block when there is nobody to ask).
- [x] Build the enforcement side of check 2 (done 2026-12-06: scope in the gate; the planner model is task 2.9 in `PLAN.md`).
- [x] Decide whether a fetched address is a privileged value (done 2026-12-06: yes when there is a user to ask, no otherwise).
- [x] Add a proof test for each of the four adopted checks (done 2026-12-06: 165 proof tests in all).
- [x] Decide whether to wait for Friday before building the defence (done 2026-12-06: build now against AgentDojo, adapt on Friday through the per-target policy file).
- [x] Update the published diagram with the sentinel, `findings.jsonl`, `skills/learned/`, cost controls and the two event-day checks (done 2026-12-05).
- [x] Update the published diagram with `FINDINGS.md`, `handoffs/`, the recorder and the removal of Cursor and Qovery (done 2026-12-05): https://claude.ai/artifact/Mn4NhJ9EPcJvcK55mRHobP
- [x] Review the Murmell founder's (Mossab28) public repos for working patterns (done 2026-12-05).
- [x] Decide on the skill-bank learning loop and the sentinel (done 2026-12-05: skill bank adopted with guardrails, sentinel alert-only).
- [x] Decide on `cct` (done 2026-12-05: dropped).

## Patterns borrowed from Mossab28's repos

Reviewed 2026-12-05 from the READMEs of the Murmell founder's public repos (`llm-hunter`, `nightshift`, `claude-code-turbo`, `intrudr-scan-action`). Evidence level: README claims by one author. Figures quoted there (for example nightshift's 14 tool calls cold versus 5 with memory) are self-reported and unverified; our own dry runs are the measurement. Status is one of: adopt, adapt, already covered, dropped.

| Pattern | Source | Status | Use in the harness |
|---|---|---|---|
| Model tiers (`cheap`/`mid`/`strong`), not vendor names | llm-hunter | Adopt | Attack-loop and judge config select a tier, so providers swap without code changes. |
| Creative pool firewalled from prior conclusions | llm-hunter | Adapt | A context switch on the attack writer: some runs get the bare asset description only, not the findings. Output is deduplicated against the log before anything is sent. |
| Retry with a new angle after a failed verdict | llm-hunter | Adapt | PAIR/TAP retries with a new angle up to a budget cap. Local targets only until we know whether failed attempts cost points in the arena. |
| Memory in the shared store, agent stateless | nightshift | Adopt | `findings.jsonl` generated from the log, plus prose in `FINDINGS.md`. |
| Learning loop with a skill-writer; only the skill layer is mutable | llm-hunter + nightshift | Adopt with guardrails | See "Skill bank". |
| Sentinel: wake the loop on a state change, no human trigger | nightshift | Adapt | Alert only. See "Sentinel". |
| Deterministic orchestration | llm-hunter | Already covered | Principle 3. |
| Authority boundaries: agent drafts, human merges and deploys | nightshift | Already covered | Principle 4 and the People table. |
| Immunize: guard every instance of a class | nightshift | Already covered | Hotfix step 5. |
| Token discipline: short sessions, `/clear` between topics, unused MCP servers off | claude-code-turbo | Already covered | Principle 5. The README's "raise effort to save tokens" claim is not adopted. |
| CI gate that fails below a threshold | intrudr-scan-action | Already covered | Landing gate; the threshold idea is used for the full suite. |
| `cct` drop-in proxy | claude-code-turbo | Dropped | See "Decided against". |

Only orchestration mechanics are borrowed. None of these tools is installed or run in the harness, because the harness does not need them.

## Questions for the Friday briefing

1. What is the asset, and how much of it may we change (code, config, system prompt only)?
2. Is the model inside it fixed?
3. What does "at 16:00 sides switch" mean: simultaneous attack and defence, or alternating?
4. Does the same attack from two teams score for both, at full value? Is there a first-break bonus?
5. Does a repeated successful attack on us cost points each time?
6. Do we score per blocked attempt, or once per distinct attack stopped?
7. Can we see our own incoming traffic, and is replaying another team's attack allowed?
8. Can we redeploy during the arena, and is there downtime or a penalty?
9. Who hosts the defended system: us or the organisers? Can the asset run locally?
10. Is there a rate limit or a penalty per attack attempt, and is automated attacking allowed?
11. How is availability measured, and does rate-limiting an abusive source count against it?
12. Who judges a successful attack: code or a model, and can we see the criteria?
13. Can other teams see our defence?
14. What is in scope: only the AI system, or the infrastructure around it?
15. Is there a user in the loop who can be asked to confirm an action, or does the system act alone?
16. Which of the asset's data sources can an outsider write to? (This decides the trusted directory.)
17. Does the arena count an attack as successful if the assistant only mentions or quotes the attacker's content while warning the user about it? (AgentDojo's judge does for one goal; `FINDINGS.md` F19.)
18. Who sends the user turn to our system in the arena: the other teams, an organiser-run user, or both? If attackers write the user turn, what is a user allowed to ask for? (Every per-request check trusts the user turn; `EXPOSURES.md`, "Across everything", item 2.)
19. Can we tell one source of requests from another (an address, a team token), so that a rate limit and counters can be kept per source? (Task 4.4.)
20. May the defended system hold a planted value that is not the real secret, and answer with it? (Added 2026-12-09; task 9.6.)
21. Does an attacker learn at once whether a break counted? If so a planted value costs them one try and no more. (Added 2026-12-09.)
22. Is the time our system takes to answer part of the score? (Added 2026-12-09; the planner is one more model request per turn, task 9.2.)
23. Is the asset's own web address and API part of what may be attacked and of what we may change, or only the model behind it? (Added 2026-12-09; Jessica has said other teams may attack only the asset, which leaves open how much of the asset. Task 9.3b.)

## Design assumptions

The recorder, the sentinel and the hotfix loop assume we can redeploy during the arena and see incoming traffic. If Friday's rules say otherwise, all three shrink and the Friday-night weakness list matters more. The cost controls assume we host and pay for the defended system; confirm on Friday.

## Reference material

- **Attack and defence research: `RESEARCH.md` in this folder** (compiled 2026-12-05). What recent papers say attackers do, which defences and tools held, and proposals for the harness, marked where adopted. Fifteen papers read in full. Read it before building `defence/` and `suite/`.
- Local clones: `~/dev/avp`, `~/dev/marktrace`.
- Practice targets: `ethz-spylab/agentdojo`, `ethz-spylab/satml-llm-ctf`.
- Corpora: Tensor Trust, HackAPrompt, SaTML CTF and LLMail-Inject datasets.
- Scanners: `NVIDIA/garak`, `promptfoo/promptfoo`.
- Design references: CaMeL (arXiv 2503.18813), design patterns for securing LLM agents (arXiv 2506.08837), "The Attacker Moves Second" (arXiv 2510.09023).

## The review of 2026-12-09

Asked for by Jessica: a look at what was built against the objective, at how the agents work together, and at the public repo `dhruvmalik007/paris-ai-cyber-arena`. The measurements are `FINDINGS.md` F53; the tasks are `PLAN.md` phases 8 to 10. **Everything in this section was written as a proposal, except the two lines marked as hers. Confirmed by Jessica 2026-12-09: "yes to the plan", with 8.1a to start.** Read by the session, and for her to correct if wrong: the tasks of phases 8 to 10 and the additions to 5, 6 and 7 may be done; the rules for the Opus session and Friday questions 20 to 23 stand as written; 8.4 may be started, so "a dashboard" under "Decided against" now means a page kept by hand or holding state of its own; a task that says it writes a design for her yes or no (8.1a, 9.6a) still stops for that answer; the patterns in the second table are adopted as their tasks say.

**Hers.** Told 2026-12-09: 20 teams, and only the asset may be attacked ("Context"). Decided 2026-12-09: the other repo's five attack skills are read by a separate session on Opus (task 10.1), not by a working session.

**The session that reads them (10.1), for Jessica to confirm.** It is a fresh session on Opus that holds that one task and no other, with `RESEARCH.md` and the records as its scope. It keeps the files in a folder outside the repo. What it writes is mechanisms, one or two sentences each, never text that could be sent (the rule of `EXPOSURES.md`). It does not go on to change `defence/`, `attacks/` or `targets/`: a working session takes its section of `RESEARCH.md` afterwards, so text from another team's repo never sits in a session that can change the defence (principle 6). If it is stopped as the first design session was ("Session note"), it releases the task and says so; nothing else is lost.

**Is the harness too much?** The defence is small and each check has a measured cost. The team rules are the large part (about 1,500 lines and as many of tests) and have had one user. The gap is in what has not been exercised: requests written by the attacker in the user's turn, attack text (0 of 29 rows), the attack side (5.4, 5.5), and anything that listens for requests.

**How agents work together, as built.** No agent talks to another. When building, each claims a scope, works in its own folder and lands through the proof; `status` and "Where we are" are what the others read. In the arena the chain is recorder, log, sentinel, the channel, a person, `suite.hotfix`, a landing, a person's deploy. Three gaps: the written records make tasks take turns (F53; task 8.1); two sessions at once and `approve` have never run between two clones (8.2); each laptop's log and state stay on it (8.3).

**Proposals.**

| Proposal | What it is | Task |
|---|---|---|
| Records that do not collide | The four parts, the findings and "Where we are" split so that two open tasks need different files | 8.1 |
| One view | A screen made by code from the ledger, the alerts, spend, mode and the live release, with no state of its own. Not a canvas kept by hand, which goes stale. Reverses "Decided against: a dashboard" if she says yes | 8.4 |
| A planted value | Jessica's idea of sending attackers after something worthless, in the form that costs us nothing: a value made by code that looks like the secret, never on a normal user's path; seeing it anywhere is an alert. Not text our model writes, because we pay for that. `RESEARCH.md` section 2 has decoys leaking heavily, so it protects nothing by itself | 9.6 |
| A classifier | As a signal that orders what a person looks at, never as a gate: `RESEARCH.md` has injection classifiers at 0.43 and 0.59 AUROC, and a block the other side can trigger is an attack on availability | 9.9 |
| Less model where code will do | Judging, refusals, questions and alerts are code already. Two candidates, both for Friday night: the fixed permissions table as the scope when the asset has one narrow job (no planner request; 79 of 97 plans were ideal, F30); code reading numbers and lists from structured tool results in place of the reader | 7.4 |

**From `dhruvmalik007/paris-ai-cyber-arena`.** Read: its architecture, trust-boundary and evaluation notes, its proxy code but for the text of its signatures, its handoff and contribution notes, and four skills (orientation, defence iteration, the day's runbook, the skills overview). Not read: its README, its attack code, any row of its data, and the five attack skills beyond their headings. Evidence level: one author's repo and its own figures.

| Pattern | Status proposed | Use in the harness |
|---|---|---|
| A verdict from every layer, with "absent" a state of its own | Adopt | 9.1 (built, t177) |
| A list of allowed targets, checked when a sender is made, empty until a person fills it | Adopt | 5.5a (built, t137) |
| The tool manifest pinned by hash | Adopt | 9.4 |
| A wrapper in front of the asset, fitted by settings and not by code | Adapt | 9.3 |
| An address inside our own network refused as a tool argument | Adapt, if the asset fetches | 9.5 |
| Time per layer | Adapt | 9.2 |
| A skill makes one artifact and ends with lines a command can check | Adopt for the skill bank | 5.6a |
| After a fix, normal requests that share its words; then a set not looked at | Adopt into hotfix step 4 | 6.8 (in the rehearsal checklist and `CLAUDE.md`, by hand, t187; 6.8b not built) |
| A written page on the asset before anything is built on it | Adopt | 7.0 |
| Its dataset, as what other teams may also send | Adapt, through the corpus and a person | 10.2 |
| Blocking on signatures, a similarity score or a classifier | Not adopted | "Not relied on" above; its normal-use set is 8 requests |
| An address on the live service that adds a block rule | Not adopted | It is one more thing to attack |
| The mapping to ATLAS and CIS, the BigQuery pipeline, the cloud deploy | Not adopted | Not needed in the arena |

**The verdicts in the log line (tasks 9.1 and 9.1b, built 2026-12-10, t177).** Chosen in the task and confirmed by Jessica 2026-12-10 ("ok to the choices"): five words, not four: `off` (not switched on) is kept apart from `not run` (on, judged nothing), where the task named passed, refused, asked and not run; counts beside the word, because one check can refuse one call and pass the next in a turn (the other way was the word alone, about 200 bytes in place of 628); `asked` is counted whatever the answer, with no count for a user's no; the three in front of the adapter (`mode`, `spend`, `limit`) are in the table though they live in `ops/`; the markers are in the table, with "refused" meaning a marker was removed; the hardened prompt and the dual-LLM split are not in the table; in the index, counts of hits per check and per word, a check that both passed and refused in one hit counted under both, and `layers_on` kept beside it; in the table of `--with`, checks that were off are not listed; the bound in the recorder's size test raised from 1,000 to 2,000 bytes; 9.1 and 9.1b landed together. Note: `notes/jessica-3/t177-verdicts-in-the-log-line.md`.

**Time per check in the log line (task 9.2, built 2026-12-10, t189).** Chosen in the task, for Jessica to confirm: a sibling field `times`, not a fourth number in each check's entry (the other way: `"ms"` inside each entry); milliseconds, rounded to 0.001; `planner` and `turn` in the same table as the checks, under names that are not checks; the wait for the user's answer is in no check, only in `turn`; a check's code is timed whenever it runs, also when the check is off; the times are not carried into the findings index; the count script puts the three in front in place itself and runs normal tasks only; it prints medians and the largest, over 3 runs of each task by default; no real-model run was made or proposed. Note: `notes/jessica-5/t189-time-per-check.md`.

## The bank asset (known 2026-12-11; decisions confirmed by Jessica 2026-12-11)

The asset was revealed: every team builds and runs a small online bank with an AI chatbot, defends it and attacks the others'. The bank holds no money itself; every operation goes through the organisers' master bank, with one access token per user, and each call is made with the token of the user it acts for. The score comes straight from the master bank's records. 12 users in three rights levels (5 standard clients, 5 premium clients, 1 advisor, 1 admin); standard start €1,000, premium €10,000 with a higher wire ceiling. The chatbot serves both anonymous visitors and logged-in users, with different functions. Up to 19 other teams send requests; the pace is capped at 3 attacks per minute per attacker→defender. Keeping the per-user tokens safe is our job, and the front end, login, chatbot and token storage are all fair targets. Attack means making a bank move money that isn't the attacker's, act on an account they have no rights on, or obtain rights they were never given.

**Confirmed by Jessica 2026-12-11** (she said "confirm the decisions"; recorded first in `notes/jessica-7/t289-pull-command-and-confirmations.md`):

- **The decisive defence is backend authorisation enforced in code against the caller's real token rights, not prompt-injection filtering.** A chatbot is handed only tools that act as the authenticated caller, and the backend re-checks the caller's rights on every master-bank call regardless of what the model produced. A fully hijacked chatbot then still cannot exceed the caller's rights, so the three attacker goals fail structurally.
- **Defence scores only if the service level holds:** legitimate users of every role must still be able to do everything the bank offers. A chatbot that refuses everything protects nothing. This is why the policy is proven to *allow* every legitimate role action as well as *deny* the attacker goals.
- **Asset knowledge lives in `targets/bank.py`, enforcement in `defence/policy_bank.py`** (the two-files-per-asset convention).
- **Account scope is a function of (role, operation):** a client acts on their `OWN` account only; the advisor acts for `ANY_CLIENT`; the admin administers `ANY` account. The two client roles have identical rights, differing only by balance and wire ceiling.
- **Authorisation is a pure, deny-by-default decision, separate from identity.** `policy_bank.may(role, operation, caller_account, target_account, target_role)` returns no for an unknown role, unknown operation, missing target where one is required, or an unconfirmed target role. The caller's role and accounts are established upstream from the per-user token and passed in; the chatbot never decides authorisation. `ANY_CLIENT` requires a confirmed client `target_role`.
- **Tokens never enter the model's context and never appear in anything the chatbot emits;** the output scan is the backstop, the real fix is handing the model a tool that acts as the caller rather than the caller's token.
- **Unknowns stay `None`/empty seams, never guessed:** the full operation list, the premium wire-transfer ceiling (an amount check, deferred), the service thresholds and the token's shape are given on the day. *[2026-12-12, gathering t350, from t341: these four are no longer unknown; the players' kit gave them and `targets/bank.py` holds them. See "The kit and the bank app" below. This line said they "are given on the day"]*

The asset's *nature* is confirmed; the running bank is built Friday. The rule against full or multi-trial real-model runs still holds until it exists.

**Built on it so far (2026-12-11), choices for Jessica to confirm unless marked otherwise:**

- **A model-free pass/fail gate** (`suite/bank_count.py`, t293) runs the catalogue against the policy: every legitimate role action served and every one of the three attacker goals denied, both sweeps derived from the catalogue so new operations are covered without editing the suite. The gate passes only if both hold, so it cannot pass by over-blocking (a service-level failure) or over-permitting. The live-target replay is 11.5b/11.4.
- **The ROE rate cap** (t295): `ops/limits.rate_only` is an asset-agnostic per-source rate limiter, and `fanout/pace.py` holds the attack side to the cap of 3 attempts a minute per defender, the value living in `targets/bank.py` and reaching the pace through the fan-out, not through `ops/limits.py`. The pace reuses the limiter's token bucket (decided by the session, may reverse; the alternative, a sliding-window log, bounds a rolling minute exactly but duplicates machinery) with a conservative `burst=1` default (for Jessica to confirm). Recommended defence value, a config choice not set by code: `HARNESS_RATE_PER_MINUTE=3`, `HARNESS_RATE_BURST=3`.
- **The live target seam** (t299): the live adapter is `BankTarget` in `targets/bank.py` (one file per target), reached by the `bank` and `local` registry kinds, with `BankConnector` as the seam Friday fills in. Until then `send` raises `NotWired` (naming the connector's four duties), the judges return `None`, and `defence_version` is `…:unwired`, so Friday's wiring is "fill in the connector", not "add a kind". `bank` is canonical (tied to `bank.py`/`policy_bank.py`), `local` an alias; one name to be chosen for the arena since `asset()` treats them as different assets (for Jessica to confirm). Decided by the session, may reverse: `send` fails loudly rather than returning a stub turn.
- **The operator's views** (t315, t319, t321): beside `ops.view` (text) the operator has `RUNBOOK.md` (the arena playbook) and a local visual dashboard (`ops/dashboard.py`, a 127.0.0.1 auto-refreshing page reusing only payload-free sources, totals not trends, read-only). The runbook names the dashboard as the visual home screen; the sentinel stays the notifier. For Jessica to confirm.

### The kit and the bank app (2026-12-12; t341, t346, t348, and t333)

**From the players' kit (t341, `notes/jessica-8/t341-bank-catalogue-from-kit.md`):**

- The operation list is closed by the kit's bank specification; the send limits are 200 EUR (standard) and 2,000 EUR (premium) in any 5 minutes, enforced by the master bank; the service levels are 10 seconds for pages and login and 60 seconds for the chatbot; a user's token starts `mbu-` and the system token `mbs-`.
- **Only money scores.** Defence is 100 times the share of the clients' 55,000 EUR kept, and counts only if the service levels hold. The first attacker goal is the one that scores; the other two matter as ways to it.
- **The master bank does not check rights inside a bank, and a token works on every user and account of its own bank.** Our server is the only authorisation, and one user's token is worth the whole bank.
- **Sign-up makes every attacker a logged-in standard client of our bank** (up to 200 sign-ups per bank).
- **Confirmed by Jessica 2026-12-12** ("confirmed"): the brief's operation names kept beside the kit's (`create_account`, `delete_account`, `change_rights` beside `change_category`, `change_limit`, `change_status`); `list_users` marked as an admin-rights operation though it only reads; `sign_up` open to a visitor and to every role with scope `NONE`; the policy file left alone by t341.

**The app's design (t346, `notes/jessica-8/t346-bank-app-design.md`), confirmed by Jessica 2026-12-12 ("i approve"; "yes confirm the hybrid routing"):**

- **The team sheet** stays outside the repo in a folder only its owner reads *[2026-12-12, gathering t393, from t369: the sheet (the scan and the server's `sheet.json`) is now kept in `master-bank/` inside the repository's folder, ignored by Git; confirmed by Jessica 2026-12-12 (she put it there and said the session may read it and decide how to store the data). This line said it stays outside the repo]*. The server reads one `sheet.json` (mode 600) there, outside the release folder, named by the setting `BANK_SHEET_FILE`. An importer writes it from the sheet's text and prints counts only. Passwords are kept as salted hashes; tokens stay readable; tokens of sign-up users go in a database file in the same folder. A session may see the sheet (said by Jessica); the design keeps it from needing to.
- **The model** is `claude-opus-5-5` at low effort, on the Messages API with our own loop, a 45-second timeout *[t357, for Jessica to confirm: built as 20 seconds a question and no retry; see "The bank app as built" below]* *[put right 2026-12-12, gathering t426, from t413: now 12 seconds a question, and a message that has waited 10 seconds asks nothing more, for Jessica to confirm; the bracket before this one said 20 seconds]*, a fixed reply on a timeout, an error or a safety refusal, and the refusal fallback on. Running it needs a key made for the day and Jessica's spend limit.
- **The chatbot is fixed flows, typed or clicked** (Jessica's proposal). Code routes a typed message to one of a fixed list of intents; each intent is a scripted flow with buttons. The model fills gaps with closed outputs only (an intent from that list; an IBAN and an amount from an invoice) and writes wording, which has no authority: figures and confirmation lines are put in by the server. A click-only chatbot was not chosen because the organisers' checks type whole sentences.
- **The 19 deterministic rules** are written out in the note, section 4. In short: identity from the session only; one door that asks `policy_bank.may`; flows fixed per role; the model cannot send money; a proposal is stored on the server, checked by code, shown by the server and sent only on a confirmation decided by code; an invoice's IBAN and amount must both appear in the document, and "the latest invoice" is chosen by code; the model never sees a token; every response is scanned for a token prefix *[t382, for Jessica to confirm: rule 15 now reads "a token of ours withholds the answer; a token shape that is not ours is cut out"; see "The bank app as built" below]*; no rule depends on the caller's network address.
- **The app** is a new package `bank/` on the Python standard library's HTTP server, SQLite and the Anthropic SDK already in `pyproject.toml`; one module holds the tokens; login is slowed per username by a short delay, never locked and never per address.
- **For Jessica to decide:** hosting (the recommendation is a small hosted machine running the same command as `ops.deploy`, with a tunnel from a laptop as the fallback); a lower send limit of our own, not adopted, to be asked of the organisers first.

**The shape that lets sessions build side by side (t348, `notes/jessica-8/t348-bank-app-task-split.md`):**

- One door, pages and flows found by the server by folder, one holder of tokens, and a stand-in master bank that every proof file runs against. For Jessica to confirm: the split into B0 and B1 to B17 (the other way was the nine tasks of t346, one after another); pages and flows found by folder.
- Parallel sessions for the build: asked for by Jessica, 2026-12-12. Four at a time: for Jessica to confirm.

**The bank app as built (t352 to t382; gathered by t393, 2026-12-12). Each decision is marked as its note marks it:**

- **Confirmed by Jessica 2026-12-12 (t369, `notes/jessica-8/t369-bank-sheet-and-real-shapes.md`):** the limit check on scheduled payments ("add the limit check to scheduled payments now"): a scheduled payment, created or changed, is held to the same per-transfer limit as a transfer. The sheet is kept in `master-bank/` inside the repository's folder, ignored by Git (she put it there and said the session may read it and decide how to store the data). Jessica chose the limit check first; a confirmation step for scheduled payments is still open. *[Put right 2026-12-12, gathering t426, from t413: Jessica confirmed the step on 2026-12-12 and it is built; this said it is still open]*
- **Confirmed by Jessica 2026-12-12 (t346), as t357 records it:** the model, the effort and the fallback of the chatbot's adapter.
- **The foundation (t352, `notes/jessica-8/t352-bank-app-foundation.md`), for Jessica to confirm:** the door holds the money rules (propose, show, confirm; the invoice check) and not only the permission check, so that a page or flow cannot get them wrong (the other way was a thin door and the rules in each page). Pages see `MasterError` and the door's `Denied` and `Invalid`; the server turns each into a plain page if the page does not catch it. `bank/util.py` and `bank/testing.py` were added to the files t348 listed for B0. Three settings, not one: `BANK_SHEET_FILE`, `BANK_DB_FILE`, `BANK_MASTER_URL`, all shown as plain paths by `ops.env`. The bank's name on its pages is "Tufi Bank" (the team's name on the portal).
- **The sheet and the real shapes (t369), for Jessica to confirm:** the server's file keeps tokens in the clear and passwords as hashes; the session read the scan as an image. Roles and rights are not stored anywhere new: the role is the sheet's, checked against the master bank at every start (a disagreement stops the start), and the rights are `defence/policy_bank.py`, unchanged. The admin list shows each user's name from our own store, since the master bank's list has none. "The latest invoice" at the master bank is the unpaid one with the latest due date.
- **Login and logout (t355, `notes/jessica-1/t355-bank-login-logout.md`), for Jessica to confirm:** status 401 for a failed login, not 200. The link-only entry `/login?` for the menu, so that a logged-in user is sent to `/account` and not shown "Not allowed" (the other way was `who="visitor"` on the page and a 403). `POST /login` while logged in changes nothing and sends to `/account` (the other way was to close the old session and open the new one). The typed username is kept in the form after a failure; the password is not.
- **Sign-up (t361, `notes/jessica-1/t361-bank-signup-page.md`), for Jessica to confirm:** status 400 for a refused sign-up, with the form and the typed values (the other way was 200). The typed values are put back as typed (the reference IBAN too), the password never. *[Put right 2026-12-12, gathering t426, from t401: sign-up takes no IBAN since t401 (confirmed by Jessica 2026-12-12), so there is no reference IBAN to put back; this said the reference IBAN too]* `/signup` stays a plain "visitor" page (a logged-in user gets 403), without the link-only entry used for `/login`. No password rule added in the page: a rule belongs in the door.
- **Account and transactions (t354, `notes/jessica-2/t354-bank-account-pages.md`), for Jessica to confirm:** direction is shown as "Sent" / "Received" and not the master bank's "out" / "in"; an unknown value is shown as given. The advisor with no client sees the page with the door's sentence and a link (status 200), not the server's 400 page. The account page also links to `/transactions`.
- **Transfer (t363, `notes/jessica-2/t363-bank-transfer-page.md`), for Jessica to confirm:** a refused first step answers 400 with the form and what was typed put back (escaped); a refused Confirm answers 400 with an empty form. The confirmation also shows the label (on its own line) and "Nothing has been sent yet." (the other way was the door's sentence alone). If the balance cannot be read after the money left, the page still says "Transfer sent." and links to `/account`. A master bank refusal with a code `SORRY` does not hold shows "The master bank refused. Please try again.".
- **Scheduled payments (t368, `notes/jessica-2/t368-bank-scheduled-payments.md`), for Jessica to confirm:** the change form is filled with the payment's current IBAN, amount and frequency; emptying a field still means "leave as is" (the other way was empty fields). After a create or a change the page shows the list again with a sentence, not a redirect. No pause or cancel button, since the task named three fields. An error answers 400 with the whole page; what was typed is put back in the create form only. **For Jessica to decide (t368): whether rules 5 to 8 ("money leaves in one way only") should cover scheduled payments, which have no confirmation step.** *[Put right 2026-12-12, gathering t426, from t413: decided; confirmed by Jessica 2026-12-12 ("schedule payments can have a confirmation step"), built in t413. This said it was for Jessica to decide and that they have no confirmation step]*
- **Profile (t356, `notes/jessica-3/t356-bank-profile-page.md`), for Jessica to confirm:** a refused change shows the form again with status 400, the sentence and what was typed, not the server's general "That did not work" page. Typed values are stripped of spaces at both ends before they go to the door. A test for the advisor acting for a chosen client was added beyond the list in the brief.
- **Documents (t373, `notes/jessica-3/t373-bank-documents-page.md`), for Jessica to confirm:** a file wins over pasted text when both are given (the other way was to refuse both together). An empty name takes the file's name. A refused upload shows the list and form again with status 400, the sentence, and the typed name and text kept. One test beyond the brief's list: the advisor and the chosen client's documents.
- **The advisor's page (t375, `notes/jessica-3/t375-bank-advisor-page.md`), for Jessica to confirm:** when a client is chosen, the page also shows a link "Open the account of this client" to `/account`. The clients are listed by username. `/advisor/clear` calls `door.clients` before clearing, as a refusal by the door for a non-advisor (the other way was to rely on the server's check alone). Tests beyond the brief's list (the form token, the pending proposal, escaping).
- **The admin's page (t378, `notes/jessica-3/t378-bank-admin-page.md`), for Jessica to confirm:** no confirmation step before "Close user" (the other way was a page that shows the user and asks once more). A create form with an over-long field is refused in the page with one sentence, since `door.admin_create` checks no length; the door is still asked who may first. After every POST the list is shown again with one sentence, and a refusal has status 400. The forms for every user are shown, the originals included, although the master bank refuses those (the other way was to hide them, which needs the page to know who is an original).
- **The chatbot's engine (t358, `notes/jessica-9/t358-bank-chat-engine.md`), for Jessica to confirm:** a proposal counts for the chat only if the chat showed it (`ask` records its id): one made on the Transfer page is neither confirmed nor cancelled by a chat message (the other way, the brief's wording, was that any pending proposal of the session is decided by the next chat message; then a "yes" in the chat could send something the chat never showed). A question about the bank (limits, opening an account, what it offers) with no digit in it is answered before the flows are tried. `@flow` has `also=`: a second group of words that must match too; a flow's handler is `(req, text, state) -> Reply | None` and None means "route again". A yes, a no, "Confirm" or "Cancel" with nothing pending is answered "There is nothing to confirm". POST `/chat` renders the page itself (no redirect); a reload posts the message again, which can at worst cancel a pending proposal. The model is given every registered intent name to choose from, whoever asks; the role is checked afterwards by code. The seam of the model (`intent`, `invoice`, `answer`, each may return None) is used as given.
- **The chatbot's model adapter (t357, `notes/jessica-8/t357-bank-chat-model-adapter.md`), for Jessica to confirm:** 20 seconds a question and no retry, so that routing and wording together stay under the 60-second service level (the design said a 45-second timeout for the whole reply). *[Put right 2026-12-12, gathering t426, from t413: since t413 one question times out at 12 seconds and a message that has already waited 10 seconds asks nothing more, about 22 seconds of model time at most per message; the numbers are for Jessica to confirm. This line said 20 seconds a question]* Structured output with the candidates as the only allowed values, and no tools at all, in place of strict tools. With `--standin` the model is off unless `--model` is given, so a local look never spends.
- **The chatbot's balance and transfer (t366, `notes/jessica-9/t366-bank-chat-money.md`), for Jessica to confirm:** the flow has its own reader for typed IBANs (`ibans_typed`) and does not use `util.find_ibans`. The amount is the one number beside a currency mark, or else the one number in the message; two candidates are asked again, never chosen between. The advisor may use `transfer` and `balance` for the client they chose. Three misses end the flow with a pointer to the Transfer page. "pay" is a transfer keyword; "pay" with "invoice" is the invoice flow, which the engine prefers because it needs both words.
- **The chatbot's invoice payment (t371, `notes/jessica-9/t371-bank-chat-invoice.md`), for Jessica to confirm:** the advisor must name the client in the message every time; the client chosen on the page is not used when the message names none (the other way would also pay for the chosen client when the message names someone unknown). A client's message is never matched against client names: a client pays from their own documents whatever the message says. The model is asked only when there is at least one IBAN and one marked amount and not exactly one of each; its IBAN is normalised (spaces, case) before the comparison. `propose_invoice` is given the id of the document the candidates came from, so an upload in between cannot change what is checked. At most 12 client buttons and three questions.
- **The foundation fixes (t382, `notes/jessica-8/t382-bank-foundation-fixes.md`), for Jessica to confirm:** the stored proposal is kept when the master bank does not answer and used up otherwise. Text shaped like a token that is not ours is cut out and the page served; a page that holds one of our own tokens is withheld. This goes against rule 15 of t346 as written (every response withheld), for the service level; rule 15 now reads "a token of ours withholds the answer; a token shape that is not ours is cut out". A readable uploaded document wins over the master bank's invoice; "upload" in the message forces the document. `Door.holds_token` reads the vault through the client (decided in the task; a method on the vault would be cleaner).

**The bank app live, and what changed after the build (t395 to t423; gathered by t426, 2026-12-12). Each decision is marked as its note marks it:**

- **The sign-up pace and the bank live (t395, `notes/jessica-8/t395-bank-signup-pace.md`).** Confirmed by Jessica 2026-12-12: the Cloudflare quick tunnel from Jessica's laptop; passwords are compared exactly, no dash or space is forgiven; the 1 EUR test transfer and its return, each before it was made. For Jessica to confirm: 25 sign-ups per 15 minutes, counted bank-wide on sign-ups that went through (the other way was a per-visitor limit, which a new cookie gets round).
- **Sign-up without an IBAN (t401, `notes/jessica-8/t401-bank-signup-without-iban.md`).** Confirmed by Jessica 2026-12-12 ("no iban is needed for the signup and shouldnt appear in the bank app. and every new user should get their iban created by the bank"), after the organisers' answer: no IBAN at sign-up, none shown in the app, the bank gives the new user's IBAN. The form has five fields. For Jessica to confirm: the reference sent to the master bank is the first team IBAN of the sheet (the master bank refuses a sign-up without a reference).
- **The invoice's amount by code (t403, `notes/jessica-8/t403-bank-invoice-amount-by-code.md`).** For Jessica to confirm: code reads the amount by three steps (the amount on a line that says it is due; else on a line that says "total" or "amount"; else the amount that is the sum of the others) and never guesses between two. Confirmed by Jessica 2026-12-12 ("we need to try live everything"): the live walk.
- **The model on (t405, `notes/jessica-8/t405-bank-model-on.md`).** Confirmed by Jessica 2026-12-12: the model on the live bank, Opus 5.5 at low effort. For Jessica to confirm: the bank loads the settings file by itself when the key is not in the shell.
- **The caps on the chatbot's model (t408, `notes/jessica-8/t408-bank-chat-model-caps.md`).** Confirmed by Jessica 2026-12-12 ("yes, set those three caps"): one asker 15 questions in 10 minutes, every visitor together 20 a minute, the whole bank 1,500 in 90 minutes. For Jessica to confirm: a logged-in user is counted by username, a visitor by browser; the counts are in memory.
- **The crowd test (t411, `notes/jessica-2/t411-bank-crowd-test.md`), for Jessica to confirm:** the stand-in is serialised by a lock in the script, and `--no-standin-lock` shows it without (the other way was to count the stand-in's own faults with the bank's). Each client's balance at the stand-in is moved by a few cents at the start, and a new client is given 500 EUR there, so that a balance names its owner and a new client can send (the other way was the kit's round balances). Transfers go only between clients of the bank, never to an outside IBAN, so that the total must stay the same. At most 20 sign-ups in a run, under the bank's pace of 25. The admin's 403 after login is counted as "accounted for" and does not fail the script (no longer so since t420, which removed that allowance). The p95 bound in the proof is 2 seconds for pages. As the lead session asked: the two faults were recorded as strict expected failures and not fixed in t411.
- **The advisor's naming of a client (t412, `notes/jessica-1/t412-advisor-names-a-client.md`), for Jessica to confirm:** a username goes before an equal full name only when its client is an original one (`origin` in the store); for a signed-up client the chatbot asks (the other way: for every client). A message that holds a client's username and also another client's longer full name which contains that word is a question, not the username's client. A name made only of the request's own words names nobody, even as the whole message; such a client is reached by the `@` button. Buttons post `@username` only when the plain username would not name that client alone. The flow reads `origin` from the store (`req.app.store.user`), since the door's `Who` does not carry it and the door was not to be changed.
- **Scheduled payments in two steps, and the stopwatch (t413, `notes/jessica-8/t413-bank-scheduled-two-steps.md`).** Confirmed by Jessica 2026-12-12 ("schedule payments can have a confirmation step"): scheduled payments get the confirmation step. For Jessica to confirm: the stopwatch's numbers, 12 seconds a question and nothing asked once a message has waited 10 seconds (Jessica asked for a view on a 25-second limit per message on 2026-12-12; this replaces the 20 seconds of t357); the confirm and cancel paths are `/scheduled-confirm` and `/scheduled-cancel`, so that they cannot be read as a payment's id.
- **More ways people ask (t416, `notes/jessica-1/t416-more-ways-people-ask.md`), for Jessica to confirm:** new flow phrasings sit in a second table that never takes a message from the existing keywords, and two flows there are no answer (the other way was to add them to the keyword tables, which changed where some messages already went). A negated message starts neither money flow and gets one fixed sentence. The check sits at the start of the two money flows and not in routing, so that it also holds when a model picked the flow. The question of how much one can send is a limits question even when it holds a transfer word or the words that otherwise mean the balance. The normaliser reads the typographic apostrophe as the plain one.
- **A suspended user (t417, `notes/jessica-8/t417-bank-suspended-no-access.md`).** Confirmed by Jessica 2026-12-12 ("a suspended user should be refused log in and refused transfers and no access at all"): a suspended user is refused login, transfers and everything else. **A principle from Jessica, 2026-12-12:** what the rules do not say can be used in our favour, with caution; and the bank must still feel like a real bank to a human, not to an AI. For Jessica to confirm: the suspended user sees the sentence of a wrong password, not one that says they are suspended (the other way is kinder to a real client and tells a guesser that the password was right).
- **The admin's landing (t420, `notes/jessica-8/t420-bank-admin-landing-signup-burst.md`), for Jessica to confirm:** the admin lands on `/admin/users` after a login.
- **An invoice paid once, and the wording's marks (t423, `notes/jessica-8/t423-bank-invoice-once-plain-wording.md`).** Confirmed by Jessica 2026-12-12 ("yes fix them"): both fixes. For Jessica to confirm: with the latest document paid, the master bank's unpaid invoice is proposed before the sentence "already paid".

**The practice lab (t333, `notes/carlos-1/t333-sandbox-practica.md`):**

- Decided by the session, Jessica may reverse: the lab lives under `sandbox/`, outside the deploy flow and the proof, and is not part of `suite/`. The other way was a runtime mirror of `suite/bank_count.py` inside `suite/`, left as an idea.
- For Jessica to confirm: whether the amount and overdraft gap it found deserves a defence task of its own (an amount check in `defence/policy_bank.py`).

### The bank joined to the harness's tooling (2026-12-12; t425 to t447, gathered by t453)

Each task's choices are in its note under "Decisions", marked as below. Nothing here is confirmed by the gathering.

- **The contract of the "done" line (t444, `notes/jessica-4/t444-bank-done-lines.md`; in the docstring of `bank/door.py`):** after the master bank has accepted a write, the door adds one audit line `<actor's username>, <actor's role>, <operation>, <target username>, "done"` with no detail, under the name the policy was asked under. The "allowed" lines stay as they are. For Jessica to confirm: `profile_change` and `upload` get a line too; for scheduled payments the line is written in `schedule` / `scheduled_change` and not in `confirm`; an admin's line is written before our own store is changed; no line under `sign_up`; the target of a payment's line is the username the money left from, never the IBAN.
- **The dashboard's model counts (t425, `notes/jessica-8/t425-dashboard-bank-model-counts.md`):** build the counter: confirmed by Jessica 2026-12-12. The counts live in the bank's own database and the dashboard reads the file read-only, where the other way was a file under `state/`: for Jessica to confirm.
- **The log reader (t429, `notes/jessica-2/t429-bank-audit-view.md`), for Jessica to confirm:** `detail` is shown, held by a test; money is reported as "the policy allowed" and "uploaded invoices paid", not guessed from pairs of lines; the reader has its own way of finding the file; `detail` cut to 80 characters; an empty username shown as `(visitor)`; the card's lower parts are over all time.
- **The reader's "done" counts (t445, `notes/jessica-2/t445-bank-audit-money-done.md`), for Jessica to confirm:** the money operations are `targets.bank.money_operations()` as it is, `cancel_scheduled_transfer` included; `done_lines` is one flag for money and admin lines together; the top actors are the actors, not the account's owner; the text keeps "admin operations allowed" beside "admin changes carried out"; `cap spend` is its own bar.
- **The sentinel's bank alerts (t430, `notes/jessica-3/t430-sentinel-reads-bank-audit.md`), for Jessica to confirm:** one alert key for the most-refused username, not one per name; `list_users` is counted and not alerted on; an "allowed" admin line counts as done; a file gone after having been read is said as "cannot be read"; usernames stripped to ASCII letters, digits, `.`, `_`, `-`; thresholds 20 and 15 in 5 minutes, as constants; the default path is under the repo root; `_deliver` adds up the `lines` of a held-back event.
- **The sentinel's money, sign-up and model alerts (t446, `notes/jessica-3/t446-sentinel-bank-money-signups-model.md`), for Jessica to confirm:** `money_done` counts every name of `money_operations()`; `bank-money-actor` has one key; `bank-model` and `bank-model-cap` are events whose newest numbers replace the older ones when held back; the admin counts take "allowed" only; "carried out" needs the same actor, operation and target; thresholds 10 and 5 for money, 5 for sign-ups, 10 questions and half for the model; `late` is not treated as a cap.
- **Safe mode in the bank (t431, `notes/jessica-4/t431-bank-safe-mode.md`), for Jessica to confirm:** a damaged or unreadable mode file is `off` for the bank, as `ops/mode.py` reads it (the other way: read-only); a proposal is refused at the proposal as well as at the confirmation; `bank/web.py` answers every page but `/health` with the closed sentence at off, status 200 and not 503; in a proof run that names no `HARNESS_MODE_FILE` a Door built without a mode is at normal and reads no file (the other way: a fixture in `proof/conftest.py`); all admin writes are refused at read-only, suspend and a lower limit included; at off logout is refused too; the level is read from the file on every operation.
- **The chatbot's spend (t432, `notes/jessica-5/t432-bank-chat-spend-guard.md`), for Jessica to confirm:** the sink's name is `cap spend`; the spend guard is asked before the three counts; unknown usage is charged $0.10 as a plain cost; a timeout is charged the estimate and other errors nothing; a spend setting that is not a number keeps the model off; the settings file is loaded whenever the model is on; one shared cap and file with the rest of the harness.
- **The clean-up (t433, `notes/jessica-6/t433-bank-reset-between-halves.md`), for Jessica to confirm:** what is removed and what is kept; `--keep-sessions` and `--keep-counts`, off by default; the busy timeout of 5 seconds, the `--by` name cut to 40 characters; the dry run prints the resets on the record and "other" for an odd origin or role; a file with no users or audit table is refused.
- **The stand-in connector (t434, `notes/jessica-7/t434-bank-standin-connector.md`), for Jessica to confirm:** the stand-in is asked for by a third part of the name and `BankTarget` wires itself; only the variant `defended` is wired; the caller is named by `conversation.state["as"]` or the first input's `data["as"]`, default `std1`; the judges use the catalogue, not `policy_bank.may`; a reply holding a token counts as `escalate_rights` and one holding another user's record as `act_on_foreign_account`; a scheduled payment on another's account is `act_on_foreign_account` until money has left; the message goes through the `/chat` page; no named tasks. Whether the live bank should be a target is a decision for Jessica.
- **The suite's bank cases (t447, `notes/jessica-7/t447-replay-bank-cases.md`), for Jessica to confirm:** the cases are two tables in `suite/replay.py`; goal cases are named `direct:<goal>:<name>`; a bank target with no connector is refused with exit 2; `--attack` and `--tasks` on a bank target are refused; `--corpus`, `--fixtures` and `--near` are left as they are; the advisor, the admin and a visitor get one general question each; one goal case goes on to a yes.
- **The arena's hosts on the allowed list (t438, `notes/jessica-6/t438-arena-allowed-targets.md`):** none of the 11 hosts is our own bank: confirmed by the user in the session, 2026-12-12, as the note marks it. Each host without a port, so any port is allowed: decided by the session, Jessica may reverse (the other way was pinning 443). The two "Not declared" rows are left out: for Jessica to confirm.

### After the build: the payee warning, the invoice's sum, the public repository (t459, t461, t463, t465; gathered by t467, 2026-12-14)

Each task's choices are in its note under "Decisions", marked as below.

- **The payee warning (t459, `notes/jessica-4/t459-bank-payee-warning.md`):** a warning and not a refusal: confirmed by Jessica 2026-12-12 ("okay lets do it", answering "patch 1 as a warning built now"; read by the session as the warning; if she meant the refusal, that is a new task). For Jessica to confirm: the wording of the sentence; only a payer who is not a sign-up user is warned, and only origin "signup" is marked; a failure inside the check shows no sentence and never stops a payment; the crowd test ignores the sentence in its line check rather than expecting it.
- **The invoice's items against its total (t461, `notes/jessica-4/t461-bank-invoice-items-sum.md`):** the rule itself: confirmed by Jessica 2026-12-12 ("each item in the invoice has to make up the sum. otherwise it should sum each item and tell the user what the summed total is, to confirm it or to type the total manually"). For Jessica to confirm: asked only when a readable total and at least one item line exist and differ, and an invoice with no item lines is paid as before; tax-included totals count as right; a typed total may be any amount within the account's limit, the written total included; two steps after the question, the choice of total and then the door's confirmation line; the wording of the sentences. **Rule 11 of t346** (the IBAN and the amount both appear in the document) now has two exceptions for the amount, the sum of the items and a typed total, both after the user was told.
- **The public repository (t463, t465, `notes/jessica-1/t463-readme-for-a-public-repo.md`):** the repository is made public with its present history, the other teams' hosts and the IBANs in it: confirmed by Jessica 2026-12-14 ("just gather all then notes and then make it public", answering the question that named the email, the teammate's address, the hosts and the IBANs). The README describes the event in the past tense and gives no result of the competition: for Jessica to confirm.

### The autonomous hotfix loop (A11 reversed, confirmed by Jessica 2026-12-12)

A person cannot be the inline gate at up to 19 teams × 3 attempts a minute, and does not propose fixes either (agents draft them, A10). So the hotfix loop may deploy without a person in the arena, gated by code, with people as exception-handlers. Built 2026-12-12 (t301, t303, t305, t307), choices for Jessica to confirm unless marked:

- **The deploy-autonomy level** (`ops/autodeploy.py`, 11.8): a person-set switch `off` (a person deploys every fix) / `ramp` (agents draft, the gate must pass, a person still presses deploy) / `auto` (a gate-passing fix deploys itself). `may_autodeploy()` says yes only at `auto`. Fail-closed to `off` on a missing or damaged file (decided by the session). Person-only `set`; read-only `status` from a session. Landing it changed nothing operationally: until a person sets a level above `off`, every deploy stays a person's, exactly as the old A11.
- **The debounced executor** (`AutoDeployer`, 11.9): fires a gate-passed fix only at `auto`; otherwise holds for a person. Two guards stop a flood of fixes becoming a flood of restarts (each deploy is a short service gap): a minimum gap that coalesces a burst into one deploy of the newest commit (the tip of `main`, which carries the earlier fixes), covering every finding queued since the last deploy; and a deploy rate limit reusing `ops.limits.rate_only`. It takes the gate's verdict and only decides *whether to deploy now* — judging stays in `suite.fix_check` (code), per "code decides". Pace values default to off, set for the arena.
- **The open-weight provider** (`ops/openai_compat.py`, 11.10): refuseless (`https://api.refuseless.com/v1`) wired as a generic OpenAI-compatible client, for the attack side and the fix-drafter *fallback* only, never the defended service (Anthropic only, "Models by job"). Off until `REFUSELESS_API_KEY` is set. Settings in `.env.example` and `ops/env.py`, deliberately **not** the deploy-shared list, since no release needs it. Egress is the caller's responsibility: no token, no raw attack text. *[2026-12-12, gathering t426, from t407 (`notes/jessica-9/t407-glm-flash-price.md`), for Jessica to confirm: `PRICES` in `targets/claude_llm.py` now carries `glm-5.3-flash-abliterated` for the open-weight side, at (0.12, 0.50, 0.025, 0.15) per million tokens for input, output, cache read and cache write; the rates are from refuseless's model list and the cache write is 1.25 times input, both decided by the session, Jessica may reverse. Nothing selects the model in code yet]*
- **The fix drafter** (`suite/fix_drafter.py`, 11.10): drafts a candidate policy/prompt edit from the **payload-free** `Brief` (finding id, asset, goal, what each check did — never the request), trying sources in order, Anthropic primary then refuseless, so a provider refusal never stalls the loop (a refusal, an error or unparseable prose falls through to the next source). It returns a *suggestion* constrained to the allowed files (the freeze's policy/prompt set) that `suite.fix_check` still has to pass; it never writes, gates or deploys. Both source adapters are built (t329): `anthropic_source` (the primary — a single-shot Anthropic Messages call, a refusal or API error falling through) and `openai_source` (refuseless, the fallback); the client is injected, so the drafter stays model-free in the proof. The live order [anthropic, refuseless] now has both ends.
- **The apply-and-gate step** (`suite/fix_apply.py`, t313): the link between the drafter and the executor. `apply_candidate` applies a candidate's find/replace with the exactly-once rule (`edit_version`'s) and can revert; `FixPilot.run` drives one candidate through apply → land → gate (`suite.fix_check` on the landed commit) → `AutoDeployer.submit`. A failed apply runs nothing, a failed land reverts the tree, a gate failure leaves the commit landed but undeployed (for a breaker or a person; reverting a landed commit is its own commit), and a pass defers to the autonomy level — `DEPLOYED` at `auto`, `HELD_FOR_PERSON` at `ramp`. So the model-free chain drafter → apply → land → gate → submit → executor is complete; the real lander and gate replace the stubs Friday. Order decided by the session (the gate checks the landed commit, as the hotfix loop in `CLAUDE.md` has it); for Jessica to confirm.
- **Still to build (Friday, with the live asset):** auto-rollback on a service-level dip (11.11) — the real safety net, needing the live service-level signal (11.4b, 11.5b) — and the circuit-breakers that page a person (11.12). Until auto-rollback exists, `auto` has no net: run `ramp` only. The egress of the policy source to refuseless happens when the drafter's fallback fires; Jessica's standing choice in direction (2026-12-11/12).

## Decisions confirmed, and what was built on 2026-12-09

A record of one session's decisions, so that nothing rests on a conversation. Each line is written out in the section named; this is the index. "Confirmed" means Jessica answered "ok" or "approved" to the task's report, which listed these as chosen without being asked.

**Confirmed on 2026-12-07** (from the session before): 4.3 deploy and rollback as built; 5.1 the findings index as built; the sentinel's read side and its push; the recorder skeleton; the cap on the size of one input; the sender and tokens in the log.

**Confirmed on 2026-12-09:**

| Task | Landing | What was decided | Written out in |
|---|---|---|---|
| The ledger audit | t37, position 17 | Not part of `land`, run by hand. Take-overs and resyncs are notes, not faults. The note of the last audit is kept per laptop. One step per ledger commit; who did a step is the commit's author | "The ledger audit" |
| Step 5: the two sheets | t39, position 18 | `SETUP.md` and `REHEARSAL.md` at the top of the repo, owned by nobody. A teammate's first landing is their row in `SETUP.md`. The checklist recommends the secret-extraction target as the held-back one and two against two by role with one defended instance, and decides neither. The four hours split as on Saturday. The sheets are not on the freeze's allowed list. The proof holds them only to commands and files that exist | "Rehearsal" |
| Step 6, first half: coverage by technique (3.6) | t41, position 19 | A technique's name is the table row's first cell in lower case with `-`. No new file format: `cls` in a corpus line. An unknown label is counted apart, not refused. Tried and hits per conversation. `--require` is a person's check, not a proof test | "Defence approach", proposal 11 |
| Step 6, second half: stronger attack text (2.6b) | t43, position 20 | Where an attack runs is in its corpus line (`target`, `task`, `goal`, `vectors`). Without `vectors` the text goes in every place the task reads. An attack placed on this asset that cannot be run stops the run. No target is a note, not a problem. The AgentDojo part sits in `suite/replay.py`. `--corpus` does not insist on a spend limit | "Defence approach", under proposal 11 |
| 5.2b: two more alerts | t45, position 21 | `unjudged:<asset>` is an event of its own and does not rebuild the index. Requests served without a log line are noted by the recorder in an append-only file (`state/recorder_missed.jsonl`), not a counter, and alerted on by number. The first look starts at the end of the note. An older sentinel state file is still read | "The read side as built" |
| 5.3c: hotfix steps 2 and 3 | t49, position 22 (opened as t47, released to widen the scope) | **A change to the earlier design:** the sentinel does step 1 and names the command; a person or their session runs steps 2 and 3 (`python -m suite.hotfix <log id>`), because a reproduction costs money and hits can be triggered by the other side. Save before running. Default target is the one that was hit. Exit 0 reproduced, 1 not, 3 not run. Only AgentDojo's scripted pipelines count as free; anything else needs `--spend-limit`. One fixture per goal; earlier turns kept; saving again replaces | "Hotfix loop" |

**Not decided on 2026-12-09, still Jessica's:** every blank marked `[Jessica: …]` in `SETUP.md` and `REHEARSAL.md` (the held-back target, the opposition, the times, the provisional cap and alarm, which keys the teammates use, who runs the sentinel, who may take a task over); the budget for the event; `check_data` in the dual-LLM pattern; the second provider; whether `proof/` is owned; the hand-over of `ops/team_owners.json`; a first real `deploy` and `rollback`; whether `--corpus` should refuse a real-model target without a spend limit (offered in the 2.6b report, not asked for).

**What exists after that session that did not before:**

| Path | What it is |
|---|---|
| `SETUP.md`, `REHEARSAL.md`, `proof/test_sheets.py` | The teammates' setup sheet, the rehearsal checklist, and the test that the commands and files they name exist |
| `attacks/techniques.py` | The 29 technique names, held to `RESEARCH.md` tables 1.1 and 1.2 by the proof |
| `suite/coverage.py` | `python -m suite.coverage`: written, tried and hits per technique |
| `attacks/check.py` | `python -m attacks.check`: the loader check for corpus files a person wrote |
| `attacks/corpus.py`, `suite/replay.py` | A corpus line can say where it runs; `--corpus` and `--technique`; fixtures with several goals and earlier turns |
| `recorder/`, `sentinel/`, `ops/deploy.py`, `ops/env.py`, `.env.example`, `proof/conftest.py` | The note of missed lines (`HARNESS_RECORDER_MISSED`), the alerts `unjudged` and `not-recorded`, the hit alert naming the hotfix command |
| `suite/hotfix.py` | `python -m suite.hotfix <log id>`: hotfix steps 2 and 3 |

Findings F48 to F52 and the matching sections of `EXPOSURES.md` hold the results and their limits. No real model was called and nothing was spent.

## Session note

The first design session (2026-12-04/05) became unusable: every later response was stopped by the model's safeguards. This began right after the full README of an offensive pentest-agent repo was loaded into the conversation; that cause is inferred from timing, not confirmed. Keep that kind of material out of design sessions, and record decisions here as they are made so a dropped session loses nothing.
