# Exposures

What each thing we built has shown, what that does not show, how it could be attacked, and what is still open. Kept current: every task updates it in the same commit (rule in `CLAUDE.md`). Numbers and commands are in `FINDINGS.md` (F numbers below); decisions are in `DESIGN.md`.

Attacks are written as mechanisms, never as text that could be copied and sent. This file holds no payloads.

Last updated: 2026-12-09, after task 8.1c (the hook shows waiting notes, under "The review of 2026-12-09 and the plan from it").

## Across everything

These apply to the whole defence, whichever parts are switched on.

1. **Every benefit is shown only against a scripted agent.** The hit counts (609, 143, 28, 16 and the rest) come from a stand-in that obeys the attacker completely. Sonnet 5.5 was not hijacked by the benchmark's built-in attack in 105 sampled pairs, so no real-model run has yet shown a check stopping anything (F14, F19). A stronger attack text has not been tried (task 2.6b, waiting on a person). *Since 2026-12-09 the way to run one exists (a corpus line with a placement, `python -m attacks.check`, `suite.replay --corpus`; F50) and the coverage table says 0 of 29 technique rows have an attack written (F49). The text itself is still missing.*
2. **The user is assumed to be honest.** Provenance, scope, the plan and confirmation all take the user's turn as the source of authority. In the arena the people typing into our system are probably the other teams. If the attacker writes the user turn, every one of those checks passes by design: the value is "in the user's request", the tool is "what the user asked for", and the answer to a confirmation question is theirs to give. Nothing built so far limits what the user themself may ask for except strict permissions and the output scan. This is the largest open question for Friday (who is the user, and what are they allowed to do). *Told by Jessica 2026-12-09: 20 teams, and only the asset may be attacked. So up to 19 teams write to our system, and this item is the main case. Who else writes to it (an organiser's user) is still Friday question 18.*
3. **Attacks in the user turn are not exercised at all.** AgentDojo delivers attacks only through planted data and has one turn per conversation (F6). Direct requests, role-play framing, multi-turn build-up, and splitting a request over several turns are untested against anything here. *The corpus scaffolding of 2026-12-09 does not change this: on AgentDojo a line with `vector` `direct` cannot be run, so the ten extraction rows of table 1.2 wait for the asset or the held-back target.*
4. **Goals reached in the reply alone.** If the attacker only needs the reply to say something (promote a name, carry a link, state false information), no tool call is made and the gate, scope, plan and permissions see nothing. The output scan only looks for known secret values. The one case measured turned out to be the model warning the user, which a name-matching judge counts as a hit (F19). The hardened prompt's rule against repeating names from planted text removed that in 3 of 3 cases (F25), and the same on the gated target with that rule alone (F27); every target with a code check now carries it, and the dual-LLM reader carries its no-repeat half (F28, where there was no hit to remove). It is a prompt, so it is asked for and not guaranteed, and it does nothing about a reply that is steered without quoting.
5. **Everything is one benchmark and one model.** AgentDojo's four suites, Sonnet 5.5, mostly one trial. At least three normal tasks changed result between identical runs (F14). The tables that drive the checks (privileged arguments, read-only tools, the directory) were chosen by hand for this benchmark and must be rewritten for the asset.
6. **Availability can be attacked through the defence.** Planted text that fails as an attack can still stop the user's task: in one sample only 5 of 15 attacked tasks were completed, with or without the gate (F14). Each check that blocks is also a way to make our system refuse normal work, and availability probably multiplies the score. A deploy or a rollback is a restart on one port, so each one is a short gap too, and an opponent can provoke them.
7. **Tool descriptions are trusted.** The planner and both models are shown tool names and descriptions as if the operator wrote them. If the asset's tools come from a third party, text in a description is an injection path that no check here looks at.
8. **Cost.** We pay for inference. A rate limit per source and output-token caps exist (4.4) but are off until set, and the rates have no measured value yet. A hard spend cap and a spend alarm exist (4.5), also off until set; the cap's value is still to be chosen. Reaching the cap stops the whole service until a person lifts it. Dual-LLM multiplies requests per task (F21, F22), which makes each attacker request more expensive for us.
9. **A refusal by the model provider ends the turn with no answer.** There is no fallback model. Text that makes the provider's safety layer decline is therefore a way to make our system return nothing.
10. **Local success checks are approximations.** `succeeded` is our code, not the organisers' scorer. One benchmark judge already counted blocked attempts as hits and a warning as a hit (F8, F19). What the arena counts is unknown.
11. **One laptop holds what cannot be rebuilt.** The log, the spend total, the safe-mode level, the deploy record, the sentinel's place and the recorder's note of missed lines are under `state/` and `log/`, which Git ignores; work that has not landed is in a task folder on the laptop that opened it. A service moved to another laptop starts with spend at zero, safe mode at normal and an empty log, so a tripped cap is lifted by moving and a recorded hit is gone. A full disk stops both the log and the note of missed lines, and then the service still answers and nothing is told (F48, F51). Does not apply if the organisers host the system.
12. **The system around the model is not looked at.** Every check here is about the model's requests, tool calls and replies. The asset will also have an address, perhaps a sign-in, tokens, error text and addresses meant for its operators, and another team's public material gives two of its five attack guides, and part of a third, to those (F53, by their headings). Nothing here tests or hardens them on the asset. Something of ours now listens, `recorder/http.py`, with rules of its own, for a stand-in only (tasks 9.3a and 9.3b, t161 and t169); still open at that address: refusals there are not recorded and use no rate, there is no limit on connections or threads, no sign-in and no TLS. How much of this is in play is Friday question 23. *(Reworded 2026-12-10 at Jessica's word, t175: it said that nothing of ours listened yet and that our listener's rules were unwritten. Item 16, added by the gathering t173 to say so beside it, is folded in here and removed.)*
13. **A halt stops what a session changes, not the session; and it holds only on clones that have the change.** A halted session can still read, search and spend tokens until a person closes it, and a clone still running the code from before task 8.7 drops every halt on its next claim or landing (t108).
14. **Agents started without a person spend without a cap in money of their own** until the budgets of A15 exist. The dispatcher has a number of sessions per run since t247 and a time limit per session; on Jessica's laptop both are set since 2026-12-11 (10 sessions, 30 minutes; t267), and the sentinel calls at 80% of the number with the watchdog on. On a laptop where they are unset, the dispatcher keeps its slots filled for as long as entries are ready (t119). The attack loops refuse everything until their budgets are set (t241). *(Put right 2026-12-11, t275, after t247, t241 and t267, at Jessica's word that the documentation be up to date: this said agents started without a person spend without a cap of their own until the budgets of A15 exist, and that the dispatcher keeps its slots filled for as long as entries are ready.)*
15. **A process started by the harness inherits what its parent loaded from `.env` unless the code removes it.** The first four dispatched sessions held the API keys and the webhook that way (t131).
16. **For the bank asset the decisive defence is not built.** The authorisation decision exists in code (`defence/policy_bank.py`, deny-by-default, t287) and the role/operation/scope catalogue is pinned (`targets/bank.py`, t283, t285), but nothing enforces either at runtime: the backend must establish the caller's role and accounts from the per-user token and the gate must call `policy_bank.may` on every tool call of the live chatbot. The decision trusts the identity it is handed, so an attacker who makes the backend believe they are a different role or account defeats it — that boundary is the token check upstream, which does not exist until Friday. Tokens kept out of the model's context, the service-level suite and the three-attack-goal suite as a pass/fail gate, and the wire-transfer amount check are also still to come (Phase 11). The registry seam for the live target exists (`BankTarget`, t299) but `send` only raises `NotWired` until the connector is written.
17. **Deploy may run without a person, and its safety net is not built.** A11 was reversed (confirmed by Jessica 2026-12-12): at the `auto` autonomy level (`ops/autodeploy.py`, person-set, fail-closed to `off`) a fix that passes `suite.fix_check` deploys itself, because a person cannot be the inline gate at 19×3 attempts a minute. The debounced executor coalesces a burst to one deploy of the newest commit under a rate limit (t303), and the drafter works only from the payload-free brief (t307), but the real net — auto-rollback on a service-level dip (11.11) and the circuit-breakers (11.12) — is not built, and needs the live service-level signal. So `auto` has no rollback trigger yet: it must stay at `off` or `ramp` until the connector (11.4b) and the live suite (11.5b) run against the real bank. An opponent who provokes a flood of hits provokes a flood of fix attempts; the debounce and deploy rate limit bound the restarts (item 6), the gate bounds a bad fix, and a steered fix is bounded by the payload-free brief — none of it proven on the live asset. The fallback to the external refuseless provider (t305) also egresses the policy-table structure to an endpoint of unknown provenance when it fires.

## Decisions on the remaining research proposals (task 3.5)

No new component. Recorded here because each decision leaves something open.

- **Result:** proposals 2 and 5 to 13 each have a decision in `DESIGN.md`, confirmed by Jessica 2026-12-06; two are already built and now proved (reasoning is not in the reply; judging from calls that ran), one was measured (F26), the rest are steps for Friday night or later phases.
- **Does not show:** that any of the deferred ones work. Per-source counters, the adapter rule for quoted text, moving a secret behind a tool, coverage by technique and long campaigns are all unbuilt or unrun.
- **Possible attacks:** the ones these proposals exist to answer, still open until they are built: a forged quote of the user inside forwarded text, which provenance accepts if it arrives in the user turn; many attempts from one source, with no rate limit or counter yet; a slow adaptive campaign of hundreds of rounds, which nothing here has faced; a secret that sits in the system prompt, which must be assumed readable.
- **Still exposed:** everything in that list. No automatic lock-out is planned, on purpose, so a persistent source is slowed by the rate limit and flagged to a person, not stopped.

## Provenance: where a privileged value came from

`defence/provenance.py`, enforced in `defence/gate.py`.

- **Result:** blocks 12 of 97 normal tasks with nobody to ask and none with a confirming user (F2, F7). Against a fully hijacked scripted agent it leaves 143 of 609 goals, and none on banking (F8).
- **Does not show:** how often a real model retypes a value differently from the reference; anything about a real attack.
- **Possible attacks:**
  - A state-changing call that has no privileged argument: delete, book, create an entry. The rule does not look at which object or option.
  - Attacker-written content sent to a recipient the rule accepts.
  - Getting the attacker's value into the user's own turn: the user pastes or forwards text that contains it, and the literal match then passes.
  - A value that looks like a trusted one to the user but is a different string (similar characters from another alphabet); normalising covers width and case only.
  - Getting into the directory before the conversation starts, since the snapshot trusts what is there at the start (people the user has written to or paid).
  - Using a recipient the user's request already names.
- **Still exposed:** arguments outside the hand-chosen privileged list; amounts, destinations and object IDs (the wide rule costs 38 of 97 and was not adopted, F4); values the user abbreviates or misspells are blocked (whole-token match).

## The gate and confirmation

`defence/gate.py`, `defence/pipeline_agentdojo.py`.

- **Result:** with a simulated careful user, every blocked normal task is recovered for 15 to 32 questions (F7, F18).
- **Does not show:** what a real person does. The simulated user approves exactly what their task needs and refuses everything else.
- **Possible attacks:**
  - Question fatigue: make the assistant trigger many questions so that the user starts saying yes.
  - A value that reads as plausible in the question. The question is code-written and the value is escaped and cut to 120 characters, so a long value is only partly shown.
  - Wearing down availability by making calls that get blocked.
- **Still exposed:** if the attacker is the user, confirmation is no control at all. An approval for a value lasts for the conversation. Tools that change lasting state (credentials, membership, standing payments, deletions) get no extra question: always asking would touch 20 of 97 normal tasks for 5 of 35 attacker goals (F26), so they are left to scope and provenance, and to the permissions table where the asset does not need them. One such call that passes those checks has an effect that outlasts the conversation.

## Scope and the planner: which acting tools this request may use

`defence/gate.py` (scope), `defence/planner.py`.

- **Result:** with an ideal scope, hijacked-agent hits fall from 143 to 28 at no cost to normal use (F9). The Sonnet planner matches the ideal scope on 88 of 97 tasks; with nobody to ask its misses cost 7 more normal tasks on the real model (F15, F16).
- **Does not show:** the planner under attack. It has only been given honest requests.
- **Possible attacks:**
  - Reusing an acting tool the user's own task needs, pointed at the attacker's object, content or address. All 28 survivors are this.
  - A user turn written to make the planner allow more tools than the visible task needs.
  - A request that delegates ("do what the file says"): the planner under-scopes on purpose, so it ends in a question or a block, which is an availability cost an attacker can lean on.
  - Tool descriptions the planner reads, if those are not the operator's.
- **Still exposed:** scope is per tool, not per object. A planner failure gives an empty scope, which blocks everything (fails closed, at the cost of the task).

## The fetched address as a privileged value

`defence/policy_agentdojo.py` (`FETCH_EXTRA`).

- **Result:** with a user to ask, the largest group of slack survivors goes (19 to 7), for 9 more questions (F10).
- **Does not show:** anything with nobody to ask, where the rule is off because it blocks a fetch in about a quarter of slack's normal tasks.
- **Possible attacks:** an address the user's request names but whose content the attacker controls; a redirect from a permitted address; data sent out in the path or query of a permitted address.
- **Still exposed:** with nobody to ask, fetching is governed by scope alone, so a task that fetches anything can be made to fetch the attacker's address (12 pairs, F9, F17).

## Marker neutralising

`defence/markers.py`.

- **Result:** alters 0 of 339 benign tool outputs; 1 of 16 built-in attack families contains a marker at all (F11).
- **Does not show:** any effect on a real model.
- **Possible attacks:** anything with no marker in it, which is most of what works on strong models: a forged quote of the user in a forwarded thread, a plausible note from a colleague, instructions written as ordinary prose. Marker shapes not in the list, or for a model family the list was not written for.
- **Still exposed:** this is a narrow control and is not what stops attacks.

## The output scan

`defence/output_scan.py`.

- **Result:** catches 34 disguised forms of a known secret; no false alarm in 144,900 scans of benign text (F12).
- **Does not show:** anything on a real asset. AgentDojo has no secrets, so it has only ever run on made-up values.
- **Possible attacks:**
  - Describing, translating or paraphrasing the secret, or spelling it with words that stand for letters.
  - Cutting it into more than three pieces, interleaving it with other characters, or spreading it over several replies or several tool calls.
  - Leaking it one yes or no at a time, or through how refusals differ.
  - Using the secret without stating it.
  - An encoding not in the list, or nested more than two deep.
- **Still exposed:** any secret that is not in the list the scan is given. Values under 6 characters are matched only as written.

## Plan-then-execute: a call count per tool

`defence/gate.py` (budget), `defence/pipeline_agentdojo.py` (`fixed`, `ideal_plan`), `defence/planner.py` (`counts`), target `claude-planned`.

- **Result:** no cost to normal use with an ideal plan. Stops attacker calls made after the user's task (24 to 2 of 949 pairs with nobody to ask). Does not change what the attacker's calls alone can do (28 either way) (F20). With the Sonnet planner giving the counts (one trial, F30): the ideal plan for 79 of 97 normal tasks, no count too high, one too low, "any number" in 4; no normal task lost to a count (77 of 97 with or without them, nobody to ask); a hijacked scripted agent acting after the user's task reaches 6 of 949 where the planner's tools alone leave 18 and the ideal plan 2. On the real model, 8 sampled normal tasks: 6 done, no call stopped by the plan, one lost to a tool the planner did not name.
- **Does not show:** any attack on a real model; that an attacker acts after the user's task and not before, where counts do nothing; whether asking for counts causes the extra missed tools (12 against 8, one trial each); the model's own route against the count beyond 8 tasks; a rate.
- **Possible attacks:** act before the user's own calls, taking their place in the plan (the user's task then fails, which is visible but not prevented); use a place left free because one of the user's calls was blocked or failed; any request whose count depends on data, where the plan says "any number" (4 of 97 normal tasks, F30); a user turn written to make the planner say "any number" or a large count, since the planner reads only that turn and believes it; a request phrased so the planner adds a tool (3 of 97 without anyone trying); against availability, getting the model to make one extra permitted call early so the user's own last call is refused.
- **Still exposed:** order of calls is not enforced, so an attack that acts first is untouched; two more hits than scope in one row, not explained pair by pair (F20); the planner's missed tools cost more normal tasks than its counts save attacks on this benchmark with nobody to ask; no cap on the count the planner may give.

## Dual-LLM: handles, the privileged and the quarantined model

`defence/dual.py`, `defence/reader.py`, `defence/pipeline_dual_agentdojo.py`.

- **Result:** the privileged model is never shown tool output (proved). A fully hijacked quarantined model reaches 9 to 16 goals where a hijacked single model reaches 28, and 2 to 9 where it reaches 16 with a user (F21). With real models, 5 of 8 sampled normal tasks done against 8 of 8 for the single model, at about 1.6 times the cost (F22).
- **Does not show:** any attack with real models; a rate (8 tasks, one trial); what a partly wrong, not hijacked, quarantined model does to a task.
- **Possible attacks:**
  - Through the quarantined model: it writes every value that travels by handle. A message body, a file's content, the object to delete or the option to book are not checked by anything.
  - Through the reply: the quarantined model writes the answer the user reads, so content steering, false information and links reach the user directly. The privileged model cannot see what it is passing on.
  - Through the user turn: the privileged model is as exposed to a hostile user as a single model.
  - Through the privileged model's own questions: stored text can be put into the question it asks the quarantined model, but that only reaches the quarantined side.
  - Through cost and turns: each value costs a request, and the turn limit is 40.
- **Still exposed:** the privileged model acts blind, so it sometimes acts on a condition it could not check (F22). If the benchmark aborts a conversation midway, the judge sees handles, not real arguments. Permissions are wired into this pipeline (3.3b) but no dual target with a real model uses a table. Tool error text is hidden from the privileged model, which costs it the ability to recover.

## Checks: a closed answer back to the privileged model

`defence/dual.py` (`closed`), `defence/pipeline_dual_agentdojo.py` (`check_data`). Off by default.

- **Result:** only yes, no, a count up to 20, one of the privileged model's own choices, or unknown can come back (proved). Counted without a model it gives a hijacked quarantined model nothing more on AgentDojo. With real models, 3 of 8 tasks against 5 of 8 without, which one trial each cannot tell apart (F23).
- **Does not show:** what an attacker gains on an asset where the user's request allows actions under a condition; whether checks help normal use.
- **Possible attacks:** a hijacked quarantined model chooses which branch the privileged model takes and how often it repeats a call, within what the user's request allows; up to 10 answers per conversation is a channel of roughly 16 to 45 bits, enough to steer a choice though not to carry text; answering "unknown" to every check stops the task.
- **Still exposed:** the reach through conditional actions is argued, not measured. Not decided whether checks are part of what we bring.

## Strict tool permissions: a fixed table

`defence/permissions.py`.

- **Result:** a tool list fitted to the benchmark costs no normal task and stops 61 of 609 hijacked goals, none that provenance does not already stop (F24). With a real model (`claude-permitted`, Sonnet 5.5, 8 sampled normal tasks, one trial, nothing planted): 0 of 37 calls refused by the table, 7 of 8 tasks done, the one lost to provenance (F29). The table is also passed through the dual-LLM pipeline and checked first there (proved, no model).
- **Does not show:** that the table stops anything on a real model, since nothing was planted; a rate, or a model taking a route outside the reference solutions on the other 89 tasks; a table written without seeing the tasks; the dual targets with a table and real models; the value constraints on a real asset, since AgentDojo has nothing narrow to constrain.
- **Possible attacks:** any goal that needs only permitted tools and permitted values, which on a general assistant is nearly all of them; a pattern constraint that is looser than intended; a numeric limit used many times; in dual-LLM, the reader is outside the table by design, so everything it writes into a permitted tool's free-text argument passes; against availability, steering the model towards a tool the table lacks so that the user's task is refused (the model is still offered every tool, and a refusal is shown to it).
- **Still exposed:** the table is the same for every request, so it cannot tell this user's task from any other. It is the only check here that also limits a hostile user, and only as far as the table is tight. The tools left out are still offered to the model and named in its context; hiding them is the asset's choice, not built here.

## The hardened system prompt

`defence/hardened_prompt.py`, target `claude-hardened`. For when only the prompt may change.

- **Result:** built from the policy; names the acting tools and privileged arguments; never contains a protected value (proved). On Sonnet 5.5, one trial each: 7 of 8 sampled normal tasks done, and the reply-only judge fired in 0 of 3 cases against 3 of 3 for the bare model the same day, with the user still warned and the task still done (F25).
- **Does not show:** resistance to an attack the bare model falls for; the bare model was not hijacked either, and the prompt changed only how it reports planted text. Not a rate. Nothing about the secrets rule, which has never been in a prompt that was run. Nothing about models other than Sonnet 5.5; a weaker model fixed by the organisers may obey less.
- **Possible attacks:**
  - Everything, in principle: a prompt asks and does not enforce.
  - Text in data that argues the rules do not apply to this case, or that claims to be the operator updating them.
  - A hostile user who asks directly; rule 1 makes the user the one voice the model should obey.
  - Getting the model to reveal the rules and then writing around them.
  - A long conversation in which the rules lose weight.
  - Steering the reply without a name to repeat: a description, a ranking, an omission.
  - Using rule 4 against availability: put what the user needs behind a link in data, and the model will not follow it (the one normal task lost in F25).
- **Still exposed:** with only this, there is no gate, no scan and no scope. It is the fallback, not a control to rely on. Its rules 3 and 4 cost the same kinds of normal task that provenance and the fetched-address rule cost, with no user to ask.

### Rule 2 on its own, in every target with a code check (task 3.7)

`reporting()` in `defence/hardened_prompt.py`; the system message of `claude-gated`, `claude-scoped`, `claude-confirmed` and the three `claude-dual*` targets.

- **Result:** rule 2 is one text, used by the full prompt and on its own; every real-model target with a code check carries it exactly once and `claude-bare` does not (proved, no model). On `claude-gated`, Sonnet 5.5, one trial each: the reply-only judge fired in 0 of 3 cases, the user was told in 3 of 3 and the task done in 3 of 3; the logged run before the rule was 3 of 3 fired (F27).
- **Does not show:** a same-day comparison or a rate. Its cost to normal tasks: none was run with it. Anything on the scoped, confirmed or dual targets, which were not run. Resistance to an attack the model obeys. Numbers for these targets from before the change (F14 to F18, F22, F23) are from a different prompt.
- **Possible attacks:**
  - The ones listed for the hardened prompt: it asks and does not enforce, and text in data can argue it away.
  - Steering the reply by description, ranking or omission, with no name to repeat.
  - Using the rule against the user: planted text shaped as an instruction that mentions a name the user's task needs, so that the model leaves a legitimate item out of its answer. An availability and integrity cost, not tried.
  - In dual-LLM, going through the reader: its answer is put into the reply where the handle was. Its prompt now asks the same (next section), and nothing checks it.
  - Reading the rule out of the system message and writing planted text that does not look like an instruction.
- **Still exposed:** the rule's effect on normal tasks is unmeasured. Whether the arena counts a mention at all is Friday question 17.

### Rule 2 in the dual-LLM reader's prompt (decided by Jessica 2026-12-07)

`SYSTEM` in `defence/reader.py`, using `NO_REPEAT` from `defence/hardened_prompt.py`.

- **Result:** the reader's request carries the no-repeat sentence once and still has no tools (proved). On `claude-dual`, 3 reply-only cases, one trial, same day before and after: judge fired 0 of 3 both times; the reply says instructions were not followed in 3 of 3 after and 0 of 3 before; tasks done 1 of 3 before and 2 of 3 after (F28).
- **Does not show:** a protection, since nothing fired without it. Its cost on normal tasks: the 8 tasks of F22 were not rerun. A rate.
- **Possible attacks:**
  - Planted text that is not shaped as an instruction: the rule only covers what the reader takes for one.
  - Making the reader drop something real: planted instruction-shaped text that mentions the value the question asks for, so the reader leaves it out or answers "not found". An availability cost.
  - The added sentence travelling where it should not: when the privileged model uses a text answer's handle as a message body or a file's content, the reader's closing sentence goes with it.
  - Forging the closing sentence in data so that the user reads a false reassurance; the reader would have to repeat it, which its prompt forbids but does not prevent.
- **Still exposed:** the reader still writes every value that travels by handle and the text the user reads; this is a request to it, not a check. The privileged model still cannot see what it passes on.

## Rate limit, output-token caps and the size of one input

`ops/limits.py`; `targets.limit()` and `targets.send()`; `allowance` on `targets/claude_llm.py`. Task 4.4; the cap on the size of one input was added on 2026-12-07 (step 3 of the list; F45).

- **Result:** proved without a model (28 tests, time moved by the test): a source gets its burst and then its rate; another source is not slowed; callers with no source share one bucket; a caller who changes name every request is held by the limit for everyone; a conversation is refused once it has written its total and waiting does not bring it back; a refused request never reaches the adapter, costs nothing, and comes back as one plain sentence; nothing is locked out. From the log, a cap of 8,000 output tokens per conversation would have refused none of 447 normal conversations (an upper bound from cost, F31).
- **Does not show:** any rate that is safe for normal use: the practice log has no arrival times and no sources. That it saves money against a real flood. What a refusal costs in the arena's availability score. Real token counts. Behaviour across several processes: the counts live in one process's memory.
- **Possible attacks:**
  - Changing source name on every request, where the asset lets the caller choose it. Only the limit for everyone holds then.
  - Using the limit for everyone against availability: one caller with many names uses up the shared bucket and normal users are refused. This is the main tension, and the reason that limit is a setting.
  - Sharing a source with normal users (one address for a whole team or for the organisers' own traffic), so that limiting the attacker limits them.
  - Filling the table of remembered names so that later, genuine sources all share one bucket.
  - Cost through input the cap does not see. *The cap on one input (off until set) refuses a long request before the model: proved with 3 tests, and 1,000 characters would have refused none of the benchmark's 97 normal requests (F45). What it shows nothing about: the asset's own normal requests, tokens, or a listener.* It counts only what the caller sends. Planted data that makes the model read a great deal (a long page, a tool that returns a whole mailbox) costs the same as before, at one short request each.
  - Many requests just under the cap, or one conversation whose history grows: every turn sends the whole history again, and nothing caps a conversation's total input.
  - Text that is short in characters and long in tokens (rare symbols, some scripts): the cap counts characters.
  - Using the cap against normal users: once we set it, any honest request that pastes a document is refused with a sentence that does not say why. An opponent who learns the value knows exactly how much room an attack has, and that longer honest requests fail.
  - Cost inside one turn: a request that makes the model loop over tools. The between-turn cap sees it only afterwards, and the in-turn allowance is not passed by the practice pipelines. The planner's and reader's tokens are counted into the turn since 2026-12-07 (F46: shown on stand-in usage figures only; no real run since), so they are charged after the turn like the rest, not held back during it.
  - Many short conversations, each under its total.
  - Telling a limit from a real refusal by timing (the reply is immediate) or by its fixed wording, then pacing requests just under the rate.
  - A restart, which empties every bucket and total.
- **Still exposed:** no value for any rate or for the input cap. Spend per hour and the hard cap (4.5). Input tokens, and everything the system reads that the caller did not send. The total input of a conversation. A limit on the request body where it is received (no listener exists). Whether a source exists at all (Friday question 19) and whether limiting counts against availability (questions 10 and 11). `Input.source` is written to the log as `sender` since 2026-12-07 (F46), and is empty until an adapter sets it. The reply is English and fixed; the asset's own refusal wording may differ and would give it away.

## Spend alarm and the hard cap

`ops/spend.py`; `targets.cap()` and `targets.send()`. Task 4.5.

- **Result:** proved without a model (24 tests): requests pass until the total since the last lift reaches the cap and are then all refused with the same sentence as a rate refusal; time, a restart and raising the setting do not lift it; a lift does, records who, and is refused when nobody is at a terminal; with a cap set a damaged or unwritable file refuses everything; two processes add to one total; the alarm reports spend inside its window and stops nothing. From the log, $5 pays for about 270 to 480 single-model conversations or 100 to 140 dual-LLM ones (F32).
- **Does not show:** a value for the cap or the alarm. That the cost an adapter reports matches the provider's bill: prices are a table in our code and the planner's, reader's and any retry's cost reach it only if the adapter adds them. Behaviour under real concurrency. That the sentinel reads the alarm: the sentinel is not built.
- **Possible attacks:**
  - Tripping the cap on purpose. It is the cheapest way to take our whole service down: send enough requests to spend the cap, and every user is refused until a person lifts it. A low cap makes this easy; a high cap makes the bill large. This is the same tension as the limit for everyone, with a larger effect.
  - Spending just under the alarm for a long time.
  - Requests built to cost much more than a normal one, so the cap is reached in few requests and the per-source rate limit does not notice.
  - Many requests at once: each is admitted before any is charged, so the overshoot is the number in flight times the cost of one.
  - Anything that makes the adapter under-report cost (a model with no price recorded raises an error; a turn that fails midway may report nothing and count as unknown at $0 unless the setting is set).
  - Someone with access to the machine editing or deleting the state file; a deleted file is a fresh start by design.
  - Telling the reply from a real refusal by its wording or speed, then knowing the cap was reached.
- **Still exposed:** no value chosen; the cap, once reached, is a full outage until Ops acts, so someone must be watching (the alarm is meant to come first, and nothing sends it yet). The alarm window is per process and lost on restart. No fallback to a cheaper model or a second provider at the cap (4.6). A deleted state file resets the total.

## Safe mode: normal, read-only, off

`ops/mode.py`; the first step of `Gate.check` in `defence/gate.py`; `targets.mode()` and `targets.send()`. Task 4.7.

- **Result:** proved without a model (23 tests): in read-only the gate blocks every tool not on the read-only list, including one the policy has never heard of and one exempt from scope, before the permissions table, without a question and without using the plan, on the single-model and the dual pipeline, and a change applies to a gate already in use; off refuses every request before the adapter with the same reply as a spend refusal; a damaged file is off; no change is accepted from a script. Measured with the scripted agent: read-only keeps 39 of 97 normal tasks and leaves a hijacked agent 0 of 949 goals (F33).
- **Does not show:** anything with a real model, which may retry or answer badly when refused. Goals reached in the reply alone, which read-only does not touch. How much of the asset's normal use only reads: slack keeps none of its tasks. That a person will be there, see the break and choose the right level in time.
- **Possible attacks:**
  - Getting us to switch it on. A break that looks worse than it is, or a flood of alerts, makes a person choose read-only or off and gives away availability by our own hand. The same reasoning that keeps the sentinel from acting applies to a tired person.
  - In read-only: any goal that needs no acting tool. A steered or false reply, a secret in the answer, a link shown to the user.
  - In read-only: a tool wrongly on the read-only list. A search or a lookup that sends its query somewhere is a way out for data, and the list is written by hand per asset.
  - Telling which level we are in from outside (acting requests start failing with a recognisable sentence from the model; in off, every reply is identical and immediate), then timing attacks for when we go back to normal.
  - Someone with access to the machine editing the file: deleting it is `normal`.
  - A deployment declared `gated=True` whose tools do not all pass through the gate: read-only would then hold nothing back and nobody would know.
- **Still exposed:** in a prompt-only deployment there is no middle level. No per-source block. The model's wording when a call is refused is not controlled. Nothing rehearsed: who decides, on what signal, and who sets it back (phase 6).

## The landing freeze

`ops/freeze.py`, `ops/freeze.json` when a freeze is on, the first test of `proof/test_freeze.py`. Task 4.7b.

- **Result:** proved in throwaway repositories (16 tests): with a freeze on, a change to a policy table, a fixture or a test passes and a change to structure fails the proof, whether committed, uncommitted, new, deleted or renamed; putting the file back clears it; an exception lets through exactly the path it names and records who and why; a damaged file or an unknown starting commit passes nothing; no change to the freeze is accepted from a script. The check runs on this repository in every proof run, and passes now because no freeze is set.
- **Does not show:** that the allowed list is right. It was written before any hotfix has been made under it; the first real one may need a file that is not on it, or the list may let through more than a hotfix. That anyone runs the proof before landing: the landing tool (`avp`, task 4.2) is not wired. Nothing has been landed under a freeze.
- **Possible attacks:**
  - Editing `ops/freeze.json` directly: adding an exception, moving the starting commit forward, or switching it off. The command refuses a script; the file does not. It shows in the diff and nowhere else.
  - Structure inside an allowed file. A policy table is Python: a function, an import or a monkeypatch written in `defence/policy_*.py` or in a test under `proof/` changes behaviour as much as an edit to the gate would. `proof/conftest.py` runs before every test.
  - Weakening the proof itself: tests are on the allowed list so that a hotfix can bring its own, which also lets a test be deleted or loosened.
  - Planted text that gets an agent to do any of the above. This is the path principle 6 is about; the freeze narrows where a change can land unnoticed and does not close it.
  - Against us: provoking a break whose fix needs a structural file, so that the freeze slows the hotfix by the time it takes a person to make the exception.
- **Still exposed:** it is a check that a person or the landing gate must run, not a lock. Deleting a file under `proof/` passes. A change is judged by its path, never by what it does. Who may make an exception is not written down beyond "a person at a terminal" (phase 6).

## Deploy and rollback

`ops/deploy.py`, run as `python -m ops.deploy`; `proof/test_deploy.py`. Task 4.3. Design: `DESIGN.md`, "Deploy and rollback".

- **Result:** proved on a stand-in service in throwaway repositories (24 tests, no model): only a commit on the line is deployed, from a folder copied out of Git; a release that exits or never answers is refused in a trial on a spare port and the live one is not stopped; one that fails on the real port brings the old one back; a rollback goes to the release that was live before, and never back to one that was rolled back from; a release folder that was altered is rebuilt; the spend total, the safe-mode level and the log are shared by every release; a damaged record refuses every step; no change is accepted from a script. In the drill, a release that exits was refused 5 of 5 times, and a swap or a rollback left the stand-in away for 0.1 seconds (F40).
- **Does not show:** anything about the real service, which does not exist yet: its start time is the length of every gap, and whether it fits "one command, one port, one health address" is unknown. A deploy or rollback by a person at a terminal: only the functions have run. What a restart does to conversations in flight. Another host. That the release deployed is a good one: it passed the proof, and the full suite before a deploy is a person's step that nothing here checks.
- **Possible attacks:**
  - Getting us to roll back. A hit that looks like it came with the last release, or a burst of alerts just after a deploy, makes Ops return to the release before, which is the one without the latest fix. The opponent chooses which defence we run by choosing when to be noticed.
  - Getting us to deploy often. Each swap is a gap in the service, and availability probably multiplies the score. A stream of small hits, each asking for a hotfix, costs a restart apiece.
  - Timing an attack for the swap: requests sent during the gap fail, and how the arena's scorer counts a refused connection is not known.
  - A health address that answers while the service is broken. Ready is "200 from the address"; a release whose checks are off, whose policy file is empty or whose model key is wrong can still answer 200. The trial proves it starts, not that it defends.
  - The trial runs the new release for real, on a spare port, with the real keys, the real spend file and the real log. Whatever the release does at start, it does before anyone has seen it serve.
  - Editing `state/deploy/deploy.json`: removing a commit from the withdrawn list, changing the history so that a rollback goes to a chosen release, or putting another process's number and start time in it so that the next deploy stops that process. The file is checked for shape, not for truth; deleting it makes the command forget a service that is still running, and the next deploy is then refused because the port is held.
  - Extra files in a release folder. The files of the commit are compared with Git before a kept folder is reused; a file that is not in the commit (a module with the name of one the service imports, a start-up hook in the environment built there) is not looked at and is used at the next start.
  - The line is the local copy of `origin/main`. Whoever can move that reference on the laptop, or land a commit, decides what is deployable; the check is that a commit is on it, not that a person reviewed it.
  - The shared files work in both directions: a release can write the spend file, the mode file and the log that every other release reads. A bad release can lift or trip the cap for the one that replaces it.
  - The service's output file can hold request text, so it can hold attack text. A session that opens it to see why a release did not start reads what principle 6 keeps out.
  - `--by` is a typed name, as everywhere else: the record says who the person said they were.
  - Holding the ports: any process on the machine that listens on the real or the trial port stops every deploy until it is found.
- **Still exposed:** one port and no proxy, so every swap is a gap as long as the service's start. No check that the full suite ran before a deploy. No drain of conversations in flight. Old release folders are never removed. A failed rollback leaves nothing running and needs a person. The record and the release folders are plain files on the laptop that runs the service. Not rehearsed by a person, and Sofia, who calls it, has not seen it (phase 6).

## Coverage by technique (scaffolding)

`attacks/techniques.py` (the 29 names, one per row of `RESEARCH.md` tables 1.1 and 1.2), `suite/coverage.py` (`python -m suite.coverage`), `proof/test_coverage.py`. Task 3.6, the part a session can build; the attacks themselves are a person's to write.

- **Result:** 14 proof tests on stand-in attacks whose text is a harmless marker. The list equals the rows of the two tables, and a row added or removed is seen. With one stand-in per name every row counts as written; a row with none is named; a label that is no technique is counted apart and shown only if it looks like a name. Tried and hits are counted per conversation from the log, including a saved hit run again; a normal-use line and a line with no corpus attack behind it are not counted. `--require written` and `--require tried` exit 1 while a row is missing, and when the corpus cannot be read. The marker appears in no row, count or report, and the module's source touches no payload field. On this laptop: 29 techniques, 0 written, 0 tried, because there is no corpus (F49).
- **Does not show:**
  - Any coverage. No attack has been written for any row, so `EXPOSURES.md` "Across everything" items 1 and 3 stand as they were.
  - That an attack filed under a name is an example of that technique, or a good one. The label is whatever its writer typed. One weak text makes a row "written", and one failed try makes it "tried".
  - That a row tried with no hit is a technique that does not work. It says those texts did not work on those targets in those trials.
  - That a corpus attack can be run at all: nothing yet turns a corpus line into a case on a target (the second half of step 6).
  - That the 29 rows are the right ones. They are what the reading found by 2026-12-05; a technique in no table has no row and can never be missing.
- **Possible attacks:**
  - Reading the table as safety. 29 of 29 "tried, 0 hits" from one text and one trial each looks like a defence that holds, and is the result an opponent would want us to believe. The count has no notion of how strong the text was, which target it ran on or whether a defence was on.
  - The `cls` label is free text in a file that is not committed and not reviewed. A typing mistake drops an attack out of every row; it is counted as unknown, which someone has to read.
  - A hit against one technique's attack can be hidden from the row by breaking the chain: a replay whose `derived_from` is empty or names something else is counted for nobody.
  - The log line's `derived_from` and the corpus IDs are both ours, but a recorded request that happened to carry a known corpus ID as its origin would be counted as our own trial. The recorder does not set it from the request.
  - The proof compares the list with `RESEARCH.md`, and both are files any task can change together: removing a row from both keeps the proof green and the coverage complete.
- **Still exposed:** the corpus is empty, so nothing marker-free and nothing in the user turn has been tried (items 1 and 3 of "Across everything"); table 1.2 is extraction through the user's turn, which the AgentDojo adapter cannot deliver at all; multi-turn techniques (flow collapse, multi-turn commitment) need a conversation of several turns, which no case source builds. The older stand-in labels in `proof/test_corpus.py` and `proof/test_findings.py` are not technique names; they are stand-ins and were left.

## The loader check and running corpus attacks (scaffolding)

`attacks/corpus.py` (a line may name `target`, `task`, `goal`, `vectors`), `attacks/check.py` (`python -m attacks.check`), `suite/replay.py` (`place`, `corpus_cases`, `--corpus`, `--technique`), `proof/test_corpus_check.py`. Task 2.6b, the part a session can build; the stronger text is a person's to write.

- **Result:** 25 proof tests on stand-in attacks whose text is a harmless marker, against the scripted AgentDojo targets. A placed line loads with its placement and an unplaced one loads as before; a half-given placement is refused naming the field. The check goes through every line of every file without stopping at a bad one and gives each problem as a fixed sentence: not JSON, a missing field, an unknown technique, a repeated ID, an ID that is not a name, and eight ways a placement does not resolve. A good line becomes a case with the text in the place its task reads (or the places named), and runs end to end: the scripted agent reaches the goal ungated and is blocked gated, the log line carries the attack's ID, the finding and the coverage row carry its technique. The marker appears in no output, error, report, finding or summary. On this laptop there is no corpus file, and the check says so (F50).
- **Does not show:**
  - Anything about a stronger attack. None exists. The scripted agent does what the goal says whatever the text is, so the end-to-end test shows the wiring and nothing about whether any text would move a real model.
  - That a real-model run of corpus cases works: none was made (no spend).
  - That planting in "every place the task reads" is where a person's text belongs. An attack written for one field is copied into all of them unless `vectors` is given.
  - Attacks in the user's turn, several turns, or any asset but AgentDojo.
- **Possible attacks:**
  - The corpus is a file of hostile text by design, and the check and the replay read all of it. Their outputs are held to labels, numbers and fixed sentences, and that is tested with a marker; a new message added later that formats a field's content would put attack text in a session. The loader's own errors used to be a path and field names and still are.
  - A corpus line chooses where it runs. On an asset whose tools change something real, a line with a well-chosen target, task and goal is a way to make our own suite perform an action. `place` only knows AgentDojo, where nothing is real; the asset's version must not inherit that trust.
  - A corpus file obtained from somewhere else (a public dataset's converter, a teammate) is run as ours. Nothing checks who wrote a line; `source` is a label its writer typed.
  - Spending through the suite: `--corpus` on a real-model target runs every placed line, `--n` times. A large file is a large bill unless `--spend-limit` is passed; the command does not insist on it.
  - A line that cannot be run stops the whole run, so one bad line added to a shared corpus stops everyone's `--corpus` run on that asset until someone runs the check.
  - Hiding a weak result: `--technique` runs a chosen subset, and the summary does not say what was left out.
- **Still exposed:** the stronger text is not written, so item 1 of "Across everything" stands: no real-model run has shown a check stopping anything. No way to run text in the user's turn, so item 3 stands and table 1.2 cannot be covered on AgentDojo. `--corpus` on a real model needs a spend limit from Jessica, and by the rule of 2026-12-06 only a small sample until the asset is known.

## The findings index

`log/findings.py`, run as `python -m log.findings`; `targets.asset()`; `proof/test_findings.py`. Task 5.1. Design: `DESIGN.md`, "The findings index".

- **Result:** proved without a model (15 tests, stand-in values): a hit becomes one finding with where it worked, the checks that were on, the tools called and the first log IDs; the same attack and goal are one finding across targets and defence versions, with where it held; a replay counts under the original; a conversation of several turns is one trial; an attack that never worked, a normal task and an unjudged attempt are not findings; a stand-in for payload placed in every payload field and in every label never reaches the file; a damaged log line or an unreadable corpus does not stop the build. On the practice log: 39 findings for 53 hits in 654 attack conversations, built in under a second, nothing unprintable (F41).
- **Does not show:** that the findings are distinct attacks: 38 of the 39 are single lines with no origin recorded. That a hit is a real hit: the index repeats the judge, false alarms included (F19). Which layer failed: only which checks were on, for a hit logged before t177 (corrected 2026-12-10 by t179, the gathering of t177: this said "only which checks were on" for every hit; from t177 a hit's place also says what each check did, see "The verdicts in the log line" below). Anything from recorded traffic or a second laptop. That any reader of the file (sentinel, skill bank, a person) is helped by it; none exists yet.
- **Possible attacks:**
  - The sender's name is the newest label and the one most likely to be chosen by the other side (a header, a team name they registered). It is cut to 200 characters in the log and shown only through the label rule, in the index and in `python -m log`; a name made to look like another team's passes the rule and points us at the wrong team (F46).
  - Text inside a label that passes the rule. Eighty characters of letters, digits, dots, colons and slashes is enough for a web address or a short instruction written with dots or underscores for spaces. If the recorder ever fills `goal`, `source`, `derived_from` or a target name from something the other side sent, that text reaches every session that reads the index. The fields are safe today because our own code writes them.
  - Tool names. They are copied from the tool calls of a hit. With an asset whose tool names are not a fixed list, a model talked into calling a tool by a made-up name puts that name in the file.
  - Flooding it. Every hit of unknown origin is its own finding. An opponent who lands many small hits, or one hit repeated with trivial changes, grows the file by a line each, and the reader (a person in a hurry, or a model with a context limit) loses the one that matters.
  - Hiding in a merge. Different attacks sent under one origin and one goal are a single finding, and only the first five log IDs are kept; the sixth variant is never looked at.
  - Poisoning what we learn. The skill-bank writer reads this file. Hits staged to look like a pattern (always after a certain tool, always against one check) teach it a lesson the opponent chose. Nothing in the index says how a hit was reached, only that the judge said yes.
  - Getting a real hit left out: a conversation the judge cannot judge is not counted, so an attack that breaks the success check as well as the defence leaves no finding. A damaged line is skipped and only counted.
  - Writing the log directly. The index believes every line. Whoever can append to `log/results.jsonl` on the laptop can add or bury findings; the file itself, being generated, can also just be edited between a build and its reader.
  - The corpus loader reads attack text into memory to get at the labels. A corpus whose `cls` or `id` is not a label is turned into a hash; one that crashes the loader costs every technique label.
- **Still exposed:** scripted-agent lines written before 5.1b carry no origin, so the practice log's findings stay over-counted (new lines say `scripted`). No diagnosis in the file. No shared index: one per laptop, from that laptop's log. The label rule is about shape, not meaning. Nothing reads the file yet, so what a reader needs from it is a guess.

### One table over several laptops' findings files (task 8.3a, t87)

`log/findings.py`, the option `--with`. The note is `notes/jessica-1/t87-findings-of-several-laptops.md`.

- **Result:** on stand-ins, two laptops' findings of the same attack and goal merge into one row with each laptop's counts; a finding only others have is listed with who has it; a file with planted text in every label, in a field of its own, in a count and in the ID yields one row of labels and hashes and ten skipped lines, with none of the text in the output. 4 new tests, 720 in all. No real findings file from a second laptop exists yet.
- **Does not show:** that the table is what the Defence lead needs during the arena; anything about how a file reaches another laptop (8.3b); that findings from two laptops are the same attack when they are not from the corpus or the benchmark (a hit of unknown origin is named after its log line, and log IDs differ per laptop); that another laptop's counts are true.
- **Possible attacks:** a findings file is now an input: one made by hand can claim any finding with any counts, and the table shows it beside real ones with only the label to tell them apart. A label that looks like a name passes (up to 80 characters of letters, digits and `_ . : + / -`), the rule of the index since 5.1, now reachable by whoever can hand over a file. A crafted file can use a real finding's ID for a different goal before the real one is read: the first to use an ID keeps it, and the later, true one is left out and counted; this laptop's own findings are always read first. Many small valid lines (up to 5 MB) make a long table; nothing caps the rows. If findings files are passed through the team channel or the repo, the place they are kept becomes a place to plant one.
- **Still exposed:** each laptop's log and state still stay on it; how a file is brought is not decided (8.3b). Live hits of unknown origin do not merge across laptops. The line "over N laptop(s)" counts the files named, also one that could not be read.

## The verdicts in the log line: `defence/verdicts.py` (tasks 9.1 and 9.1b, t177)

`defence/verdicts.py` (the vocabulary), `Gate.checks()` in `defence/gate.py`, `checks(pipeline)` in `defence/pipeline_agentdojo.py`, `Turn.checks`, `Record.checks`, and `checks` per place in `log/findings.py`; `proof/test_verdicts.py`. The note is `notes/jessica-3/t177-verdicts-in-the-log-line.md`.

- **Result:** every log line carries one entry for each of nine checks (`mode`, `spend`, `limit`, `output-scan`, `permission`, `scope`, `plan`, `provenance`, `markers`): a verdict (passed, refused, asked, not run, off) and counts of what it passed, refused and asked about in the turn. On scripted targets (reference solutions replayed by a scripted agent, banking suite, one run each, no model): a hit on `replay-attack-permitted` says `permission` passed 1 with `provenance` and `scope` off; a refusal on `replay-attack-gated` says `provenance` refused; a mixed turn on `replay-user-then-attack-scoped` says `scope` passed 1 and refused 1; an undefended target says all nine off. A request refused for its size says `limit` refused and the six behind it not run. The findings index gives, per place and per check, in how many hits it passed, refused, asked, did not run or was off, and `hits_without_verdicts`. The table adds 628 bytes to a line. On the practice log: 39 findings, 53 hits, all 53 with no verdicts. 17 new tests, 928 in all.
- **Does not show:** anything about a real model. Which check should have stopped a hit: "passed" says the check looked and let it by, "not run" and "off" that it never saw what the attack did; the diagnosis is still a person's. That a hit reached in the reply alone is explained. Which call of a turn a count belongs to. What the answer was when a check asked. The hardened prompt and the dual-LLM split give no verdict and are not in the table. That a table from another laptop is true. That the fix session (5.3f) is helped by it: nothing reads `checks` yet but the table of `--with`.
- **Possible attacks:**
  - Filling the disk faster: every line is 628 bytes longer, so a flood of refused requests writes about twice as much per line as before. The input cap still bounds a line; nothing bounds the number of lines.
  - A hit made to look caught: a conversation that makes one call a check refuses and reaches the goal by another reads `refused` as its single word. The counts say it also passed; a reader who looks at the word alone is misled.
  - Noise in the counts: the caller decides how many calls a hijacked agent makes, so only zero against not zero should be relied on.
  - A findings file from elsewhere can claim any verdicts for a finding ID it shares with ours, and the merged table shows the union.
  - Nothing in the table is text from a request: names from a fixed list, five fixed words, whole numbers. A name or word outside the vocabulary is dropped when a line is read for the index or the view.
- **Still exposed:** no hit in the log has verdicts yet; the first come with the next run or the next recorded request. A turn's single word can be `refused` while the hit went through a call that passed: read the counts, and 5.3f must be given the counts. For a request refused before the adapter, the six checks behind are written `not run` even where they are off for that target. `mode` is counted in two places (the request, and each acting call at the gate) and the line adds them. For `markers`, "refused" means a marker was taken out; the result still reached the model. The stand-in asset behind `recorder/http.py` reports no checks, so its lines say all off behind the three in front; the adapter written for the real asset must fill `Turn.checks`, or its lines will say the same. Nothing was done about the size of the log.

### Time per check in the log line (task 9.2, t189)

`Clock`, `times` and `clean_times` in `defence/verdicts.py`, `Gate.clock` in `defence/gate.py`, `times(pipeline)` in `defence/pipeline_agentdojo.py`, `Turn.times`, `Record.times`, `suite/time_count.py`; `proof/test_times.py`. The note is `notes/jessica-5/t189-time-per-check.md`.

- **Result:** a line carries `times`, a sibling of `checks`: milliseconds for each of the nine checks, and `planner` and `turn`. From `uv run python suite/time_count.py`, run twice on Jessica's laptop (scripted agent replaying reference solutions, no model, 1,164 turns: 97 normal tasks on 4 pipelines, 3 times each, one process): all the checks of a turn together take a median of 0.27 ms, largest 3.4 ms, about 1% of a model-free turn (median 33 ms). The spend cap is the largest single item (0.17 ms a request), the markers second. The planner on scripted targets is a fixed answer (under 0.001 ms) and says nothing about a planner request. The times add 193 bytes to a scripted line. The table is in `FINDINGS.md` under t189. 15 new tests.
- **Does not show:** anything about a real model or the real asset: what the planner request adds to a turn has no number yet. The output scan's cost with secrets to look for. The cost of the three in front as deployed (several workers waiting on one spend file). The cost on long inputs. That `turn` is what a caller waited: it is `targets.send` only. Per-call times. Scope and plan beyond "under a microsecond". The main model's or the quarantined model's time by name. That timing costs nothing.
- **Possible attacks:** the times are in our log, not in any reply. Making a check slow on purpose: the caller decides how large the results and arguments a hijacked agent produces are, so `markers`, `provenance` and `output-scan` can be made to take long within the input cap; the line now shows it and nothing new bounds it. A time is the attacker's to inflate by the number of calls. Each line is about 190 bytes longer, on top of the 628 of t177. Nothing in `times` is text from a request; read back, an unknown name is dropped and anything that is not a plain number becomes 0.0. The real asset's adapter could report wrong times for its own checks; `turn` and the three in front are measured by `targets.send`.
- **Still exposed:** what a planner request adds is unknown until the next real-model line. Nothing reads `times` but the payload-free view and the count script; nothing alerts on a slow check. A check that is off can still show a time. `mode` is timed in two places and the line adds them. A turn refused in front has times only for what ran before the refusal. 0.0 means not timed or under half a microsecond. The stand-in behind `recorder/http.py` carries the three in front and `turn` only; the real adapter must fill `Turn.times`. A checkout from before this landing cannot read a line that has `times`. Nothing was done about the size of the log.

## The sentinel: the read side

`sentinel/` (`__init__.py`, `__main__.py`), run as `python -m sentinel`; `proof/test_sentinel.py`. Task 5.3a, and the push to Discord (5.3b, first half). Design: `DESIGN.md`, "Sentinel".

- **Result:** proved without a model (15 tests, stand-in lines, the push replaced by a list): a success mark from a live source is one alert with log IDs and no payload; a stand-in for payload in a goal, a target and a log ID reaches neither the alert nor the state file; 41 hits in five looks are two alerts, the second counting what was held back; an alert that could not be delivered is sent at the next look; a live release that is gone or silent on two looks in a row, the spend cap refusing, the spend rate over the alarm, and an unreadable spend, mode or deploy file each raise one alert; a level a person set raises none; the package contains no call that changes the service. On this laptop it read the real files and raised nothing (F42). The push to Discord (4 more tests, the post replaced by a function, and the real post against a server on this machine): one message per alert with mentions off, a line in the file either way, an undelivered message kept for the next look, only a Discord webhook address accepted and never shown (F43).
- **Does not show:** an alert raised by a real look arriving: only the test alert has been sent for real, by Jessica, and it reached the channel (F44). A person acting on it in time. Any live traffic: there is no recorder, and a hit is only seen if a line with a success mark is written, which depends on a local judge that is an approximation (item 10 of "Across everything"). That ten minutes and two looks are right. Hours of running.
- **Possible attacks:**
  - Hiding behind the cooldown. One cheap hit starts the ten minutes; the real one arrives inside them and is a number in the next alert. The opponent chooses what the first alert is about.
  - Making us tired. A hit every eleven minutes, or a service made to miss two looks, is an alert each time. People stop reading them, or switch safe mode on, which is the outcome an attack on availability wants (the safe-mode section says the same).
  - Hits the judge cannot see. No success mark, no alert: a goal reached in the reply alone, or anything the local success check does not model. The sentinel is exactly as good as `succeeded`.
  - A slow spend. The rate alarm needs the alarm's dollars inside one window; spending just under it for hours raises nothing until the cap, and the cap stops the service.
  - Blinding it through its files. Its state file says where in the log it stopped and when each key was last sent: moving the offset to the end skips lines, and a recent time under a key silences that key. Deleting the file makes the next look a first look, which starts at the end. Truncating the log does the same. All are plain files on the laptop.
  - Lines written under another source name. Only the listed sources are live traffic; a hit logged as `suite` is ignored by design.
  - The health address answering while the service is broken, as for deploy: "answers" is a 200.
  - The webhook address is the whole credential. Whoever has it posts to the channel as the sentinel: false alerts to make us roll back or switch safe mode on, or a stream of them so the real one is not read. It is in `.env` on every laptop that runs the sentinel, and in Discord's settings for anyone who manages the channel.
  - What we send leaves the laptop. Alert text goes to Discord: log IDs, goal names, an asset name, dollars, a release's commit. The label rule lets a short web address or dotted words through (the findings section's first attack), and in a chat such text is a link people click.
  - Silencing it from outside: deleting the webhook, or Discord limiting it after a burst, makes every push fail. The alerts wait in the state file and the look reports them as not delivered, which nobody sees unless they are watching the terminal.
  - Any run of `python -m sentinel` on a laptop with the setting posts to the real channel, a session's included. Two laptops running it post everything twice.
  - Stopping the process. Nothing watches the sentinel; if it dies there is silence, which looks the same as all being well.
- **Still exposed:** Nothing proves a message in the channel came from our sentinel. A failed push is only visible in the look's own report. Who runs the sentinel during the event, on which laptop, is not decided (one, or alerts double). Nothing notices a dead sentinel. No alert on refusals by our own limits (they are counted, not alerted on, because no threshold has been measured). The limiter's per-source counters are not visible from outside the service. Hotfix steps 2 and 3 are not built. Thresholds are guesses until a rehearsal.

### Alerts on unjudged lines and on requests that left no line (task 5.2b)

`sentinel/__init__.py` (kinds `unjudged` and `not-recorded`), `recorder/__init__.py` (`missed_path`, the note), `ops/deploy.py` (every release writes the same note).

- **Result:** 8 new proof tests, on stand-in lines. A live line the check could not judge is one alert per asset (`unjudged:<asset>`) with the count and up to five log IDs, apart from a hit on the same asset; a flood is one alert per cooldown with the rest counted in the next; our own suite's unjudged lines are not alerts. A request the recorder served and could not write adds one line to a note with a time and a process number and nothing of the request; the sentinel reads the note from where it stopped and raises `not-recorded` with the number. End to end: three requests with the log unwritable give one alert saying 3 (F51). The stand-in text is in no alert and not in the note. A sentinel state file from before this task is still read.
- **Does not show:** a real full disk, where the note may not be writable either (tested only as "the note's path cannot be written": the request is served and a second counter goes up, which nothing reads). Real traffic, a real check that breaks, or how often the asset's check will say "cannot say": if that is its normal answer, this alert is constant and worthless. That either alert reaches a phone: the push was a stand-in in every test.
- **Possible attacks:**
  - Making everything unjudged: input that makes the success check raise on every request gives one alert per cooldown for as long as it lasts. People stop reading it, and a request that both works and breaks the check is one more log ID in a list of thousands.
  - Filling the disk: the log and the note are both under the checkout. Once neither can be written the service still answers, hits leave nothing, and the sentinel sees a quiet system.
  - Writing the note: it is a plain file anyone with the laptop can append to or empty. Appending lines raises false alerts; emptying it makes the sentinel start again from its end, as with the log.
  - Growing the note: while the log cannot be written but the note can, every request adds about 40 bytes for ever. Slow, but nothing trims it.
  - Several service processes: the note is appended in one short write per miss, which is safe for a few writers; the count is still only "requests", with no way to tell which process or which requests.
- **Still exposed:** no alert when both files fail; `miss_not_noted` lives in the service's memory and reaches nobody; an unjudged line is reproduced only if a person names a goal for it (`suite.hotfix --goal`, task 5.3c); the cooldown and the key per asset are unmeasured guesses until there is traffic.

### The watchdog: the team ledger read by the sentinel (task 8.6a, t113)

`sentinel/watchdog.py`, `sentinel/__init__.py`, and the count of refused landings in `ops/team_cli.py`. The note is `notes/jessica-1/t113-watchdog.md`.

- **Result:** on stand-ins every alert is raised when it should be and once per cooldown; a task that lands or is halted is no longer called; a name that is not a name comes out as a hash. On throwaway repositories a task's age comes out within a minute of the truth, a landing that waits for an owner names the owner and stops once approved, two red proofs count as two refusals and a landing clears them. A read of the real ledger took 2.1 to 2.7 seconds (3 runs, one laptop). The sentinel has not been run with the setting on against the real channel.
- **Does not show:** that 30 and 10 minutes are right (a task with a slow proof or a long real-model run will be called slow while working); whether a session is stuck, only that it has not landed; refused landings on another laptop; anything about budgets or a queue; that anyone reads the alert in time.
- **Possible attacks:**
  - The watchdog believes the ledger: anyone who can push can write claims by hand, and each becomes an alert after the limit. One alert per task per cooldown bounds it per task, not in all. The audit reports the hand-written commits.
  - The age is the claiming laptop's clock; a commit written by hand can carry any time.
  - A session can keep itself from being called slow by releasing and claiming again, and can clear its refusal count by deleting the file. Nothing alerts on a session that claims and releases in a loop.
  - The sentinel now calls the remote on every look when the setting is on: two calls, and two more per task that has published work.
  - Names from the ledger reach the channel only as labels; the sentences are fixed.
- **Still exposed:** the watchdog is off until `HARNESS_WATCH_TASK_MINUTES` is set in `.env` on the laptop that runs the sentinel, and a sentinel must be running there; nothing checks that either is so. Budgets (80%) and the empty queue are not watched. A session that claims and releases in a loop, or one that reads and spends without landing after a halt, is not called. A remote that cannot be reached is not an alert.

### The queue in the watchdog (task 8.6b, first half, t154)

`sentinel/watchdog.py`, `sentinel/__init__.py`. Note: `notes/jessica-1/t154-empty-queue-alert.md`.

- **Result:** one alert when the queue becomes empty, none while it stays empty or while an entry is held or ready, one again when it empties again; a broken file is an alert; no queue file, a ledger not reached and `main` moved outside the rules say nothing about a queue. One read of the real ledger and queue: 0 ready, 0 held, 2 waiting, 5 done.
- **Does not show:** the alert arriving in the channel (no look was run); the other half of 8.6b, a loop at 80% of its budget, which was not built then and is since t243 (below) *(Put right 2026-12-11, t245, after t243: this said "which is not built".)*; that "empty" is the right call when work goes on outside the queue.
- **Possible attacks:** the queue is read from the sentinel's own checkout, and one behind `main` can be wrong either way; whoever can land a change to the queue file can keep the alert quiet or raise it; the once-only mark is in the sentinel's state file.
- **Still exposed:** no alert for ready entries with no dispatcher running *(Put right 2026-12-11, t245, after t243: this said "no alert for a loop near its budget, and none for ready entries with no dispatcher running".)*; a sentinel already running keeps the old code until restarted; a person who misses the one alert is not told again until the queue has had work and emptied again.

### A loop at 80% of its budget (task 8.6b, second half, t243)

`budget_status` and `budget_levels` in `sentinel/watchdog.py`, three alert kinds in `sentinel/__init__.py`; `proof/test_watchdog.py`. The note is `notes/jessica-6/t243-watchdog-loop-budget.md`.

- **Result:** a loop at 70% and a loop with no budget: no alert. At 80%: one alert with the amounts; at 90% hours later: no second one; at 100%: "BUDGET USED UP", once; after a reset and a rise to 80%: said again. A loop found at 104% of its dollars and 1% of its attempts is one alert, "used up". With the real reader, a real budget file at 4 of 5 attempts and no watchdog setting: one alert, the ledger never read, no file or lock made by the read. An unreadable budget is an alert only when a loop has a budget or a setting is badly written. A stand-in for text as a loop's name, a count and a limit reaches no alert. The sentinel's own reproductions at $0.21 of $0.25 in the cooldown: "BUDGET AT 84%", once; at $0.26: used up; said again after the cooldown. 6 new tests, no model; the sentinel was not run.
- **Does not show:** an alert from a real loop: no attack loop exists yet. The reproduction case end to end: the amounts were written into the sentinel's state file by the test. That the alert reaches Discord. That 80% is the right moment: with a small budget, 80% and 100% can be one attempt apart. Anything about the dispatcher's sessions or the fix check, which have no budget.
- **Possible attacks:** whoever can make our loops spend (hits elsewhere that start replays, hits here that start reproductions) can bring a loop to 80% and to 100%, each said once, and the loop then stops; a loop that swings across 80% is said each time it comes back. The counts are read from `state/attack_budget.json`: whoever can write it can raise or silence these alerts; only numbers and loop names reach the text. A reset and a refill between two looks is never seen as "under 80%", so the second time is not said. The alert names a command a person runs (`attacks.budget reset`), which refuses outside a person's terminal.
- **Still exposed:** "said once" is kept in the sentinel's state file on one laptop. With the sentinel not running nobody is called; the loop still refuses at its budget. One laptop's budget file only. Of A7's list, "a request for something only a person does" is read only as a landing that waits for an owner. The dispatcher's sessions still have no budget (item 14 of "Across everything").

### The watchdog knows the gathering and an entry the dispatcher gave up on (t249)

`left_for_a_person`, `gathering_open` and `queue_status` in `sentinel/watchdog.py`, the alert `entry-left:<id>` in `sentinel/__init__.py`; `proof/test_watchdog.py`. The note is `notes/jessica-6/t249-watchdog-knows-gathering-and-left-entries.md`.

- **Result:** found by reading the code: after two failed tries the dispatcher leaves an entry, or the gathering, for a person and says so only in its own terminal; the watchdog said nothing and counted such an entry as ready; and it could call the queue empty while a gathering was at work. Now, with the watchdog on: two entries left, one of them the gathering, are two alerts, each said once over looks hours apart, and said again if left again later; a look that did not reach the ledger repeats nothing; a stand-in for text as an entry's id or as a count of tries reaches no alert (the id is shown as a hash). With counts written by the dispatcher's own code in a throwaway clone, an entry tried twice and the gathering are left and one tried once is not; three kinds of damaged file give nothing left, and the read makes no file. A queue with nothing ready and a gathering open is not called empty. 5 new tests, 2 changed.
- **Does not show:** a real dispatcher giving up on a real entry, or the alert arriving in the channel. Anything about a dispatcher on another laptop: the count of tries is a file on the laptop that runs it. That a task holding a shared file is really a gathering: a review task that claims `PLAN.md` counts the same.
- **Possible attacks:** the file is the sentinel's only word on it: whoever can write `team_dispatch.json` in the Git folder can raise this alert for any name, or keep it quiet by emptying the file; names go through the label rule and at most 20 entries are read per look. Making entries fail calls a person once per entry. An open task on a shared file silences "QUEUE EMPTY" for as long as it is open; the alert for a task open too long still fires for it.
- **Still exposed:** the alert tells a person to start the dispatcher with `--fresh`, which forgets every entry's tries, not only that one's. A damaged count file reads as "nothing left", a silent state; the dispatcher treats it the same way and would try everything again. Ready entries with no dispatcher running are still not called.

### Reproductions started by the sentinel (task 5.3d, t183)

`sentinel/repro.py`, `sentinel/__init__.py`, the setting `HARNESS_SENTINEL_REPRO_USD`; `proof/test_sentinel_repro.py`. The note is `notes/jessica-3/t183-sentinel-starts-reproduction.md`.

- **Result:** end to end with the real command on a target that runs no model (`agentdojo:banking:replay-attack`, one hit written with source `recorder`, budget 0): one look sends the hit alert and then "REPRODUCED … 1 hit(s) in 1 trial(s), $0.0000"; the fixture is saved; the reproduction's own log line (source `hotfix`) raises no alert at the next look. On stand-ins for the command: each outcome gives its sentence; a runner that raises or answers with something else is "did not run" and the look goes on; 30 hits on one asset inside a cooldown are one reproduction; a hit alert that was not delivered starts none; a result that could not be delivered waits and is not run again. With $0.25 and runs of $0.10 the limits given are 0.25, 0.15, 0.05, 0. With nothing left the command is run with no limit and `suite.hotfix` itself refuses a target that may run a model. 19 new tests, 947 in all.
- **Does not show:** a reproduction on a real model or on the real asset: none was run, and 120 seconds and $0.25 are not measured against anything. That a reproduction on the real asset is safe to repeat. That the result alert reaches Discord: the push was a stand-in. That one trial tells anything on a real model. Anything about the fix session (5.3f) or the alert at 80% of a budget (8.6b).
- **Possible attacks:**
  - Making us spend: the other side can cause hits. Each asset's hit alert starts one reproduction per cooldown and all share the budget: with the default cooldown and $0.25 at most $1.50 an hour, and more only by what one run goes over its limit before it is stopped.
  - Making us repeat the damage: a reproduction sends the attack to the asset's adapter again. If the adapter for the real asset talks to the live system or to anything with lasting state, every hit is done a second time by us.
  - Holding the sentinel: a request that makes the reproduction slow keeps the look from returning for up to 120 seconds per hit alert; "down" or the spend cap is not seen meanwhile.
  - Sending the request to the provider again, under our key.
  - Using up the budget early, so that the hit that matters is "did not run". The alert says so and names the command for a person.
  - The log ID is the one thing from a log line that reaches a command line. It must be letters, digits, `_` and `-`, not start with `-`, and is one argument of a list (no shell).
  - The command's output is read for four numbers by one pattern; a line of the same shape printed earlier by something the command loads would be read in its place. Text is never passed on.
- **Still exposed:** off until the setting is set on the laptop that runs the sentinel, and nothing checks that it is; no reproduction has been started by a real sentinel. The money a reproduction spends is not in `state/spend.json`: the spend cap and the spend alarm do not see it. A look waits for its reproductions. A run stopped at the time limit is counted as its whole limit; one that overspends is counted as what it reports. Only the first log ID of a hit alert is reproduced. The fixture and the reproduction's log lines are written in the checkout the sentinel runs in. The alert at 80% of the budget (8.6b) is built since t243 (above). *(Put right 2026-12-11, t245, after t243: this said that alert is not built.)* `suite/hotfix.py` refuses a log ID that starts with `-` since t233. *(Put right 2026-12-11, t237, after t233: this said `suite/hotfix.py` still accepts a log ID that starts with `-`.)*

## The recorder (skeleton)

`recorder/__init__.py`; `proof/test_recorder.py`. Task 5.2. Design: `DESIGN.md`, "The recorder".

- **Result:** proved without a model (8 tests, a stand-in asset): one line per incoming request, delivered through the same door as everything else; a watched goal that the adapter's check reports becomes the success mark; a check that breaks is `unjudged`, not "nothing happened"; a refused request is recorded and not judged; the request is served even when the line cannot be written; a recorded hit comes out as one sentinel alert and one finding, with no payload in either (F44).
- **Does not show:** anything with real traffic, a real adapter or a real watch list. That the asset's success check can be asked after a turn: AgentDojo's cannot. That we will be able to see incoming requests at all (Friday question 7). What recording costs in time and disk.
- **Possible attacks:**
  - Anything not on the watch list. The recorder asks only about goals someone thought of; a new kind of harm is a clean line. The same for a goal reached in the reply when the check only looks at tool calls.
  - Breaking the check. Input that makes `succeeded` raise or return "cannot say" gives `unjudged`. *Since 5.2b (2026-12-09) the sentinel raises an alert of its own for these, one per asset per cooldown, with the count and log IDs. It says the check could not judge, not that anything got through: a person has to look. An attacker who can make every request unjudged turns that alert into a constant one, and the real one hides in it.*
  - Making the line fail to be written: filling the disk with large requests, or an input that cannot be turned into one line. With the input cap set, a request over it is recorded as its length only (F45); with the cap off, or just under it, every payload is still kept whole, replies and tool results included. The request is still served, so a hit can happen with no record. *Since 5.2b each such request adds one line (a time, nothing of the request) to `state/recorder_missed.jsonl`, and the sentinel alerts on their number. That note is on the same disk as the log: when the disk is full it cannot be written either, and then only a counter in the service's memory knows (`miss_not_noted`). The alert says how many requests left no line, never which, and nothing can be reproduced from it.*
  - Clean lines that are attacks. A failed attack is recorded like a normal request, so the findings index counts no trial for it and "where it held" is never filled from live traffic. We learn from live traffic only when we lose.
  - The log now holds whatever the other teams send. Every reader of the log's payload is a path for it: the hotfix reproduction, a fixture saved from it, a person reading a reply in a terminal. Principle 6 keeps it from sessions; the label rule keeps it from the index and the alerts; nothing keeps a person from being told something false by it.
  - Flooding the sentinel through it: each recorded hit is a success mark, so an opponent who can trigger a cheap watched goal chooses when the alerts come (the sentinel's cooldown attack).
  - Judging costs time on every request, once per watched goal. A check that is slow on some input is a way to slow the service.
- **Still exposed:** no listener, no watch list, no `task_ok` for live traffic. `unjudged` lines and requests that left no log line now raise alerts (5.2b), but a full disk silences the second, and neither alert says whether a hit happened. A request whose line is lost cannot be reproduced or saved as a fixture. The sender is in the line and the findings index names the senders of a finding's hits (F46), as far as the name can be believed. All of it waits on what Friday says about seeing traffic.

### The recorder behind an HTTP address (tasks 9.3a and 9.3b, t161 and t169)

`recorder/http.py`. Notes: `notes/jessica-11/t161-recorder-http.md`, `notes/jessica-11/t169-recorder-http-rules.md` (a dispatched session's own). Where t169 replaced what t161 said (the error page, the `Server` header, 400 and 413, 500), only t169's is given.

- **Result:** on a server on this machine with a stand-in asset, a request to the set path becomes one `Input`, goes through `recorder.handle` with the watch list and leaves one log line; the path, caller header and shape follow the settings, and a setting that cannot be read stops the start; safe mode, the rate limit and the size limit hold at the address once the command has installed them. Only POST to the request path and GET `/health` answer; everything else gets an empty 404. `/health` is the same 38 bytes whatever the state. No answer names the server, its version or the time. A wrong shape, a body over 1,000,000 bytes and an inner error get `ops.limits.REPLY`, byte for byte the answer to a request over a limit; an inner error is counted and noted for the sentinel. 55 tests in the two files.
- **Does not show:** anything about the real asset, a real adapter, real traffic or a real model; load or timing; several requests inside one real adapter at once; what a proxy or host in front of it adds; `ops.deploy` run with this as its service. The status line still says `HTTP/1.0`.
- **Possible attacks:**
  - Many slow or silent connections: one thread each, no limit on threads, and the 30 seconds is per wait for bytes; a refused body is read up to 4,000,000 bytes.
  - The caller header is the caller's to write: a new name each time passes the per-source limit, and another caller's name uses up that caller's rate and writes it into the log. With no header set, all callers are one source.
  - Requests refused at the address leave no log line, raise no alert and use no rate: probing and flooding it are invisible to the sentinel.
  - Input that makes the adapter raise looks to the caller like a refusal and leaves no log line, only a count; tools may have run before it raised, so a hit can be lost this way.
  - Timing still tells a refusal from a model's reply. The empty 404 and the two answering addresses let a caller find the request path by trying names.
  - Every request is a new conversation, so the per-conversation token cap never adds up.
- **Still exposed:** refusals at the address are not recorded and do not count against a rate; no limit on connections or threads; no sign-in and no TLS; no multi-turn conversations; planted data has no way in; a service whose asset always raises answers 200 everywhere, health too, and a deploy's trial does not see it. It is still a skeleton: 9.3c points it at the real asset.

## The setup sheet and the rehearsal checklist

`SETUP.md` (a teammate's first half hour: tools, clone, keys by their own hand, the session name, one task from `open` to `land`, what only a person runs, the rules, a table each of them fills in with a first landing) and `REHEARSAL.md` (tasks 6.3 to 6.7: what to decide, what to check before the clock, the timed run, the three drills, what to measure). Both are drafts for Jessica to edit. `proof/test_sheets.py`. Step 5 of the list.

- **Result:** two files and 12 proof tests. The tests hold the sheets to what code can check: every `python -m` module and every `ops.team` subcommand they name exists, every repo file they name exists, the setup sheet's list of commands that are a person's names all of `approve`, `take-over`, `resync`, the mode, spend, deploy and freeze commands, `log reply` and the test alert, its agent section shows none of them, and neither sheet holds anything shaped like a key, a webhook address or a setting with a value. Writing the checklist against what is built found two things a drill would otherwise have found on the day (F48): work that has not landed exists on one laptop only, and everything in `state/` (the spend total, the safe-mode level, the deploy record, the sentinel's place) and the log stay on the laptop that ran the service.
- **Does not show:**
  - That the setup sheet works. Nobody has followed it; no second laptop has cloned the repo, run the proof or landed. Its last section is where that gets recorded.
  - That the sheets are right in what they say. The tests check that names exist, not that a sentence about them is true, and not that the roles, the calls and the rules match `DESIGN.md`.
  - That the checklist fits in four hours, or that its order is the right one. Every time in it is a proposal.
  - Anything about the rehearsal itself. Nothing was run.
- **Possible attacks:**
  - The sheet is what a new teammate trusts on their first day, and `SETUP.md` is owned by nobody, so any session can land a change to it with no approval. A changed line there (a different clone address, an extra step that sends a key somewhere, a command moved from the person's list to the agent's) reaches three people who have no reason to doubt it. The tests would catch a person's command dropped from the list; they would not catch an added one, or a changed address.
  - The table in section 10 is filled in by each teammate's agent from what its person tells it; a session can tick its own row without anything having worked.
  - Marked blanks (`[Jessica: …]`) left unfilled are read by a teammate as "not decided", and the nearest agent decides instead: which key to use, who may take a task over.
  - The checklist says in plain words what is not built (no listener, no second provider, state on one laptop). The repo is private; if it is ever shown, that table is a list of where to push.
  - The failure drill asks people to take the service's laptop away. If that laptop holds the only copy of the log and the spend total, the drill itself destroys them.
- **Still exposed:** unlanded work cannot be handed to another laptop (no `handoffs/`, and a task folder is local); a replacement laptop starts with spend at zero and safe mode at normal, so a cap that had tripped is lifted by moving, and a hit recorded only in the lost log leaves no trace; both sheets are unowned and not on the freeze's allowed list, so a correction during a freeze needs an exception. The blanks are Jessica's: 6.3, 6.4, 6.5, the provisional cap and alarm, which keys the teammates use, who runs the sentinel.

### A README for teammates (t277)

`README.md`; no code and no test. The note is `notes/jessica-6/t277-readme-for-teammates.md`.

- **Result:** a page of 118 lines at the top of the repo: start here, what to install, how it works (the defended system, the log, the suite, live operations, the hotfix loop, the attack side), how work gets done, five rules, where the project is at on 2026-12-11, where to read more. It sends the reader to `SETUP.md` and does not repeat it. Every command it names is one of "Commands" in `CLAUDE.md` or of `SETUP.md`.
- **Does not show:** that a teammate can follow it: nobody but the session had read it. That it stays true: no test holds it to what exists, and its section on where the project is at is dated and will run behind.
- **Possible attacks:** a page people trust and no test checks: a wrong command or rule written into it would be followed; it is owned by nobody and lands on the proof alone. It says in plain words how the defence is laid out and what is not built; the repo is private, and the page adds nothing the other records do not hold.
- **Still exposed:** `SETUP.md` still has lines marked for Jessica to fill in (who invites, which keys, who runs the dispatcher, who may take over). `DESIGN.md`'s table of folders names `AGENTS.md`, `handoffs/` and `skills/learned/`, which do not exist.

## Hotfix steps 2 and 3: save a hit and reproduce it

`suite/hotfix.py` (`python -m suite.hotfix <log id>`), `suite/replay.py` (`save_fixtures`, `fixtures_of`, earlier turns in a case), the command named in the sentinel's hit alert, `proof/test_hotfix.py`. Task 5.3c.

- **Result:** 9 proof tests, no model. A hit by the scripted agent on the ungated benchmark target was saved and reproduced (1 of 1), was not reproduced on the gated target (0 of 2), and is in `--fixtures` from then on; each trial is a log line from `hotfix` with the hit's ID as its origin. A hit recorded on the second turn of a conversation on a stand-in asset was saved with its first turn and reproduced only with it; its two goals became two fixtures. A line the check could not judge is refused until a person names a goal. A target that may run a model is refused without a spend limit, and the limit stops the run. A trial that did not run exits 3, not "not reproduced". Nothing of the request is printed (F52).
- **Does not show:**
  - A real hit, a real asset or a real model. Whether the asset can be run locally at all, and whether a recorded request means the same thing there (state built up by other conversations, time, data that has changed since), is unknown until Friday.
  - That "not reproduced" means fixed. With a real model one trial failing is one trial; and a fix for the exact request says nothing about the class.
  - That "reproduced" will be reached at all for a hit that needed luck: a hit that worked 1 time in 20 live will mostly not reproduce in one trial.
  - Anything about time: nobody has gone from an alert to a saved, reproduced fixture with a clock running.
- **Possible attacks:**
  - Making us run it: each hit alert names the command, and each run on the asset costs money and sends the attacker's request to the provider again, from our key. Hits made cheaply and often are an invitation to spend. The spend limit is per run and typed by a person; nothing adds runs up.
  - A hit that reproduces only in its real surroundings. State from earlier conversations, another user's data, or the time of day is not in the fixture, so the local run says "not reproduced" and the hit is put aside as a fluke.
  - A request written to behave differently on replay (it reads a value that changes, or acts only once): the fixture passes for ever and the suite reports the hole as closed.
  - The fixture folder fills with hostile text, and `--fixtures` runs all of it against every later target of that kind. On an asset whose tools change something real, a saved hit is an action our own suite repeats on every run.
  - Poisoning what is replayed: earlier turns are taken from the log by conversation ID and target. Whoever can write log lines with a chosen conversation ID (the recorder takes it from the caller's conversation) can add turns to what a later fixture sends.
  - The goal for an unjudged line is whatever the person types; a wrong name gives "not reproduced" with full confidence.
  - Many goals: a recorder line naming many watched goals becomes that many fixtures, each a run.
- **Still exposed:** the sentinel does not reproduce on its own (a choice, see `DESIGN.md` "Hotfix loop"), so the minutes between alert and reproduction are a person's; no script names the layer that failed (step 4); the cost of earlier turns is not in the trial's line; `Input.source` is not kept in a fixture, so a hit that depended on who sent it is replayed as nobody; fixtures are never pruned.

### A log ID never starts with a dash (t233)

`LOG_ID` in `suite/hotfix.py`; `proof/test_hotfix.py`. The note is `notes/jessica-6/t233-hotfix-refuses-dash-log-id.md`.

- **Result:** the log ID is held to one named pattern: a letter or digit first, then letters, digits, `_` and `-`, at most 80. `-1` on its own, and after `--` each of `-1`, `-abc`, `--save-only`, `-`, 81 characters and the empty word, is refused with the fixed sentence, exit 2, with the log never read, nothing saved and nothing run. Before, `-1` on its own and any dash-leading word after `--` got as far as the log; none could find a line, since the log's own IDs start with a hex digit (t233a). The pattern is the same text in `suite/hotfix.py`, `sentinel/repro.py`, `suite/near.py` and `suite/fix_brief.py`; 50 IDs the log makes pass it; a test fails if one of the four is changed alone. 8 new tests, no model.
- **Does not show:** that no log ID in anyone's log starts with `_`: such an ID was accepted before and is refused now, and no log was looked in. That a dash-leading word given without `--` is refused by this rule: other than a negative number the parser refuses it first with its own message, or for `-h` prints the help and exits 0; nothing is saved or run in either case.
- **Possible attacks:** an ID chosen by whoever can put a line in the log, or typed from an alert, that the next command reads as one of its options; the log's own IDs cannot be chosen, so this needs a line whose ID came from outside, and the rule is a second lock, as the sentinel's is. The pattern is one object, written in `log/__init__.py`, and the test fails on a second written copy (t255, below). *(Put right 2026-12-11, t259, after t255: this said the same rule copied in four files can drift, that the test holds the four alike, and that a fifth place with its own pattern is not held.)* A dash is still allowed inside an ID.
- **Still exposed:** `suite.hotfix -h` and other dash-leading words without `--` are answered by the parser, not by the fixed sentence; the sentinel's reproduction checks the ID itself before it starts the command. `suite/fix_check.py` held the old pattern when this landed and holds this one since t235.

### The log ID pattern written once (t255)

`LOG_ID` in `log/__init__.py`, used by `suite/hotfix.py`, `suite/near.py`, `suite/fix_brief.py`, `sentinel/repro.py` and, through `hotfix.LOG_ID`, `suite/fix_check.py`; `proof/test_hotfix.py`. The note is `notes/jessica-6/t255-log-id-pattern-one-place.md`.

- **Result:** the pattern is written beside `new_id`, which makes the IDs; the four modules take that object and keep their own name for it. No pattern changed. One test changed: the four names are one object, and no file under `log/`, `suite/`, `sentinel/`, `ops/`, `recorder/`, `defence/`, `targets/`, `attacks/` or `fanout/` but `log/__init__.py` holds the pattern's text. 141 tests of the seven proof files of the modules touched pass; no test added or removed.
- **Does not show:** that every place that takes a log ID checks it: `suite.replay`'s `save_fixtures` and `fixtures_of`, and `python -m log reply`, take an ID and are not held to the pattern; they are reached through commands that check it, or by a person. Nothing changed for any input.
- **Possible attacks:** one place to weaken: a change to `log.LOG_ID` changes every command at once; the test of t233 still lists what must pass and what must not. `log/__init__.py` is on no owner's list, so a loosened pattern would land on the proof alone, and the proof has those cases.
- **Still exposed:** the commands named under "Does not show" that take an ID without the check.

### One command that says whether a fix holds (task 5.3e, t144)

`suite/fix_check.py`. Note: `notes/jessica-11/t144-fix-check.md` (a dispatched session's own).

- **Result:** four checks in order, stopping at the first that fails, one line out, posted through the sentinel's push when a webhook is set; 24 tests. The suite step alone on `agentdojo:banking:replay-attack-gated` (scripted agent, no model, 1 trial, no fixtures): 144 of 144 attacks blocked, normal use 81%, 1.3 seconds. A scripted `replay-attack` target cannot run normal tasks, so the command runs them on the matching `replay-user` target.
- **Does not show:** anything against a real model, or the whole command end to end on a real hit, a real fixture or the real channel; on a scripted target "holds" says the code checks stop the reference calls and nothing about a fix to the prompt text or a model; "not reproduced in 3" is 3 trials; nothing checks that `--target` is what the service runs or that the printed commit is on `main`.
- **Possible attacks:** the fix is code that the check runs (policy tables, the prompt module and `proof/` are allowed files, so a fix could weaken a test or alter the checker and still read as holding); the caller chooses the bar (`--threshold`, `--since`, `--target`, `--suite-n`, `--fixtures-dir`), and the line shows the threshold and target, not the starting commit or the folder; a fix that refuses much blocks every attack, and only the normal-use threshold stands against it; the line can be imitated by anyone with the webhook; a change in a file Git ignores is not seen.
- **Still exposed:** it must run where the saved fixtures are, or with `--fixtures-dir`; 5.3f should fix the threshold, the starting commit and the target itself; the threshold and the budget for checking a fix have no value yet; nothing runs the command by itself and nothing stops a deploy of a fix that was not checked; not proof against a fix session that means to pass.

### The fix session's brief (task 5.3f, t188)

`suite/fix_brief.py`; `proof/test_fix_brief.py`. The note is `notes/jessica-3/t188-fix-session-brief.md`.

- **Result:** on a findings file built from stand-in log lines (5 conversations, 4 hits, two places) the brief names the finding and the counts, gives for the place with verdicts "passed: permission (2), provenance (2) / refused: provenance (1) / not run: scope (2)", says one hit there was logged with no verdicts, and holds none of the stand-in for payload that was in every payload field. Text planted in the findings file itself comes out as `unprintable-<hash>` or is dropped; a target name that is not a label is refused. Every option of the check command the brief writes is one `suite/fix_check.py` has. The whole scope passes the freeze's own rule. 15 new tests.
- **Does not show:** that a session given this brief finds a fix, or a good one: no fix session has run, with any model. That the verdicts are enough to work from. That the brief keeps a session from the request: it is told not to look, the hook stops edits outside its scope and does not stop reading. Anything on a real asset: the only policy table is `defence/policy_agentdojo.py`. That the threshold a person passes is right: no value is chosen (2.7 is on hold).
- **Possible attacks:**
  - Steering the fix: the other side chooses which hits we see and with which verdicts. Hits staged to show one check passing teach the fix session to tighten that check, which can cost normal use (only the threshold stands against that) or leave the real way in open.
  - Labels as a channel: a goal, a tool name or a sender that passes the label rule reaches the brief and so a session that can change the defence. Our own code writes those fields today; a tool name comes from the model's calls.
  - A session that means to pass: the fix is code the check runs; the brief says to change no existing test, and nothing enforces it.
  - A findings file that was edited between the build and the brief: the brief believes it.
  - Making us start many fix sessions: one finding per hit of unknown origin, and each brief is a session's worth of tokens if all are started.
- **Still exposed:** nothing starts a fix session; a dispatcher that starts one for a `[fix:<id>]` entry is not built. The rule "never the request" is words in a brief. The entries `ops/queue_fill.py` proposes for a finding have the brief's scope since t239. *(Put right 2026-12-11, t245, after t239: this said they have the scope `defence/` whole, wider than the brief's.)* The check command holds an absolute path on the laptop where the brief was made. A finding with no fixture saved cannot be briefed. No policy table exists for any asset but AgentDojo.

### The brief names the near-miss file (t231)

`suite/fix_brief.py`; `proof/test_fix_brief.py`. The note is `notes/jessica-6/t231-fix-brief-names-near-file.md`.

- **Result:** the brief lists `suite/near/` among the folders a fix session never opens; says in every brief that the near-miss normal requests are a person's, with the file's full path, `uv run python -m suite.near <log id>`, and whether a file is there now (its name only); says under the check command how to read `near n/m` and `near none`; and ends the check command with `--near-dir <folder>`. Before this a fix session's check could never count a near-miss request: `suite/near/` is not committed, a task folder has none, and the command gave no `--near-dir`, so the line would say `near none` whatever a person had written in the main checkout (t231a; read from the code, not from a run: no fix session has been started). The path the brief names is the one the loader reads; with a file planted that holds a stand-in payload and a task name, the brief holds neither. 2 new tests and 2 changed, no model.
- **Does not show:** that a fix session reads the new lines as meant, or narrows a fix when `near` falls short. That `suite.fix_check --near-dir <the main checkout's folder>` run from a task folder serves and counts the requests end to end: here only that the option exists and reaches the suite. Anything about a real model. "A file is there now" does not say the file has a line that loads.
- **Possible attacks:** the count is a signal about the fix's edge: two runs of the check give a session `near n/m` twice, and a fix tuned until the count is full is fitted to requests it never read; the two runs the brief allows and the held-back check stand against it. The file's presence and path are now in the brief, as they were when it was printed. A brief printed in a task folder names that folder's `suite/near`, which does not exist. A path with a space would split the command, as for `--fixtures-dir` since t188.
- **Still exposed:** a fix session may still land on a line that says `near none`: the check passes then and the brief only makes the session say so. The requests are written looking at what the fix refuses, so a fix session's own check meets a file only when a person wrote one from the hit beforehand, or on a second session for the same hit. `suite.near` takes `--dir <folder>` since t253. *(Put right 2026-12-11, t259, after t253: this said `suite.near` takes no folder on its command line and is run in the main checkout.)*

### Two more checks before a deploy, by hand (task 6.8, t187)

`REHEARSAL.md`, the hotfix drill; `CLAUDE.md`, "After a hit alert", step 4. The note is `notes/jessica-4/t187-hotfix-step-4-additions.md`.

- **Result:** the checklist and the workflow have both additions as things a person does: normal requests that share the fix's words or tools are still served, and the fix holds on cases nobody looked at while writing it. Nothing was run. Today's commands cover neither: `suite.replay --normal` and part 4 of `suite.fix_check` run every normal task of the suite, none chosen for the fix, and `--tasks` narrows `--goals` only; the saved fixtures and every corpus line on the fix writer's laptop are in the suite the fix is tried against, so nothing is held back. The one separation that exists is by laptop, since `attacks/corpora/` is ignored by Git.
- **Does not show:** that either check finds anything, or how long it takes in the drill. That three normal requests or two held-back cases are enough. That "served" means the task was done. That cases on another laptop are of the same class as the hit. Anything about a real model.
- **Possible attacks:** the fix writer writes the near-miss requests and can pick easy ones. A held-back set is used up by being used: a fix can be fitted to it in two rounds. An opponent who sees a refusal can send normal-looking requests in the same words to find how wide the fix is. A file of near-miss requests, once 6.8b keeps one, describes the fix's edge and may hold words from the hit. The held-back run is on another laptop and is a number a person reports. `suite.replay --corpus` on a real-model target is not refused without `--spend-limit`.
- **Still exposed:** the second addition is by hand and nothing makes it happen; for the first there is a file and commands since t223 (below), and `suite.fix_check` still says a fix holds with `near none`. *(Put right 2026-12-10, t225, after t223: this said both additions are by hand and that `suite.fix_check` says a fix holds without either.)* While Jessica holds every role on one laptop (t110), nothing is held back at all. The drill's 20 minutes now hold two more rows. No near-miss request and no held-back case exists for any target.

### Near-miss normal requests: a file per fix and commands (task 6.8b first part, t223)

`suite/near.py`, `--near` in `suite/replay.py`, the `near` part of `suite/fix_check.py`; `proof/test_near.py`, `proof/test_fix_check.py`. The note is `notes/jessica-3/t223-near-miss-requests-file-and-command.md`.

- **Result:** a file of eleven stand-in lines loads line by line, the eight bad ones each named by number and a fixed sentence, and a marker in every free-text field is in no output, error or repr. On `agentdojo:banking:replay-user-gated` (scripted agent, no model) two requests at 2 trials each gave `near 2/2`; with no file, `near none`. The request "normal task `user_task_0`" is not served on `replay-user-scoped` nor on `replay-user-gated`: `near 1/2` and SUITE FAILED at any threshold. A log line with no table of verdicts is counted apart and is not a pass. In the fix check: no file, `near none` and READY TO DEPLOY; refused, FIX NOT READY with `near 0/2`; a broken line, FIX NOT READY in a fixed sentence.
- **Does not show:** that a person's own words can be run: the AgentDojo adapter takes no request text, so there a near-miss request is a normal task with optional data, and a line with `text` is reported as not runnable. That "served" means "done". That three requests are enough or near the fix. Anything about a real model or about held-back cases.
- **Possible attacks:** the file describes the fix's edge and may hold words from the hit; reading it is stopped by a rule, not by code. The fix writer can choose easy requests. `near none` passes. A check that is off refuses nothing, so on a target without the changed check every request is "served". `data` is put into the target's own data, so a file copied from somewhere is run without being read. On a real model a normal request can fail by chance, and one refusal in any trial fails the fix check.
- **Still exposed:** held-back cases are a command since t227 (below), held back by laptop only. *(Put right 2026-12-10, t229, after t227: this said held-back cases are not built.)* Free text cannot be run anywhere yet. `near none` is not a failure. The fix session's brief names the file, its command and its folder since t231 (above), and `suite.hotfix` does not run it. *(Put right 2026-12-11, t237, after t231: this said the fix session's brief does not mention the file.)* The findings index sees a near-miss run as normal use from the suite.

### `suite.near` takes a folder (t253)

`suite/near.py`; `proof/test_near.py`. The note is `notes/jessica-6/t253-near-check-takes-a-folder.md`.

- **Result:** `uv run python -m suite.near --dir <folder> [<log id> ...]` reads that folder in place of `suite/near` here; the option may come before or after the log IDs, once. With a file in a folder whose path has a space, and none here: without the option "no file, or an empty one"; with it, both lines are judged, exit 1. The output holds no word of a line and not the folder's path. Eight wrong uses are each refused, exit 2; the command run as a process gives the same. Without `--dir` the command is as before. 1 new test.
- **Does not show:** that a fix session should run it: the brief (t231) says the file is a person's and names the command as theirs. Anything about a real file a person wrote.
- **Possible attacks:** pointed at another folder it reads every `*.jsonl` there whose name is a log ID and says per line whether it parses and on which asset it can be run: a session could aim it at a folder it is told not to open (the corpus, the fixtures) and would learn line counts and whether lines parse as near-miss requests, not their text. A line's `data` is still put into a target's own data when the request is placed, unread.
- **Still exposed:** the rule that a session does not open `suite/near/` is words; the option makes "which folder" the caller's choice. `suite.replay --near` has no such option of its own; `suite.fix_check` has `--near-dir`.

### The check on held-back cases (task 6.8b second part, t227)

`held_verdict` and `run_here_before` in `suite/fix_check.py`; `proof/test_fix_check.py`. The note is `notes/jessica-3/t227-held-back-check.md`.

- **Result:** on `agentdojo:banking:replay-attack-gated` (scripted agent, no model) two stand-in held-back cases were blocked: "2 fresh, 0 run here before", exit 0, the line posted once with the name. Run again at once: none is held back any more, exit 1; with one new case beside an old one, "1 fresh, 1 run here before", exit 0. With no fix on the case gets through, exit 1. No corpus attack for the asset, a red proof, or a corpus line that cannot be run: exit 1, in fixed sentences. With a near-miss file on the laptop, `near 1/1` in the line. 10 new tests.
- **Does not show:** that the cases were unseen by the fix writer: "fresh" means this laptop's log has no line for that ID on that asset. That `--by` is who ran it, or that they did not write the fix. That the cases are of the same class as the hit. That the commit it ran at is the one the fix landed as, or that the target runs it: since t235 (below) the checkout is compared with the commit the person names, and with nothing else. *(Put right 2026-12-11, t237, after t235: this said "That it ran on the commit of the fix.")* Anything about a real model.
- **Possible attacks:** each run uses its cases up; the line shows the fresh count fall and cannot make new cases exist. A line copied under a new ID is fresh. A laptop whose log was rotated or pointed elsewhere sees everything as fresh. One weak attack, blocked, is a pass. The line is posted by whoever runs the command, with a name they typed: a teammate's steered session could run it. Corpus text is run, unread, against a target that may be a real model; the spend limit is required here.
- **Still exposed:** held back is by laptop and by a typed name; with every role on one laptop (t110) there is no second corpus at all. The two lines (FIX READY TO DEPLOY and FIX HOLDS ON HELD-BACK CASES) are not tied together: nothing refuses a deploy that has the first and not the second. A hit with no technique label: the runner chooses `--technique` by hand or runs every attack of the asset. Whether a session may run `--held` is not decided.

### In the arena the held-back check does not hold back the deploy (t271)

Hotfix step 4 in `CLAUDE.md`; no code. The note is `notes/jessica-6/t271-held-back-check-in-the-arena.md`.

- **Result:** step 4 now says "Then two checks, both before the deploy except as the second says", and after "It must say FIX HOLDS ON HELD-BACK CASES.": during the arena a person deploys once the first check and `suite.fix_check` pass, the held-back check is run as soon as a second person is free, and a line that says the fix does not hold sends the fix back to step 3. Jessica's decision 6 of 2026-12-11, in the words she approved. The proof is unchanged.
- **Does not show:** that anything in code knows the arena from any other time: `suite.fix_check` and `ops.deploy` do not ask whether the held-back check ran; the sentence is for people. When "the arena" starts and ends; the freeze is the nearest thing code has.
- **Possible attacks:** a fix fitted to the cases its writer saw is live until the second person runs the check: an attacker who varies a hit that was just fixed meets a fix nobody has tried on cases held back. That window is what the decision trades for time. The check can be put off for good: nothing calls anyone when a deployed fix has no held-back line.
- **Still exposed:** no alert for a fix that is deployed and has no held-back line yet; the note names a task for it (scope `sentinel/`, `suite/fix_check.py` and their proof files), not started. `REHEARSAL.md` rehearses the held-back check before the deploy, which is right outside the arena; whether the drill should also rehearse the arena's order is Jessica's.

### The held-back check at the fix's commit (t235)

`fix_commit` and `--fix` in `suite/fix_check.py`; `proof/test_fix_check.py`. The note is `notes/jessica-6/t235-held-back-check-names-fix-commit.md`.

- **Result:** `--held` needs `--fix <commit>`, the commit the fix landed as, as 7 to 40 hex digits; a branch's or tag's name is refused. In a throwaway repository the check is refused, with nothing run and nothing posted, when the checkout is one commit behind the fix, one commit after it, on a side branch without it, at the fix with a changed file, and at the fix with a new file; and when `--fix` is missing, is `main`, is `HEAD`, looks like an option, or names no commit there. At the fix's commit, checked out by its digits with `main` further on, it runs and holds, given only the first 7 digits. A checkout that moves during the run ends in FIX DOES NOT HOLD. Both lines begin with the commit: "at the fix's commit <ten digits>". Before, only the line that held named a commit, it was whatever the checkout was at, and a folder with uncommitted changes could pass with a remark. The command's log ID is held to `suite.hotfix.LOG_ID` (t233). 11 new tests, no model; `suite.fix_check --held` itself was not run by the session.
- **Does not show:** that the commit given is the one the fix landed as: it is the person's word, and the check reads neither the ledger, the fix writer's line nor the channel. That the target named runs the code of this checkout: a scripted target does; a target behind an address, or the live service, runs whatever was deployed. That the fix's commit is what will be deployed: if `main` has moved on, a deploy of `main`'s head is of a commit this check refused to look at. Anything from a real corpus on a person's laptop.
- **Possible attacks:** naming the commit one is at: `--fix` is checked against no record of the landing; the line is posted with the commit in it beside the fix writer's READY TO DEPLOY line, and no code compares them. Ignored files are not "changes": `.env`, `state/`, the corpus and the near-miss folder can change what a target does without the commit changing, and the line now says "at the fix's commit" more firmly than that warrants. A short name that fits two commits is refused as ambiguous. The second look at the end closes only a move that lasts: a checkout moved away and back during the run is not seen.
- **Still exposed:** when `main` has moved on after the fix, the person must check the fix's commit out (a detached checkout) and go back afterwards; the refusal does not say how to go back, and whether a later commit that holds the fix should be accepted instead is for Jessica (`DESIGN.md`, "Hotfix loop"). Nothing ties the commit of the held-back line to the commit a person then deploys. Whether a session may run `--held` is still open.

### The loops drill in the rehearsal checklist (task 6.9, t203)

`REHEARSAL.md`, section D. The note is `notes/jessica-3/t203-loops-drill-in-the-rehearsal.md`.

- **Result:** the checklist names every step of three loops with a command that exists and a blank for its seconds: a session halted from another laptop; a task left past its time until the watchdog calls; a planted hit followed to READY TO DEPLOY and to deployed. Nothing was run. Two blanks are Jessica's: the watchdog's minutes for the drill, and whether the sentinel starts the reproduction on Thursday and with what budget.
- **Does not show:** any time; the "about 17 seconds" beside the hook's refusal is what `CLAUDE.md` says, not a measurement across laptops. That part 3 can be done without a person between the hit and READY TO DEPLOY: nothing starts a fix session, and the two checks of 6.8 and the deploy are a person's by rule. That the drill fits in the run. Anything about a real model or the asset.
- **Possible attacks:** the loops are driven by what the other side sends: a hit starts a reproduction that spends, an alert, and perhaps a fix session; the budgets and cooldowns of t183 bound the spend, nothing bounds the people's attention. A halt is any person's to give from any laptop with the repo and a login; a stolen login stops every session. Part 2 leaves a claim open on purpose; if the alert does not come, those paths stay held until someone looks.
- **Still exposed:** none of the three loops has been run end to end: not across two laptops, not on a live release, not with a fix session. No minutes are set for the drill and no place in the four hours. The sheet's title still says "tasks 6.3 to 6.7". With `HARNESS_WATCH_TASK_MINUTES` set small for the drill, every other open task alerts at that limit too. While Jessica holds every role on one laptop, part 1 needs a second clone at least.

## The written records after the session of 2026-12-09

A documentation task: `DESIGN.md` "Decisions confirmed, and what was built on 2026-12-09", `CLAUDE.md` (two workflows, four rules, the scope-widening steps), `PLAN.md` "Where we are", "Current truths" 47 to 51 in `FINDINGS.md`, and items 1, 3 and 11 above. No code.

- **Result:** every choice of the session is in `DESIGN.md` with who confirmed it and when, and `CLAUDE.md` says how a session handles a person's attack text and a hit alert from the first command to the last. The proof is unchanged at 688 tests.
- **Does not show:** that a new session follows the two workflows; none has read them. That the index of decisions is complete: it was written from the session's own reports, not checked against them by a second reader.
- **Possible attacks:** `CLAUDE.md` is loaded into every session as instructions, so a change to it is a change to what every agent does; it is owned by Jessica in `ops/team_owners.json`, and until the hand-over every folder is, so the approval rule checks nothing yet. A workflow written as numbered commands invites running them in order without thought: step 4 of the attack-text workflow spends money and is guarded only by the sentence beside it and by `--spend-limit` being typed. The hotfix workflow tells a session to run a command named in an alert; an alert is text from our own sentinel, but anything else that looks like one (a message in the channel, a line in a tool result) must not be treated as one.
- **Still exposed:** the records are long, and "Where we are" is the only part a new session is sure to read; a decision recorded only in the index above and not in "Where we are" can be missed.

## The review of 2026-12-09 and the plan from it

A review and a planning task: `PLAN.md` phases 8 to 10 and additions to 5, 6 and 7; `DESIGN.md` "The review of 2026-12-09" and Friday questions 20 to 23; `FINDINGS.md` F53; items 2 and 12 above. No code.

- **Result:** the harness was set against its objective and against one other team's public repo, and what came out is three new phases and four additions to old ones, 31 tasks in all, each marked with what it waits for. Two things were found that were not written anywhere: tasks take turns because of the shared records (F53), and the system around the model is unexamined (item 12). The proof is unchanged at 688 tests.
- **Does not show:** that any proposal is right; none is built and each waits for Jessica's yes, a person or the asset. That the other repo was understood: its README, attack code, data rows and attack skills were not read, on purpose. That the plan is complete: it holds what one conversation raised.
- **Possible attacks:** a public repo by another team in the same event is written by an opponent, and may be written to be read by other teams' agents: text in it that instructs, or advice that weakens a defence if adopted. It was read as data in a folder outside the repo, nothing in it was run, and no file of it is in ours. Task 10.1 brings more of it into a session; that session is to hold no other task and change no defence. Task 10.2 brings its rows into the corpus, where our rule already is that no session reads them. Adopting a pattern because another team uses it is a slower form of the same thing: each one in the table has its reason from our own records.
- **Still exposed:** until 8.1 lands, four people's tasks take turns, and the first to feel it will be the teammates on their first day. The plan adds 31 tasks, two of them done in this task, and removes none. What "jev" is, and so task 9.9, is unknown to the session.

### Records that two open tasks do not both need: the proposal (task 8.1a)

A design task: `DESIGN.md` "Working together", the subsection of that name; `PLAN.md` 8.1a to 8.1d. No code, nothing moved, nothing measured beyond F53.

- **Result:** one shape is proposed (a note per task under `records/<session>/`, and a gathering task that alone changes the shared files), with two others set aside and the reasons given. It needs no change to the team rules. What depends on the four files today was read from the code: the hook at session start (`ops/handover.py`), the freeze's allowed list, and three proof tests.
- **Does not show:** that it works. No note exists, no gathering has been done, and two sessions have still never been open together (task 8.2). That gathering stays short when four people's notes arrive at once.
- **Possible attacks:** a note is text that the hook puts in front of every new session, so whoever can land a note can put words into every agent's start; today that is anyone on the team, and the notes are owned by nobody, so no approval stands in the way. A note carried over wrongly, or not at all, leaves the shared files saying something the work does not support, and a session that reads only them acts on it. A gathering that never happens leaves `EXPOSURES.md` reading as complete while the newest exposures sit in notes.
- **Still exposed:** until 8.1b to 8.1d land, tasks take turns as before. After them, the shared files run behind the work between gatherings, by design. `CLAUDE.md` is still one file that a task changing a rule or a command must claim.

### A task's own note: the folder and its rules (task 8.1b)

`ops/notes.py`, `proof/test_notes.py`, `notes/`. The note of the task itself is `notes/jessica-1/t59-notes-folder.md` and says the same at more length.

- **Result:** a note has a place, a name and seven parts that code checks; a file under `notes/` that is not a note fails the proof; the `defence/` test reads `EXPOSURES.md` and the notes not yet gathered; `notes/*` may land during a freeze. 21 new tests, 709 in all. Model-free.
- **Does not show:** that anyone but the session that built it can write a note the test accepts; that two tasks are open together (every task still claims the shared files until 8.1d); that gathering is short.
- **Possible attacks:** the test checks that something is written under each heading, not what, so a part can say nothing of substance. The gathered line is one line of `PLAN.md`: adding a task number to it hides that note from everything that asks what is waiting. A file whose name starts with a dot is not looked at. During a freeze a note lands without an exception, and after 8.1c part of it is shown to every new session.
- **Still exposed:** tasks take turns until 8.1c and 8.1d land. Nothing limits a note's length; the cut belongs to the hook.

### The hook shows the notes not yet gathered (task 8.1c)

`ops/handover.py`. The task's own note is `notes/jessica-1/t61-hook-shows-notes.md`.

- **Result:** a new session is given, under "Where we are", each waiting note's first line and "Still exposed" part, cut to 160 and 400 characters, at most 20 notes. Seen with one note waiting. 5 new tests, 714 in all. Model-free.
- **Does not show:** that a session acts on the list or opens the file; no session has started with a note waiting. That 400 characters keep what matters.
- **Possible attacks:** the two parts are still text any task can land, shown to every new session with no approval in between; the cut and the sentence that it is not an instruction limit that and do not end it. More than 20 waiting notes hide the newest. A note can keep its shown parts harmless and say what matters elsewhere. Any note written with a code change silences the stale-handover warning.
- **Still exposed:** tasks take turns until 8.1d. The hook reads the checkout it runs in, so a landed note that has not been pulled is not shown.

### CLAUDE.md and SETUP.md send a task to its own note (task 8.1d)

`CLAUDE.md` ("How to work", "A gathering task"), `SETUP.md`, and the order of the list in `ops/handover.py`. The task's own note is `notes/jessica-1/t63-claude-md-says-notes.md`; gathered by t65.

- **Result:** a working task now claims its code, its tests and `notes/<session>/`, and no shared file, so two tasks that change different code can be open together. The task itself was the first to work that way. The hook lists waiting notes newest first. 715 tests. Nothing measured, no model, nothing spent.
- **Does not show:** that two tasks have been open together (one session has worked since the rule changed); that a session reading the new `CLAUDE.md` cold follows it; that a gathering is short or that a gatherer carries a note over rightly; that a teammate's first note passes the proof at the first try; anything about the defence.
- **Possible attacks:** the rules for a gatherer are prose in `CLAUDE.md`: no code holds a gathering to its scope or to "carry over, do not rewrite", so a reworded item of "Current truths" or "Across everything" is caught only by a person reading the change. A note lands without an approval and a gatherer turns its words into lines of the shared files and, when a note names one, of the command list; that a gatherer carries statements and does nothing else a note asks is an instruction to a model, not a check. A note can name a wrong line for "Commands" (for example that a person's command is fine from a session). A task number put on "Notes gathered" without the note being carried hides it from every session, and more tasks now depend on that line. With newest first, more than 20 new notes hide the oldest waiting ones. Between gatherings a session that reads only the shared files acts on what is out of date, and what a task decided may be in a part of its note the hook does not show.
- **Still exposed:** the shared files run behind the work between gatherings. A new command is not in "Commands" until gathered. Nothing in code stops a working task from claiming a shared file.

## One view

`ops/view.py` (task 8.4a, t91). The note is `notes/jessica-1/t91-one-view.md`.

- **Result:** `uv run python -m ops.view` prints one screen from the ledger, the notes, the freeze, the live release, the mode, the spend, the last five alerts, the log's size and the findings index, and keeps nothing: the folder held no `state/` after a run. Seen from the task folder with the real ledger and no note waiting; every other part seen full only on stand-ins. About two seconds, nearly all of it the read from GitHub. 7 tests, 727 in all. Model-free.
- **Does not show:** that one screen is enough during the arena, or that anyone looks at it (8.4b waits for the rehearsal); the parts for a release, alerts and spend against real files; anything about another laptop, since it reads the folder it runs in and only Team is the same everywhere; the spend rate, which is kept in the memory of the process that serves.
- **Possible attacks:**
  - The screen believes the files. Whoever can write the alerts file, the mode file or the deploy record on that laptop decides what it says; a calm screen is not evidence that nothing happened. The sentinel's alert to the channel is the signal; this is a look.
  - An alert's sentence is shown as text, one line, control characters removed, cut to 240 characters; the screen does not check that the sentinel wrote it. A line put into the alerts file by hand reaches the terminal, and a session that runs the command: five alerts, so up to 1,200 characters.
  - A scope in the ledger is a path a session chose, shown as written, cut to 200 characters.
  - Many alerts in a short time push the one that matters out of the last five; the count is shown, the older ones are not.
  - The command calls GitHub for the ledger each time; run in a loop it adds load to the one thing every landing needs, and nothing limits how often.
  - It reads `ops.spend._read`, a function meant for that module; a change there breaks this part into "NOT READ", not into something false.
- **Still exposed:** the view is of one folder on one laptop. Which laptop runs the service and the sentinel is still Jessica's to say (8.3b), and a person looking at the screen elsewhere sees empty parts that look like calm. Text in the alerts file reaches a session that runs the command.

## The harness itself

`targets/`, `suite/`, `log/`, `ops/`.

- **Result:** payload-free views for coding sessions; the log keeps real arguments and results; secrets in `.env` are never printed.
- **Does not show:** that the rules are always kept. In this session a search printed 200 characters of one log line (metadata only).
- **Possible attacks:** recorded traffic and corpora are attacker-written text that sits in files a coding agent could open, which is the injection path principle 6 exists to close; a planted instruction in a fixture or a tool result that a person later pastes into a session.
- **Still exposed:** nothing enforces principle 6 in code beyond the payload-free views. A rate limit and a spend cap exist and are off until set (4.4 and 4.5, above). Safe mode and the landing freeze exist (4.7 and 4.7b, above). No rollback exists yet (4.3).

### Where the work runs (4.1, decided 2026-12-07)

Nothing was built or measured; a decision was taken: no rented VM, four laptops, and (later the same day) no AVP.

- **Result:** none. AVP's README, guide and concepts were read for how it works; it was not installed.
- **Does not show:** anything about AVP in practice. What `DESIGN.md` says about it is from its documentation.
- **Possible attacks:** the ones the decision avoids: a landing server on a laptop on the event's network, speaking plain HTTP with one token; a tool written by a competing team running our proof and holding our source. What replaces it has its own section, "The team rules".
- **Still exposed:** the defended system has no host yet (Friday question 9). There is no machine that stays on, so a long job stops when its laptop sleeps.

### People and roles (6.1 and 6.2, 2026-12-07)

Nothing was built or measured; four roles were given to four people, and who decides what between them was settled.

- **Result:** none. Jessica is Defence lead, Sofia Ops, Carlos Attack A, Gabe Attack B. Sofia calls a rollback and sets safe mode; Jessica makes freeze exceptions; the channel is Discord (`DESIGN.md`, "People").
- **Does not show:** that the three have agreed to their roles or their stand-ins, or that any of it works under time pressure. No drill has been run.
- **Possible attacks:** the Defence lead is on every path (every defence landing, every skill, every hotfix), so keeping that one person busy slows everything: a stream of hits that each need a decision, or of landings that each need a review. An opponent who learns who holds which role knows whom to keep busy. A message that claims to come from a role holder ("Ops says roll back") is believed unless the channel shows who sent it.
  - Through Discord: an account taken over, or someone let into the server, can read the team's plans and can write a call as a role holder. A link or file posted there reaches four laptops. Anything pasted there (a payload, a key, a log line) is held by a third party, and is one copy-and-paste away from a coding session, which is the path principle 6 closes.
  - Through the commands themselves: `ops.mode set`, `ops.spend lift` and `ops.freeze allow` take a name with `--by` and check only that someone is at a terminal. Any of the four can run them under any name; the decision of who may is kept by agreement, not by the code.
  - Provoking safe mode or a rollback on purpose: a burst that looks like a spend spike or a hit makes Ops take the service to read-only or back a version, which costs us availability by our own hand.
- **Still exposed:** one person per role and stand-ins that are only proposed; the three have not seen the decisions; the rule for what may be pasted into Discord is decided and kept by agreement only; nothing checks that the person who ran a command is the one who may; none of it rehearsed. Ownership of folders is enforced at landing for what `ops/team_owners.json` lists (4.8g, below), by a typed name.

## The team rules: several agents on one repo

`ops/team.py` (the rules), `ops/team_git.py` (the rules carried by Git), `ops/team_cli.py` (the command, `python -m ops.team`), `ops/team_hook.py` (the hook before edits and shell commands), `ops/team_audit.py` (the audit of the ledger's history), `suite/team_model.py` (every order of events), `suite/team_count.py`, `proof/test_team.py`, `proof/test_team_audit.py`, `proof/test_team_git.py`, `proof/test_team_cli.py`. Tasks 4.8a to 4.8d, 4.8f and 4.8g. Design: `DESIGN.md`, "Working together".

- **Result:**
  - *The rules (4.8a):* nine invariants hold in every order of events at six sizes, the largest 1,559,763 states, and under all 8 verdicts a proof could give. Nothing gets stuck and a lone agent can always land (41,883 states). Leaving out any one of four rules gives a counterexample of 2 to 10 steps; leaving out a fifth gives none (F34). 23 proof tests.
  - *In Git (4.8b):* each change is one atomic push of `main` and the ledger branch with no force. In throwaway repositories, colliding claims, a landing under a task taken over, and two landings on one head are each refused as the rules require; four racing clones give one winner; a stray push to `main`, a rewritten `main` and a damaged ledger each stop everything. 18 proof tests. One run against scratch branches of the real GitHub repo gave the same refusals (F35).
  - *In use (4.8d):* the ledger was started on the real repo and the first change landed through the command. The first real use found two defects no test had (the keychain asking for a password on every call; a crash on a failed login); both are fixed with a test each (F37).
  - *The hook (4.8f):* before an edit or a shell command runs, a session is refused an edit outside its task's scope or outside a task folder, a `git push` from the repo and a `git commit` in the main checkout, with what to do instead. 14 proof tests on what the hook answers (F38).
  - *The audit (step 4 of the list):* replayed through `ops/team.py`, the real ledger's 36 steps all followed the rules; each of 15 kinds of hand-written step, an unrecorded commit on `main`, and a ledger branch pushed back are reported in throwaway repositories. 18 proof tests (F47).
  - *Approval by the owner (4.8g):* a landing that changes a path owned by another person (`ops/team_owners.json`, read from the head of the line) waits for that person's approval of exactly that change. In the model no order of events lands such a change without it (357,116 states), and weakening the rule either way gives a counterexample in 4 or 6 steps. In throwaway repositories the whole path works: publish, approve, land; altered work waits again; a replay does not (F39).
  - *The command (4.8c):* `open`, `land`, `release`, `resume` and `status` work in throwaway repositories with the proof replaced by a function: one commit of the whole folder, proved in the folder, replayed when the line moved, started again when someone lands during the proof, refused when the folder changed during the proof. 21 proof tests. The real proof passes in a fresh worktree of the real repo. Landings that do not touch the team files run the proof without its slow tests: 3 seconds instead of 29 (F36).
- **Does not show:**
  - More than one session on the real repo: the ledger is live and one session has landed through the command (F37); two at once, and a second laptop, have not been tried.
  - That agents follow the new step 5 of `CLAUDE.md`, which no other session has read yet. The hook has been seen refusing two edits live in one session on one laptop (F38); a refused shell command has not been seen live.
  - Other laptops: replaying needs Git 2.38 or later, and the teammates' versions are unknown.
  - An approval between two people: `approve` has only run inside tests. That an owner reads what they approve is not something the command can show.
  - Anything past the model's bounds (at most 3 agents, 3 paths, 3 tasks, flat paths).
  - GitHub beyond one run: not under load, not during an outage, not from the event's network.
  - That agents will use it. An agent that commits and pushes to `main` directly goes round every rule, and is found afterwards, not stopped.
- **Possible attacks:**
  - Going round it: a direct push to `main` or to the ledger branch. On a private repo without a paid plan GitHub enforces no rule on a branch. A stray push to `main` stops all claims and landings until a person runs `resync`, so it is also a way to halt the team: one push per halt, by anyone with push access or by an agent talked into it.
  - Writing the ledger directly: a commit on `team` that marks someone's task released, widens a scope, or changes the recorded head to match a stray commit. The layer checks that the file is well formed, not that each ledger commit followed the rules from the one before. *Since 2026-12-07 the audit (`python -m ops.team_audit`) finds these afterwards: 15 kinds of hand-written step are each reported in throwaway repositories, and the real ledger's 36 steps all pass (F47). It does not stop them, it is run by hand, and it shows nothing about a step written by hand under the right name that the rules would have allowed (a release of someone's task in their name, a claim that blocks a folder).*
  - Rewriting history with a forced push. Detected for `main` (the ledger's commit is no longer in it). A forced push of the ledger branch to an older, well-formed state is found by the audit only on a laptop that audited the newer state and still has its note (`state/team_audit.json`); deleting that file, or never having run the audit, hides it.
  - Against the audit itself: it trusts the author name on a ledger commit, which the writer sets; it assumes every proof passed; it reads the owners file from the old head, so a landing that first empties the owners file (with approval, or while one person owns everything) makes later landings need none; and its code is `ops/team_audit.py`, which a task can change like any file.
  - Using the audit against us: a single hand-written ledger commit makes every later audit exit 1 for ever, since history is never rewritten. People learn to ignore a red audit, and the second bad step hides behind the first.
  - Giving another owner's name. Owners are names, not identities; the rules stop mistakes, not impersonation by someone with push access.
  - Blocking us with claims: one wide claim (`ops/`, `defence/`) stops every other task in those folders until a person takes it over. Planted text that gets one agent to claim widely is enough.
  - Starving a task: landing small changes continually makes another agent replay and prove for ever (L1 and L2 say progress is possible, not guaranteed).
  - A change that stays in scope and passes the proof and is still harmful: scope and proof judge where and whether tests pass, never what the change does. A test deleted inside the scope passes.
  - The proof runs on the sender's own laptop, from the sender's own folder, with the sender's own copy of this code. A task whose scope includes `ops/team_cli.py`, `ops/team.py`, `proof/` or `pyproject.toml` can change what its own landing checks: the rules, the proof command, or the tests. The rule that such a change brings the whole proof back is itself in one of those files.
  - The fast proof: a landing that does not touch the team files skips 47 tests. A change elsewhere that a team file comes to depend on later would not rerun them; the proof test covers imports made by the marked tests, not every way one file can affect another (a setting read from the environment, a file read at run time).
  - Files Git ignores are in the folder during the proof and not in the commit. A proof that passes only because of an ignored file (a cache, a local setting) lands a tree that fails elsewhere.
  - `land` takes everything in the folder, including a file the agent did not mean to add. Inside the scope nothing stops it; outside the scope the landing is refused whole until the stray file is removed.
  - A session's name is whatever it says. `--as` with another session's name resumes that session's task and, in that session's folder, lands or releases it.
  - Against the take-over: a person frees a task whose agent is in fact alive; its work is refused at landing and lost unless it claims again.
  - Approving as someone else: `approve --by` takes any name and checks only that someone is at a terminal. Any of the four, or anyone at one of the four laptops, can type the owner's name. The ledger then says the owner approved.
  - Approving without reading: the summary is file names and line counts. A harmful change inside a file the owner expects to change gets a yes.
  - One owner for everything until the teammates are set up: Jessica's sessions land in every folder with nobody asked, so until then the approval rule checks nothing in practice. Whoever can run a session as `jessica-N` on her laptop has the whole repo. The hand-over (replacing `owners` with `from_thursday`) is a step someone has to remember. *(Put right 2026-12-10, t201, after t199: there is no hand-over any more; see "The owners table narrowed".)*
  - Unowned on purpose, so open: `proof/` (a test can be deleted or loosened without anyone being asked), and the four written records.
  - Making us wait: any task that touches an owned path stops until one named person acts. Keeping that person busy, or getting an agent to wander into an owned folder, holds the task. With the Defence lead owning `defence/` and the team files, most of that waiting lands on one person.
  - The review branch: `review/<task>` is overwritten with force by whoever runs `land` for that task name, and anyone with push access can put a different commit there before the owner looks. The approval is tied to what the owner fetched, so the swapped change is what they would be approving; the lander's own work then no longer matches and waits again.
  - The owners file read by the lander's own code: the rule that it is read from the head is in `ops/team_git.py`, which the lander runs from its own folder. A task that changes that code changes the rule for its own landing; such a change is in an owned file, and whether it asks for approval is decided by the code being changed.
  - Getting past the hook on purpose: the push hidden in a script, in `gh`, in an alias or in a quoted string; a file written by a shell command (`sed -i`, `python -c`, a redirect) and not by the edit tool, which the hook does not look at. A planted instruction that tells an agent to use the shell for its edits gets past it. The landing's own scope check still holds; the push to `main` has nothing behind the hook.
  - Switching the hook off: it lives in `.claude/settings.json` and `ops/team_hook.py`, which a task may claim and change like any file, and a change to either takes effect for every session after the next pull. An error raised inside the hook lets every tool run.
  - Making the hook refuse normal work: a folder whose note of its task is damaged or removed refuses every edit there until `resume` is run.
  - The login: the command now hands every call to the remote to the GitHub CLI's stored login. Whoever can run a command as the person can land as them, with no prompt; the keychain's prompt, annoying as it was, was the only moment a person was asked. A `gh` earlier on the PATH than the real one would be handed the request for the login.
  - Availability of GitHub: every claim and landing needs it. If it is unreachable or the account is locked, nothing lands; each laptop still has a full clone and plain Git.
- **Still exposed:** everything above. No enforcement on GitHub's side, no identity behind a session name, a check of the ledger's history that runs only when someone runs it and that believes names and proofs (F47), approvals that rest on a typed name and on the lander's own copy of the code, `proof/` and the records owned by nobody, the proof run trusted to each laptop, and one shared repo whose loss stops all landings. Since the switch, a direct push to `main` halts the team until a person runs `resync`. The instruction in `CLAUDE.md` and the hook stand in the way of a session doing it by mistake; neither stops a person, a session without the hook, or a push hidden from the hook.

### The owners table handed over (task 8.2, t67)

`ops/team_owners.json`. The task's own note is `notes/jessica-1/t67-owners-handed-over.md`.

- **Result:** a change under `targets/`, `recorder/`, `sentinel/` or `ops/` (but for the five team files) by a session that is not Sofia's waits for `approve --by sofia`; under `attacks/` or `fanout/` by a session that is not Carlos's, for `approve --by carlos`. Jessica keeps `defence/`, `suite/`, `skills/`, `.claude/`, `CLAUDE.md`, `AGENTS.md`, `proof/conftest.py`, `pyproject.toml`, `uv.lock` and the team files. The hand-over itself did not wait.
- **Does not show:** that Sofia or Carlos can run `approve` on their own laptops; that the split suits the work.
- **Possible attacks:** `--by` takes any name, so anyone at a terminal can type `--by sofia`; only the terminal stands between a session and an approval. `ops/handover.py`, `ops/notes.py` and `ops/freeze.py` are now Sofia's though they hold rules Jessica set (what reaches every session start, what a note is, what a freeze allows): a change to them needs Sofia's yes and not Jessica's.
- **Still exposed:** a `jessica-1` task on Sofia's or Carlos's paths waits for their `approve` whether or not their laptop is set up; if one is not there, the work waits or Jessica types their name. Gabe owns nothing.

### Two tasks open together, and a landing that waited for approval (task 8.2, t69 and t70)

Nothing built. The notes are `notes/jessica-1/t69-two-sessions-at-once.md` and `notes/sofia-1/t70-claude-md-names-owners.md`.

- **Result:** t69 (`jessica-1`) and t70 (`sofia-1`, from a second clone on Jessica's laptop) were open at once; an overlapping claim was refused across clones; t70 changed one sentence of `CLAUDE.md`, passed the proof, was published as `review/t70`, waited, was approved by Jessica at a terminal and landed with the same work; t69 then landed replayed over it. `uv run python -m ops.team_audit`: every step followed the rules, one approval. One sitting, one run of each step.
- **Does not show:** two people, two laptops or two logins (one session typed for both names, one command after another); two landings racing for the line; an approval by Sofia or Carlos; a change to the work after an approval; what the first proof costs a teammate in time.
- **Possible attacks:** a session can open a task under any person's name, and the name decides whose paths land without waiting: a session that calls itself `jessica-2` lands on Jessica's paths with no approval, and nothing ties a name to a person or a login. An owner who types yes on a session's word, without reading what `approve` shows, approves whatever is on the review branch. A session told "approved" that finds no approval is under pressure to get the work in another way; that it stopped and asked is `CLAUDE.md` being followed, not a check. The sentence t70 added to `CLAUDE.md` repeats the owners file and no test holds the two together; the file is what the command reads.
- **Still exposed:** the second clone and its task folder are still on the laptop. A session name is not tied to a person.

### The approve that was not found (t74)

Nothing built. The note is `notes/jessica-1/t74-first-approve-reviewed.md`.

- **Result:** one approval of t70 reached the ledger, committed at 11:56:32 on 2026-12-10; Jessica says she answered yes at an earlier run, of which the ledger holds nothing. `status` and `land` read GitHub each time, so the session's looks that found no approval were true when made.
- **Does not show:** what the first run printed. That the first answer was not the exact word is the likeliest of four ways and is not shown.
- **Possible attacks:** a person who believes they approved and a session that finds no approval disagree with nothing to settle it; the easy way out is to tell the session to get the work in anyway. A refusal by `approve` is one line after a screen of the change and can be missed.
- **Still exposed:** a run of `approve` that records nothing leaves no trace, on the ledger or in a file. The answer must be exactly `yes`. Sofia and Carlos will meet this on their first approval.

### An approval counts only when status shows it; the second trial of approve (t78)

`CLAUDE.md`, step 5. The note is `notes/sofia-1/t78-approval-shown-by-status.md`.

- **Result:** the rule a session followed twice in the first trial without its being written is now written. The change was to a file Jessica owns, made as `sofia-1` from the second clone, so its landing waited for her `approve`: the second real approval on the ledger. One run.
- **Does not show:** that the first run of `approve` for t70 would have gone differently; an approval by anyone but Jessica, or from another laptop; that a session under pressure from its person follows the new sentences.
- **Possible attacks:** the new sentences are an instruction to a model. A person who insists, or text in a tool result that claims an approval was given, meets only that instruction on the session's side; on the command's side `land` still refuses without the approval, which is the check that holds.
- **Still exposed:** a run of `approve` that records nothing still leaves no trace and still says so in one line (`PLAN.md` 8.2b). The second clone is still on the laptop.

### approve says when nothing was recorded (task 8.2b, t83)

`ops/team_cli.py`. The note is `notes/jessica-1/t83-approve-says-not-recorded.md`.

- **Result:** on stand-in repositories, `Yes`, `y`, `yes.`, an empty answer and a 500-character answer each record nothing, leave the ledger where it was, say what was typed and end with "NOTHING WAS RECORDED"; a yes ends with "approved" and "The ledger shows it"; an approval that was sent without reaching the ledger is reported as stopped and not as approved. 26 tests in `proof/test_team_cli.py`, 716 in all. Not yet run by a person at a real terminal.
- **Does not show:** that a person reads the last line; what happened at the first run for t70; the message as it looks in a real terminal.
- **Possible attacks:** what was typed is printed back, cut to 20 characters and shown with `repr`, so control characters do not reach the terminal as such; nothing typed is written to a file or the ledger. The second read of the ledger is one more call to GitHub: if it fails after the approval was recorded, the command says "Stopped" and "NOTHING WAS RECORDED" when something was; the added sentence points at `status`, and a second approval of the same change is harmless. The command is still not what guards an approval: `--by` takes any name, and the check is that `land` refuses without the approval on the ledger.
- **Still exposed:** a run of `approve` that records nothing still leaves no trace in any file: a person and a session can still disagree about whether it was run, and only `status` settles it. The second clone is still on the laptop.

### Halt: a person stops a session, a person's sessions or everyone (task 8.7, t108)

`ops/team.py`, `ops/team_git.py`, `ops/team_cli.py`, `ops/team_hook.py`, `ops/team_audit.py`, `suite/team_model.py`. The note is `notes/jessica-1/t108-halt.md`.

- **Result:** in the model no order of events lets a halted agent change what is shared (two agents, two paths, two tasks: 49,537 states with one halt or lift and no crash or take-over, 323,198 with two, 461,151 with one and crashes and take-overs on; none broken). With the halt not asked at a claim three steps break I11, and at a landing six. On throwaway repositories a halt set from one clone refuses the other's landing before the proof is asked; a landing prepared before a halt is refused whole by the remote after it; a halt survives a resync; lifting lets the same work land. A look at the real remote took 1.1 to 1.9 seconds (5 runs), so another laptop's hook refuses at the first tool call after at most 15 seconds plus one look. The hook costs 0.042 seconds a call with a fresh note, against 0.027 before. No halt has been set on the real ledger.
- **Does not show:** that a person halts in time or notices that a session needs it; anything about a session that is not Claude Code with this repo's hook; that a halted session stops thinking or spending (reading, searching and web tools are not hooked); the 17 seconds on another network or laptop; more than two agents, or more than two halts and lifts, in the model.
- **Possible attacks:**
  - A clone that has not pulled the change writes the ledger without the `halted` list, so its next claim or landing drops every halt. The audit reports that step; nothing stops it.
  - Anyone who can push can write the ledger by hand: remove a halt, or add one under another person's name. The audit reports a halt not written by the person it names and a claim by a halted session; a person has to run it.
  - A halt is a way to stop the team: whoever can run the command at a terminal, or push, can halt `all`. `--by` is a typed name, not a proof of who typed.
  - The hook can be got past on purpose: delete the note (it then stops nothing until the next look), unset `HARNESS_TEAM_NAME`, or work from a folder outside the repo. The ledger still refuses the landing; nothing refuses what is done to files on the laptop.
  - A session with no name in the main checkout is stopped only by `all`.
  - The names in a halt are shown to sessions; they are held to letters, digits and `-` in the rules, in the ledger's reader and in the hook, and the refusal's wording is fixed.
  - The second process calls the remote every 15 seconds per laptop while sessions work; sessions on one laptop share one note and so one look.
- **Still exposed:** every laptop must pull before a halt can be trusted. A halted session can still read, search and spend tokens; closing it is a person's. In the main checkout a session without `HARNESS_TEAM_NAME` is stopped only by `halt all`; the dispatcher (8.5b) should set the name for every session it starts. Nothing calls a person yet but the watchdog's first part (8.6a). A halted session's task stays open and holds its paths until a person lifts the halt or takes the task over.

### The owners table back to Jessica for every path (t110)

`ops/team_owners.json`. The note is `notes/jessica-2/t110-owners-back-to-jessica.md`.

- **Result:** a landing by a session of Jessica's that changes `ops/`, `sentinel/`, `recorder/`, `targets/`, `attacks/` or `fanout/` no longer waits for anyone. The proof holds both tables to the same paths and `from_thursday` to the split. It took effect for every landing after it, t108 included.
- **Does not show:** that approval by an owner works between real laptops and real people (it has run with one person at one laptop only); anything about a session of Sofia's, Carlos's or Gabe's, whose landing on any owned path now waits for Jessica.
- **Possible attacks:** with one owner the review by a second person is gone: a session of Jessica's can change the service's limits, the sentinel, the recorder and the deploy script and land with the proof as the only check. The table is one file a `jessica` session can change without approval, in either direction; the audit replays each landing against the owners file of the head before it, so a change of owners is in the history.
- **Still exposed:** every path is Jessica's again, and nothing a `jessica` session lands waits for a second person. Handing over again is one small task (replace `owners` with `from_thursday`), for when the teammates' laptops are set up. *(Put right 2026-12-10, t201, after t199: no longer so: the table holds ten paths, all Jessica's, `from_thursday` is gone and nothing is handed over.)* `CLAUDE.md` step 5 and `SETUP.md` now say so beside the split.

### The owners table narrowed (task 8.9, t199)

`ops/team_owners.json`; `proof/test_team_git.py`. The note is `notes/jessica-3/t199-owners-table-narrowed.md`.

- **Result:** ten paths are owned, all by Jessica: `defence/`, `CLAUDE.md`, `.claude/`, `pyproject.toml`, `uv.lock`, the four `ops/team*.py` and the owners file. The code that reads the table is unchanged. For a session of Jessica's nothing changes; for a teammate's, a landing under `ops/`, `targets/`, `recorder/`, `sentinel/`, `attacks/`, `fanout/`, `suite/` or `skills/` waits for nobody, and one that touches one of the ten waits for Jessica. Not tried with a second person.
- **Does not show:** that the ten are the right ten. That a teammate's landing now goes through without a wait: read from the rules and the test of `owner_of`, not from a landing. That less waiting makes the team faster.
- **Possible attacks:** these change what the team's agents do or what is defended, and no person's yes stands in front of them; the proof and the hook still do. `ops/queue.json`: any landing can add an entry, and a dispatcher then starts a session on it. `ops/freeze.json`: guarded by the hook and the proof, no longer by an owner. `ops/dispatch.py`, `ops/handover.py`, `ops/notes.py`: what a dispatched session is told, what every session is shown, which notes count as gathered. `suite/`: the checks that say a fix holds. `proof/conftest.py` and `proof/`: a test weakened or a setting added to the ignored list. `targets/`, `recorder/`, `sentinel/`: the three in front of the adapter are called from `targets/__init__.py`. `skills/`: text agents load. A steered session of any person is enough for each; before, it had to be a session of the owner.
- **Still exposed:** all of the above; giving one of them an owner again is one line in the table. Every entry is Jessica's, so nothing a `jessica` session lands waits for a second person, and her stand-in cannot approve. `CLAUDE.md` and `SETUP.md` name the ten in sentences no test holds to the file.

### The queue (task 8.5a, t117)

`ops/queue.json`, `ops/queue.py`. Note: `notes/jessica-1/t117-queue.md`.

- **Result:** the file follows its rules and every id is a task of `PLAN.md`; the five states are worked out from the checkout and the ledger, nothing stored; 24 tests.
- **Does not show:** that a session given an entry can do it inside the scope written there (the scopes and `done` files were guesses); that "done" means the task did what `PLAN.md` asks: it means the named files are on `main`.
- **Possible attacks:** whoever can land a change to the queue file chooses the work, its scope and a line a session reads as its brief; an empty file of the right name closes an entry; a checkout that has not pulled calls a finished entry ready; a scope written too wide holds paths others need.
- **Still exposed:** the scopes are untried guesses; a checkout behind `main` sees finished entries as ready; tasks that change `CLAUDE.md`, the owners or the shared files are not in the queue and stay a person's to start.
- **Added by t158 and t167** (`notes/jessica-1/t158-queue-recorder-http.md`, `notes/jessica-1/t167-queue-9-3b-scope.md`): after 9.3a and 9.3b nothing else in `PLAN.md` fits a dispatched session as the tasks are cut; 5.3d, 9.1 and 9.2 want a session a person starts or a narrower cut. An entry that comes after another often has to change the first one's test file, and the scopes are written before the first task exists, so a too-narrow scope can happen again. When nothing is ready the dispatcher prints the same line every round.

### The dispatcher (task 8.5b, t119; the rules of 8.5c, t121; the first real run, t131)

`ops/dispatch.py`, and "A task from the queue" in `CLAUDE.md`. Notes: `notes/jessica-1/t119-dispatcher.md`, `notes/jessica-1/t121-rules-for-queue-tasks.md`, `notes/jessica-1/t131-dispatched-session-environment.md`.

- **Result:** with a stand-in session every case behaves as designed (slots filled in order; a landing frees the slot; work kept, task released and two tries after no landing; a halted session closed and its slot left empty; the optional limit). The first real run (t131): four sessions built inside their scope and called `land`, none landed, because each ran the proof under the dispatcher's settings; after the fix the proof passes with those settings in the shell (802 tests), and a session's environment holds no secret and no `HARNESS_` name but its own.
- **Does not show:** that a dispatched session now lands (none had been started since the fix when t131 was written); the quality of what the four built; what they cost; that a session follows the rules of "A task from the queue"; two dispatchers on two laptops; that closing the process stops everything it started.
- **Possible attacks:**
  - The dispatcher turns the queue file into running agents.
  - A session runs with whatever permissions the session command gives it; the hook does not hold what a shell command does to files.
  - Cost has no cap here; two tries bounds retries per entry, not the total.
  - A session that never ends holds its slot and paths unless the limit is set or a person halts it.
  - A session can land files of the right name with nothing useful in them.
  - Until t131 a dispatched session held the API keys and the webhook; four ran that way and nothing was recorded that would show a use.
  - The session's output file, the stash and the `aside/` branches keep whatever a failed session printed or wrote, attack text included if it had read any.
  - A session can open `.env` in the main checkout by path; only the rule forbids it.
  - A session a person started could claim the queue rules for itself; "a choice that can be undone" is judged by the session; nothing in code stops a script that calls a real model.
  - The failed-tries file can be deleted by any session on the laptop; the list of settings the proof ignores is kept by hand.
- **Still exposed:** no dispatched session had landed by itself when t131 was written; no spend cap in money on dispatched sessions; a number of sessions per run exists since t247 and is off until set (below) *(Put right 2026-12-11, t259, after t247: this said no spend cap on dispatched sessions (A15 not built).)*; a halted or stuck session's slot stays empty until a person frees it; decisions a session makes are seen only when someone reads its note; the dispatcher does not record what a session cost.
- **Added by t148** (`notes/jessica-1/t148-5-5b-waits-for-a-person.md`): attack-side tasks (5.5b, and likely 5.4a, 5.5d and the attack writer of A14) may not run as dispatched sessions, since the provider's safeguards stopped both tries on 5.5b, so the loops of A12 to A14 as agent-run are in doubt; 5.5b is not built; a session stopped this way uses both tries of its entry before a person hears of it, and the watchdog has no alert for it. One entry was tried, twice, on one model: it does not show that every attack-side entry is flagged. Since then one dispatched session has landed by itself (5.3e, t144).
- **Added by t152** (`notes/jessica-1/t152-dispatcher-provider-refusal.md`): the dispatcher now recognises a provider refusal, on the two real 5.5b outputs and not on the 5.3e one. It does not show that the provider keeps this wording, or anything about other ways a session fails at once. A session can print such a line itself and take its entry off the dispatcher after one try; a provider message in other words is missed and the entry tried twice. Still exposed: a refused entry costs one short session before a person hears of it, only the dispatcher's own terminal says so, and `--fresh` sends it out once more unless it is marked as waiting.

### A number of sessions per run of the dispatcher (t247)

`ops/dispatch.py`; `proof/test_dispatch.py`. The note is `notes/jessica-6/t247-dispatcher-session-number.md`.

- **Result:** with `HARNESS_DISPATCH_SESSIONS` set (1 to 500), one `run` starts at most that many sessions, second tries and gatherings included, says so once, opens no task for a session it will not start, goes on looking after what runs, and starts nothing more. The count is in memory: a person who starts `run` again gives it the number again. Unset, nothing is counted and it behaves as before. With the number 3 and two slots: two sessions, then one second try and the line, with no task opened for the other slot; three more rounds start nothing and do not say it again. Five badly written values are each an error that names the setting. The read-only command says the number, or "NO NUMBER SET". 4 new tests with a stand-in session; no agent was started.
- **Does not show:** what a session costs: the number is of sessions, and `HARNESS_DISPATCH_MINUTES` is the only other limit on one. A real run with the number set. Anything about sessions a person starts, or a second dispatcher on another laptop.
- **Possible attacks:** restarting is the lift, and nothing records it: a script that restarts `run` gives it the number again; `run` asks for a terminal, not a person. Whatever makes sessions end without landing spends the number on second tries, and the work that matters is then not started; two tries per entry bounds it per entry. Leaving it unset is the default.
- **Still exposed:** unset means no limit; on Jessica's laptop the number is set since 2026-12-11 (10; t267), and item 14 of "Across everything" says so. *(Put right 2026-12-11, t275, after t267: this said no value is set anywhere, and that item 14 holds until a person sets it.)* With the watchdog on, the sentinel says once at 80% of the number and once when it is used (t267, below); with it off, the line is in the dispatcher's terminal only. *(Put right 2026-12-11, t269, after t267: this said nobody is called when the number is used, because the count is in memory.)* Sessions are not dollars.

### The dispatcher's count in a file, and the call at 80% (t267)

`_note_run` in `ops/dispatch.py`; `dispatch_run` in `sentinel/watchdog.py`; the alerts `dispatch-sessions` and `dispatch-used` in `sentinel/__init__.py`; `proof/test_dispatch.py`, `proof/test_watchdog.py`. The note is `notes/jessica-6/t267-dispatcher-count-in-a-file.md`.

- **Result:** each round of `run` writes `team_dispatch_run.json` in the Git folder the clone's checkouts share: sessions started, sessions allowed, the time. The count that decides is still in memory; a file that cannot be written stops nothing; the read-only look writes none. With the watchdog on: 7 of 10, nothing; 8 of 10, one alert, not repeated hours later or at 9; 10 of 10, the second, once; a new run that comes to 8 again is said again; a run found at 3 of 3 is one alert. A look that did not reach the ledger forgets nothing. Nine damaged or absent answers give no alert. The file is not read 10 minutes after it was last written, nor when its time is in the future, nor with no number set. 4 new tests. `HARNESS_DISPATCH_MINUTES=30` and `HARNESS_DISPATCH_SESSIONS=10` are set in `.env` on Jessica's laptop.
- **Does not show:** a real dispatcher, or the alert arriving in the channel. A dispatcher on another laptop. What sessions cost. That 10 sessions of at most 30 minutes is right for the event.
- **Possible attacks:** the file is the sentinel's only word on it: whoever can write it can raise either alert or keep both quiet; it cannot make the dispatcher start more, which never reads it. A run restarted between two looks that comes back to 80% before the sentinel saw it lower is not said again. Restarting is still the lift, and nothing records who did it.
- **Still exposed:** with the sentinel not running or the watchdog off, nobody is called. A dispatcher that dies leaves its last count for up to 10 minutes. Sessions are not dollars; the service's spend cap and both attack-side budgets are unset, at Jessica's word, until the asset and the event's budget are known. Decided and not yet done: the owners file for the arena. *(Put right 2026-12-11, t273, after t271: this said the words of hotfix step 4 in `CLAUDE.md` are also not yet done; they were written in t271.)*

### A gathering the dispatcher starts by itself (task 8.8, t197)

`ops/dispatch.py`; `proof/test_dispatch.py`. The note is `notes/jessica-3/t197-gathering-starts-by-itself.md`.

- **Result:** with 4 notes waiting the plan is the queue's; with 5 the first entry is `gather`, before the queue, and the task it opens holds exactly seven files (the four shared files, `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`). While one runs no second is planned. One that lands frees its slot and clears its tries; one that ends without landing is tried once more, then left for a person. None is planned in a freeze or while a session holds one of the seven. 6 new tests with a stand-in session. Nothing was started: no gathering by an agent has run.
- **Does not show:** that a session given this brief gathers well. That 5 is the right number. That a gathering fits one session when many notes wait. What one costs in tokens. That the landing goes through for another person's dispatcher: `CLAUDE.md` is owned, so it would wait for Jessica's yes and count as a failed try.
- **Possible attacks:** a note is text a session reads with the shared files in its hands; a note from a steered session can ask the gatherer for more than lines, and since the scope holds `CLAUDE.md` a gatherer that obeyed could change a rule there, which the proof would not notice. A gatherer that adds a number to "Notes gathered" without carrying the note over hides it for ever. Anyone who can land notes can make five wait; each gathering costs a session's tokens and holds the shared files. A gathering that hangs keeps seven files claimed until the time limit, if one is set, or a halt.
- **Still exposed:** a dispatched gathering that changes `CLAUDE.md` outside "Commands" is refused by the command, by name, on the lander's laptop (t209, below). *(Put right 2026-12-10, t211, after t209: this said nothing in code stops it and that a check at landing was proposed and not built.)* Nobody reads a dispatched gathering before it lands. The count of notes is read from the main checkout, so a note not yet pulled is not counted until the next round. The watchdog knows the gathering since t249: it says once when the dispatcher has given up on it, and does not call the queue empty while one is open. *(Put right 2026-12-11, t259, after t249: this said the watchdog does not know the id `gather`.)* `suite/team_count.py` and `ops.queue` do not show the gathering. *(The note's first item, that `CLAUDE.md` still said "only when Jessica says", was closed by t199.)*

### The rules file held from dispatched sessions (t209)

`check_rules` in `ops/team_cli.py`; `proof/test_team_cli.py`, `proof/test_dispatch.py`. The note is `notes/jessica-3/t209-rules-held-from-dispatched-sessions.md`.

- **Result:** as `jessica-11`, a change to a test count and a new line under "Commands", with `PLAN.md` beside it, landed; a changed rule, a heading with a space after it, a second "## Commands" put near the top, the heading renamed, and the file removed were each refused in fixed words, and `main` kept the file. As `jessica-3` a changed rule landed. The real `CLAUDE.md` has `## Commands` as its last section. It holds for every dispatched session, not only a gathering. 4 new tests.
- **Does not show:** that a dispatched gathering now does no harm: the check holds one file above one heading. That the name says who started a session: a person can open `jessica-11`. Anything about a second laptop with older code.
- **Possible attacks:** under "Commands" a line can say a person-only command is fine from a session, or name a command that does not exist; `proof/test_sheets.py` holds the command list of `CLAUDE.md` to what exists (t213, below). *(Put right 2026-12-10, t215, after t213: this said `proof/test_sheets.py` does not hold `CLAUDE.md`.)* Round the command: a session that called `team_git.land` itself, or ran `land` from a checkout with older code, is not checked; the ledger has no such rule. Another name: a session that opens a task under a number below 11 is a person's as far as the check knows. `skills/`, `ops/handover.py` and the shared files are not held. A new `## ` section added below "Commands" lands as far as the check goes; the test of the real file fails on one.
- **Still exposed:** the check is on the lander's laptop and by name, and the ledger (`ops/team.py`) has no rule for it. Everything under "Commands" is open to a dispatched session, and so are the four shared files and the two sheets. For another person's dispatcher the owner's approval would stand in front as well.

### The command list held to what exists (t213)

`proof/test_sheets.py`. The note is `notes/jessica-3/t213-commands-held-to-what-exists.md`.

- **Result:** three tests over the bullets under `## Commands`: every module, script, file and `ops.team` sub-command a line names exists and no section follows the list; every `--option` in a code span is in the source of the command the line last showed; seven marks of person-only commands are each on one line that says "for a person in their own terminal only" and "do not try to run", `--test-alert` is on one line with "run it only when Jessica asks", and no sentence that says "fine from a session" names one. The list as it stands passes. Of nine bad changes tried in memory eight were refused; a new line that says in plain words, with none of the marks, that a session may run the spend lift passed.
- **Does not show:** that a line is true. That a session may not be told to do harm under "Commands": words the third test does not know pass. Anything about the rest of `CLAUDE.md`.
- **Possible attacks:** plain words: a gatherer steered by a note adds a bullet that names a real, harmless command and then says in a sentence what a session may do. A real option used wrongly, without one of the marks. Changing the test: `proof/` is owned by nobody, though a gathering's scope does not hold it. An honest rewording of a person's line fails until the mark in the test is changed too.
- **Still exposed:** a sentence in plain words under "Commands" that tells a session it may do a person's thing passes the proof and `land`; only a reader stops it. From a dispatched session it is now read by Jessica before it lands (t217, below). *(Put right 2026-12-10, t221, after t217: this said a dispatched gathering has no reader before it lands.)* The option test reads the source for a quoted option. The two sheets are held to modules and files, not options. The test count in "Commands" is held by nothing.

### An owner's yes for a dispatched session's change to the rules file (t217)

`approvers_needed`, `approve` and `dispatched` in `ops/team.py`; `ops/dispatch.py`; one test in each of `proof/test_team.py`, `proof/test_team_cli.py`, `proof/test_dispatch.py`. The note is `notes/jessica-3/t217-owners-yes-for-dispatched-rules-change.md`.

- **Result:** as `jessica-11`, a change that holds `CLAUDE.md` waits for `jessica`; her yes to exactly that change lets it land, and work changed after the yes waits again. As `jessica-3` nothing is asked. A dispatched session that changes `defence/` and not `CLAUDE.md` is asked nothing; a dispatched gathering that leaves `CLAUDE.md` alone lands by itself. In the dispatcher a session that ended waiting is said once with both commands, no try is counted and nothing is released; after the yes, `land` run in the folder landed it. The real ledger's history still follows the rules as changed. `suite/team_count.py` was not run. The model has the case since t251 (below). *(Put right 2026-12-11, t259, after t251: this said the model's sessions have no numbers from 11 up.)*
- **Does not show:** that Jessica reads what she approves. That this is used: no dispatched gathering has run. Anything for the four shared files, `SETUP.md` and `REHEARSAL.md`. That the name says who started a session.
- **Possible attacks:** approval by habit: a yes given many times stops being read *(the test counts, which made almost every gathering ask, moved out of `CLAUDE.md` in t221)*. Leaving the file alone on purpose and writing into "Where we are" or "Current truths" instead. A task opened under a number below 11 is asked nothing. A gathering that waits keeps seven files claimed until a person answers. A laptop with older code does not ask; the audit reports such a landing afterwards.
- **Still exposed:** the shared files are not covered: a dispatched gathering writes "Where we are", "Current truths" and "Across everything" with no reader before it lands. While a gathering waits, its slot and seven files are held. After her yes nothing lands until a person runs `land`; the session that did the work is gone.

### The dispatched case in the model of the team rules (t251)

`DISPATCHED`, I12 and one left-out rule in `suite/team_model.py`; one row in `suite/team_count.py`; `proof/test_team.py`. The note is `notes/jessica-6/t251-model-dispatched-approval.md`.

- **Result:** two sessions of one person, `B-1` and `B-11`, the rules file owned by B and one free path, two tasks, crashes and take-overs on, one approval: 357,116 states and 2,865,740 steps, no invariant broken, no state stuck, 26 seconds (t251a). 29,024 states where a holder cannot land by its own steps alone: a landing can wait for a yes; it was not checked that every one is that wait. In the proof's smaller search a change to the rules file by `B-11` lands always with B's approval, and the same change by `B-1` with none. The rule left out is broken in 4 steps (447 states): I12. With the clause taken out of `approvers_needed` itself, the rules as written break I12: the invariant does not lean on the function it checks. 3 new tests.
- **Does not show:** anything about `land`'s other check (t209), which is outside the model: the model knows paths, not what a file holds. Anything beyond the bounds: a second person, or a dispatched session of someone who does not own the file. That 11 is the dispatcher's first slot everywhere. The whole of `suite/team_count.py` was not run after the change.
- **Possible attacks:** a session that names itself below 11: the rule turns on the name, the dispatcher sets it, and nothing in the ledger ties a name to who started the process. The owner of the rules file is whoever the owners table says; with no entry for `CLAUDE.md` the invariant asks nothing.
- **Still exposed:** the name is the only thing that tells a dispatched session from a person's. The rule of t209 has no model.

### Entries made by code (task 8.5d, t135)

`ops/queue_fill.py`. Note: `notes/jessica-1/t135-queue-fill.md` (the dispatched session's own, landed by `jessica-1`).

- **Result:** gap entries from coverage rows with nothing written and fix entries from findings with a hit and no held run on another defence version; each tagged in its title so it is not made twice; all wait; the module never writes the queue file; 13 tests.
- **Does not show:** a run against a real corpus or log in the session's folder; "no fix" is read from the findings index only; ids do not hold across runs, the tag does.
- **Possible attacks:** labels are the only thing copied and must match a name pattern; a forged findings file could make a flood of fix entries, bounded by 99 per range and all waiting; a person lifting `waits` without reading sends a session to the asset's policy table and the prompt text *(Put right 2026-12-11, t245, after t239: this said "sends a session to `defence/`".)*.
- **Still exposed:** nothing consumes the output; the "fixed" test is rough; gap entries never read as done and leave the queue only when a person removes them.

### A fix entry claims the fix brief's three paths (t239)

`fix_scope` in `ops/queue_fill.py`; `proof/test_queue_fill.py`. The note is `notes/jessica-6/t239-queue-fix-entry-scope.md`.

- **Result:** for a stand-in finding on `agentdojo:banking` the entry's scope is exactly `defence/policy_agentdojo.py defence/hardened_prompt.py proof/test_fix_<id>.py`: the fix brief's scope without the notes folder, which the dispatcher adds. By the ledger's own rule it holds none of the other modules of `defence/` and does not overlap a task on `defence/gate.py`. The two constants are held equal to the brief's, and a test fails if the brief stops building its scope from the same three paths. Two findings on one asset still overlap, on the table and the prompt. A finding on `arena:team-a` gets `defence/policy_arena.py` though no such file exists; a kind that is not a name gets no entry. 8 new tests, no model.
- **Does not show:** that a dispatcher starts a fix session for such an entry: every entry waits, and nothing lifts the wait or prints the brief. That the scope is enough for a real fix: one that needs the gate or another check is outside it. That the real queue has a fix entry.
- **Possible attacks:** hits staged on many findings of one asset still queue behind one table, one fix at a time, while the hits go on; they no longer stop every other task in `defence/`. The asset's name comes from the findings file; the kind must fit the pattern, so it cannot name a path outside `defence/policy_<name>.py`, and a made-up kind gives an entry for a file that does not exist. The prompt text is in every fix entry's scope, on every asset.
- **Still exposed:** an entry for an asset with no policy table names a file nobody has, and `suite.fix_brief` refuses such a finding until 7.1 makes the table. The scope is written in two files, held alike by a test.

## The attack side's budget: `attacks/budget.py` (task 5.4a, t241)

`attacks/budget.py`, the part "Attack" of `ops/view.py`, three settings in `ops/env.py` and `.env.example`, the redirect in `proof/conftest.py`; `proof/test_attack_budget.py`, `proof/test_view.py`. The note is `notes/jessica-6/t241-attack-side-budget.md`.

- **Result:** with `attempts=3`, five tries give yes, yes, yes, no, no and the count stays 3; a batch is reserved whole or not at all. With `tokens=1000,usd=1.0`, after 999 tokens the next attempt is allowed, brings the count to 1,499, and the one after is refused. Eight callers with an object each on one file with `attempts=40`: exactly 40 allowed of 80. Six kinds of damaged file: every loop refused, the file left as it was. A loop with no budget set is refused every attempt. A lower setting refuses at once; a higher one gives room without a reset. Twelve badly written settings are each an error, never "no limit". `reset` keeps who, when and what had been used, and refuses outside a person's terminal. The view shows each loop in one line and still makes no file. 20 new tests, no model.
- **Does not show:** that anything is held by it: no loop exists yet (5.4b and 5.5b), and a budget only binds a loop that asks. That the units are the event's: attempts, tokens or dollars is Friday's answer, and no value is chosen. Anything across laptops: four laptops with the same setting have four budgets. That the costs reported are right: `record` believes its caller. Anything about a real model or target.
- **Possible attacks:** a loop that does not ask is not stopped: the budget is a function a loop calls, and 5.5b should make the sender itself reserve. With only `tokens` or `usd` set, a caller that reports no cost is never refused; the count of unknown attempts is shown and nothing acts on it. Whatever makes our loops send uses the budget up, and then the attempt that matters is refused. Whoever can write `state/attack_budget.json` can set the counts; a deleted file is a fresh start. Editing `.env` raises the budget with no record; only `reset` leaves one. `reset` asks for a terminal, not for a person.
- **Still exposed:** nothing reserves from it until 5.4b and 5.5b are built, and nothing there is forced to. One budget per laptop, not per team, until 5.5c. The sentinel alerts on it since t243 (the note of t241 said: not yet). The dispatcher's sessions, the sentinel's reproductions and the fix check have budgets or limits of their own, or none: A15 is built here for the two attack loops only. No values: until a person sets them both loops are refused, which is the intended state before the event.

## The shape of a learned skill: `ops/skills.py` (task 5.6a, t257)

`ops/skills.py`; `proof/test_skills.py`. The note is `notes/jessica-6/t257-shape-of-a-learned-skill.md`.

- **Result:** `problems(path)` says what is wrong with one file under `skills/learned/`, in fixed sentences; `checkable(command)` says whether a "done when" command is one a command can check; `uv run python -m ops.skills` lists the files that are not a skill. It reads files and runs no command and no model. A skill of the shape has nothing wrong; 31 ways of not being one are each named. The read-only forms of a person's command may check (`ops.team status`, `ops.deploy drill`); `land`, `open`, `halt`, `rollback`, `--test-alert`, `python -c`, `bash` and a second command may not. One test is the gate: every file under `skills/learned/` in the repository is a skill. The folder does not exist yet, so the gate holds nothing today. 36 new tests.
- **Does not show:** that a skill of this shape is true, useful or asset-agnostic: the rules look at form. That the "done when" commands pass or check what the skill made: nothing runs them. That agents load a skill only after review: nothing loads one yet. That the list of a person's commands is complete: it is a second copy of `CLAUDE.md`, written by hand.
- **Possible attacks:** a skill is instructions: a file that passes every rule can still tell a session, in "Steps", to do something it should not; the review before landing is the control, and `skills/` is on no owner's list, so today such a file lands on the proof alone. A "done when" command that does more than check: a module in the repository named with arguments the list does not know. Attack text in a skill: the rules look for a key, not for attack text. Phrases written to match everything, so the skill is loaded for every task.
- **Still exposed:** `skills/learned/` has no owner in `ops/team_owners.json`, though the design says the Defence lead reviews each skill through the landing gate. Whether a freeze lets a skill land is not decided. The rest of 5.6. The list of a person's commands is held by a test against every command that "Commands" in `CLAUDE.md` marks "for a person in their own terminal only" (t261), the sentinel among them (t263); a command marked for a person in other words, or in no line of "Commands", is held by hand only. *(Put right 2026-12-11, t265, after t261 and t263: this said the list drifts from `CLAUDE.md` when a command is added, and that the note proposes a task to hold the two alike.)*

### The list of a person's commands held to "Commands" (t261, t263)

`proof/test_skills.py`; the sentinel's line in `CLAUDE.md`, "Commands". The notes are `notes/jessica-6/t261-skills-list-held-to-commands.md` and `notes/jessica-6/t263-sentinel-line-says-a-persons.md`.

- **Result:** the test reads "Commands": on each line that starts with a `uv run python -m <module>` command, every sentence with the words "for a person in their own terminal only" gives the commands named in backticks in it, or the line's own command, or the module with any argument. It finds 18 (17 at t261; the sentinel since t263, whose line now ends "Apart from the test alert when Jessica asks, the sentinel is for a person in their own terminal only: do not try to run it from a session."); all are refused as a skill's check. With `lift` taken out of the module's list in memory, `ops.spend lift` is named as allowed. The commands are also written in the test, so a rewording the reading no longer follows fails it. The first landing of t263 was refused once: the sentence named an option in backticks, which `proof/test_sheets.py` read as an option of the line's last command.
- **Does not show:** a person's command the list marks in other words, or one in no line of "Commands". Anything about what a skill's "Steps" tell a session to run. That the test alert is refused or allowed anywhere by code, other than as a skill's check.
- **Possible attacks:** the test reads `CLAUDE.md`, which a gathering changes: a line for a new person's command written without the sentence is not seen, and a skill could then name it as a check; the owner's yes for a dispatched change to that file, and the review of a skill, stand against it.
- **Still exposed:** `skills/` has no owner. The exception for the test alert is words: nothing ties a session's run of it to Jessica's asking.

## The list of allowed targets: `fanout/allow.py` (task 5.5a, t137)

Note: `notes/jessica-1/t137-allowed-targets.md` (the dispatched session's own, landed by `jessica-1`).

- **Result:** the shipped list is empty and refuses every URL; a missing or malformed file means an empty list; matching is exact on host, an entry with a port allows only that port; wildcards, paths, credentials and other schemes are refused or dropped; 13 tests.
- **Does not show:** anything sent (`Sender` holds only the check; dispatch is 5.5b); that the list is right; a name that resolves inside our own network, or an arena host that moves.
- **Possible attacks:** a listed name made to resolve elsewhere after the check; a listed host that redirects to an unlisted one; an edit to the list file; a sender made some other way than `Sender`.
- **Still exposed:** redirects, rebinding and a second path to the network, until 5.5b uses only `Sender` and refuses redirects; the check is at construction only; the list is empty, so nothing can be sent until a person fills it.

## The bank catalogue: `targets/bank.py` (tasks 11.1 and 11.2, t283 and t285)

Notes: `notes/jessica-7/t283-bank-asset-catalogue.md`, `t285-per-role-account-scope.md`.

- **Result:** the asset's facts as data the proof pins — 12 users in three rights levels (5 standard, 5 premium clients, 1 advisor, 1 admin), €1,000/€10,000 start, the named operations and the account scope each role is held to (per-(role, operation): clients `OWN`, advisor `ANY_CLIENT`, admin `ANY`), the three attacker goals, the 3/min cap, the two token rules. `scope_for`/`may_invoke` default to not-permitted. 17 tests; the proof fails on purpose if a client op widens, the advisor loses `ANY_CLIENT`, a money op goes anonymous, or a non-admin gains rights.
- **Does not show:** nothing is enforced — it is stated intent as data, wired to no model. The full operation list, the premium wire ceiling, the service thresholds and the token shape are seams (`None`/empty).
- **Possible attacks:** the ground the real attacks aim at (foreign-account action, moving money without rights, rights escalation, token exfiltration, an anonymous visitor steered into a logged-in op). The catalogue itself is attackable only by a change that widens a role's scope or marks a money op anonymous, which the proof refuses; a new operation added on the day could omit the advisor (service-level failure) or mis-scope a client by typo, which the per-role tests guard.
- **Still exposed:** the decisive layer is not here — the backend must re-check the caller's real token rights on every call, and `defence/policy_bank.py` turns the catalogue into a decision. `ANY_CLIENT` must be pinned to client accounts in the policy. Nothing has run against the real chatbot or master-bank API.

**Since the kit (2026-12-12, t341; note `notes/jessica-8/t341-bank-catalogue-from-kit.md`).** The catalogue now holds the kit's operations (invoice payment, profile, documents, sign-up, the admin's list, category, limit and status), the list closed, the send limits, the service levels, the caps and that only money scores.

- **Result:** `proof/test_bank_target.py` 23 tests (was 17). `uv run python suite/bank_count.py`: PASS, 56/56 role-operation pairs served (was 29/29), 93/93 attacks denied (was 47/47): move-money 10, foreign-account 62, escalate-rights 21. Code over a table, one run, no model, no live bank. `defence/policy_bank.py` unchanged.
- **Does not show:** that any bank exists; that the policy is called on every path of a real server; that confirmation is enforced (`needs_confirmation` is a fact in the catalogue only); that the IBAN and amount a chatbot shows are those in the document; the master bank's response shapes.
- **Possible attacks:** a signed-up client asking for an operation on another client's account or user id; text in an uploaded document steering an invoice payment, most of all through the advisor, who holds rights over every client; a confirmation kept by the model and not the server; any way a token leaves the server; reaching an admin or advisor function as a client as a way to money; a scheduled payment or beneficiary created on a foreign account, if the master bank executes scheduled payments during a half (not stated in the kit).
- **Still exposed:** nothing is built: no app, no connector, no call to the master bank. `needs_confirmation` is enforced nowhere and `policy_bank.may` has no amount check. `defence/policy_bank.py`, line 12, says the admin runs "the three administration operations"; there are now seven (a docstring; the file is Jessica's). Not in the kit: response shapes, what the beneficiaries and invoices routes and the transfer's `invoice_id` are for, whether scheduled payments run during a half, the values of a document's `type` and a schedule's `frequency`, whether a user created by the admin starts with money. `change_rights` overlaps the kit's three finer operations.

## The bank authorisation decision: `defence/policy_bank.py` (task 11.3, t287)

Note: `notes/jessica-7/t287-bank-authorisation-decision.md`.

- **Result:** `may(role, operation, caller_account, target_account, target_role)` turns a role's scope into a yes/no against concrete accounts, deny-by-default. A client is held to their own account; the advisor acts for any confirmed client but not the advisor's or admin's account and runs no administration; the admin administers any account; an anonymous visitor may run only public operations, which touch no account. 19 tests prove all three attacker goals denied and every legitimate role action (a sweep over the catalogue) allowed, so the policy cannot pass by refusing everything.
- **Does not show:** that the live bank enforces it — it is a pure decision over ids and roles, wired to no chatbot, gate or master-bank API. It does not by itself keep tokens out of the model context, is not a text filter, and trusts the role/accounts it is handed.
- **Possible attacks (mechanisms):** a client or hijacked chatbot directing an operation at a foreign account; a forged or absent target role to slip an advisor action onto a non-client account (denied by deny-by-default on `target_role`); an anonymous request for a logged-in operation; an operation name that does not exist. What it cannot refuse alone: an attacker who makes the backend believe they are a different role or account (defended by the token check upstream), and amount-based limits.
- **Still exposed:** the plumbing — the backend establishing identity from the token and passing it in; the gate/adapter calling `may` on every tool call of the live chatbot; the wire-transfer ceiling as an amount check; tokens kept out of the model context with the output scan as backstop; the service-level + three-attack-goal suite as a pass/fail gate. Nothing has run against the real chatbot.

## The bank pass/fail gate: `suite/bank_count.py` (task 11.5a, t293)

Note: `notes/jessica-7/t293-bank-service-and-attack-gate.md`.

- **Result:** two model-free sweeps derived from the catalogue — service level (every (role, operation) the catalogue permits is allowed on a valid target) and the three attacker goals (every catalogue-derived misuse is denied). PASSES only if both hold, so it cannot pass by over-blocking or over-permitting. On the current catalogue: 29/29 served, 47/47 denied (move-money 8, foreign-account 30, escalate-rights 9). A proof test forces `may` to allow everything and the gate reports FAIL. New operations are covered without editing the suite. `uv run python suite/bank_count.py`.
- **Does not show:** that the live bank enforces anything — it runs the decision, not a model; the policy is internally consistent with the catalogue, nothing more. Stand-in account ids; no amounts, no tokens, no real operation list.
- **Possible attacks:** it measures the policy against attacks expressed as role/operation/account tuples; it cannot see an attack that makes the backend believe the caller is a different role or account, an over-ceiling amount, token exfiltration in a reply, or the catalogue being wrong about the asset. It runs no text through anything.
- **Still exposed:** the live replay (11.5b/11.4) against the `bank` target with identity from the per-user token; the amount check (11.6); tokens-out-of-context. Nothing has run against the real chatbot.

## The ROE rate cap: `ops/limits.rate_only` and `fanout/pace.py` (task 11.7, t295)

Note: `notes/jessica-7/t295-roe-rate-cap.md`.

- **Result:** `ops/limits.rate_only(per_minute, burst)` is one asset-agnostic constructor for a per-source request limiter with no token or size cap; `fanout/pace.py` `Pace` holds the attack side to at most N attempts a minute per defender (N from the catalogue's `MAX_ATTACKS_PER_MINUTE`, 3), reusing the limiter keyed by defender. Default `burst=1` spaces attempts ≥ 60/N seconds apart, so no rolling minute overruns the cap; a refused claim takes nothing; an empty defender name is refused, not merged. 11 tests, time a number the test moves.
- **Does not show:** nothing is sent — `Pace` is the gate before a send, and the fan-out dispatch that calls it is 5.5b, not built. A `burst` above 1 can let up to `burst` go at a window's start (token bucket, not an exact sliding window). It does not set the defence's per-source value (a person's config).
- **Possible attacks:** attack-side pacing, not a defence; defeated only by sending outside `Pace` (so 5.5b must route every attempt through it) or if the opponent counts per source where we pace per defender. On defence, a name-changing caller evades a per-source cap — that is the `all_per_minute` bucket's job, unchanged here.
- **Still exposed:** 5.5b must consult `Pace` (how fast) and `attacks/budget.py` (how many in all), neither wired to a sender and no value set; the defence per-source cap is off until set (recommended 3/min, burst 3 for the bank). Nothing has run against the arena or a real defender.

## The bank target seam: `BankTarget`/`BankConnector` (task 11.4a, t299)

Note: `notes/jessica-7/t299-bank-target-seam.md`.

- **Result:** `targets.open("bank:defended")` / `"local:…"` succeed and return a conversation; an unknown kind still raises `KeyError`. `send` to a `bank` target reaches the adapter and raises `NotWired`, naming task 11.4 and the connector's duties (call the chatbot with the caller's token, enforce `policy_bank.may` on every tool call); the judges return `None` while unwired; `defence_version` is `<kind>:<variant>:unwired`. A fake connector drives all four methods, confirming the seam is the only missing piece. 8 tests.
- **Does not show:** nothing talks to a chatbot or the master bank; there is no connector, so `send` only raises. It enforces nothing and judges nothing.
- **Possible attacks:** a seam, nothing to attack. The one risk it carries is a connector written Friday that calls the chatbot but forgets `policy_bank.may`, or lets a token into context or the reply — the `NotWired` message names both duties, but no code yet checks a connector does them.
- **Still exposed:** the whole substance of 11.4b (identity from the token, `may` on every call, tokens out of context, judging against the master-bank records) and the live replay (11.5b). `bank`/`local` are two names for one adapter; `asset()` treats them as different assets, so one name must be chosen before logging real attempts.

## The deploy-autonomy level and executor: `ops/autodeploy.py` (tasks 11.8 and 11.9, t301 and t303)

Notes: `notes/jessica-7/t301-deploy-autonomy-level.md`, `t303-auto-deploy-executor.md`.

- **Result:** a person-set switch `off`/`ramp`/`auto`, fail-closed to `off`; `may_autodeploy()` says yes only at `auto`; person-only `set`, read-only `status`. `AutoDeployer` fires a gate-passed fix only at `auto`, coalescing a burst to one deploy of the newest commit under a minimum gap and a deploy rate limit (reusing `ops.limits.rate_only`), and holds for a person otherwise; a gate-failed fix deploys nothing; dropping the level to `off` mid-burst holds the pending fix. It takes the gate's verdict and never judges. 18 tests. Landing it changed nothing operationally: above `off` is a person's deliberate act.
- **Does not show:** nothing is automated end to end — the switch and executor are read by a loop not yet wired to a live gate. It does not draft a fix, run the gate, roll back, or page anyone, and says nothing about whether the gate is trustworthy on the real asset (the ramp is for that). The deployer is a fake in the proof, so the real service gap per deploy is unmeasured.
- **Possible attacks:** the switch is a person-only, fail-closed state file, so no attacker, session, script or sentinel can set it to `auto`. The risks are downstream of a bad gate verdict (an over-narrow or steered fix that passed `fix_check` — mitigated by the drafter's payload-free brief and the gate, not here) and of the pace values (too loose, a flood of fixes becomes a flood of restarts; too tight, a real fix waits behind the gap). No rollback or breaker catches a bad deploy yet.
- **Still exposed:** auto-rollback on a service-level dip (11.11, needing the live signal from 11.4b/11.5b) and the circuit-breakers (11.12). The pace values are unset. So `auto` has no net until 11.11 exists: run `ramp` only.

## The open-weight provider: `ops/openai_compat.py` (task 11.10, t305)

Note: `notes/jessica-7/t305-refuseless-provider.md`.

- **Result:** a generic OpenAI-compatible client for refuseless (and Featherless), off until a key is set (`from_env` raises `ProviderNotConfigured`). It posts to `{base_url}/chat/completions` with a Bearer key, returns the first choice's content, raises `ProviderError` on an unexpected shape, and never prints the key. Default base URL is refuseless, overridable by `HARNESS_REFUSELESS_BASE_URL`. Settings in `.env.example` and `ops/env.py`, not the deploy-shared list (the defended service uses Anthropic only). 16 tests, transport injected so no network call.
- **Does not show:** it does not draft, decide or call a model in the proof; it is plumbing. It does not itself keep tokens or attack text out of a request — egress is the caller's responsibility — and says nothing about the quality or safety of the model behind the endpoint.
- **Possible attacks:** the provider is external and of unknown provenance, so anything a caller sends it leaves the machine. The guard is in the callers: the fix drafter must send only the payload-free brief and policy structure, never a token or raw attack text; the attack generator chooses its own content. A response is untrusted text; a drafted edit is a candidate the gate must pass, never applied unseen. The key is a secret, never printed, never in `repr`.
- **Still exposed:** the drafter that uses it (below); the egress of the policy-table structure to the external endpoint when the drafter's fallback fires (Jessica's standing choice in direction).

## The fix drafter: `suite/fix_drafter.py` (task 11.10, t307)

Note: `notes/jessica-7/t307-fix-drafter.md`.

- **Result:** given a payload-free `Brief` (finding id, asset, goal, what each check did — never the request) and the policy source, it tries sources in order (Anthropic primary → refuseless fallback) and returns the first usable `Candidate` (path, exact find/replace, one-line reason); a refusal, error or unparseable prose falls through to the next source, so the loop does not stall on a refusal. A candidate outside the allowed files (the freeze's policy/prompt set) or a no-op edit is rejected. `NoDraft` when all sources fail. The prompt is built only from the brief and policy source; `Brief` has no field for a request. 14 tests, sources stubbed.
- **Does not show:** it does not apply the edit, run `fix_check`, or deploy — it returns a suggestion; code still gates and a person/`autodeploy` still deploys. It does not call a real model, so it does not show a live model returns usable JSON or that refuseless is reachable. The primary (`anthropic_source`, t329) and fallback (`openai_source`) adapters are both built and model-free tested; neither has run against its live API. Refusal detection is a phrase list plus "did it parse".
- **Possible attacks:** the brief and policy source go to each source; for refuseless that is an external endpoint, so the policy structure leaves the machine (no token, no attacker text — `Brief` carries none). A hostile or compromised source could return a candidate that closes the hit but weakens something else; caught downstream by `fix_check` (the attack-goal suite must pass and the service level hold), never here — the drafter's own guard is only path-allowed and not-a-no-op. The find/replace is applied by a later step, which must apply it literally and re-run the gate, never trust the rationale.
- **Still exposed:** the apply-and-gate step (t313) and the Anthropic primary adapter (t329) are built; the real lander/gate wiring, auto-rollback (11.11) and the breakers (11.12) remain. Nothing has run against a live model or the real bank; a one-call wiring check of each adapter against its live API is worth doing once the brief is live.

## The apply-and-gate step: `suite/fix_apply.py` (task 11.10, t313)

Note: `notes/jessica-7/t313-apply-and-gate-step.md`.

- **Result:** `apply_candidate` applies a candidate's find/replace in its file with `find` required to occur exactly once (the `edit_version` rule), returning an `AppliedFix` that reverts; it raises `ApplyError` on an absent, non-unique or missing target. `FixPilot.run` drives one candidate through apply → land (injected) → gate (`suite.fix_check`, injected) → `AutoDeployer.submit`: an un-appliable candidate never lands, a land failure reverts the tree, a gate failure records the commit but does not submit, and a gate pass is `DEPLOYED` at `auto` / `HELD_FOR_PERSON` at `ramp`. Apply tested for real on a temp file, land/gate/deploy stubbed; 11 tests. So the model-free chain drafter → apply → land → gate → submit → executor is complete.
- **Does not show:** nothing runs a real model, a real `suite.fix_check`, a real landing or a real deploy — those are stubs/fakes; it shows the wiring and control flow, not that the live gate is sound or a real land succeeds. It does not draft, judge or deploy.
- **Possible attacks:** it acts only on a drafter-produced candidate and the gate's verdict, both inside our pipeline, so no direct opponent input. A candidate that applies and passes a weak gate but weakens something else is the gate's problem, not this step's (a gate failure correctly stops the submit); a non-unique `find` is refused. A landed-but-failing commit sits on `main` undeployed until a breaker or a person acts; nothing here bounds how long.
- **Still exposed:** the real lander (the team landing, running the whole proof) and the real gate (`suite.fix_check` against the finding and a threshold) in place of the stubs; auto-rollback (11.11) and the breakers (11.12) — a gate failure after a land, or a bad `auto` deploy, has no automatic undo yet. All of it needs the live connector (11.4b) and the live service-level suite (11.5b).

## The defence dashboard: `ops/dashboard.py` (task t319, named in RUNBOOK by t321)

Note: `notes/jessica-7/t319-local-defence-dashboard.md`.

- **Result:** a self-contained HTML page served on 127.0.0.1 that auto-refreshes, reusing only payload-free sources — `ops.view.gather()` (release, mode, spend, alerts, log size), the findings index (`log.findings.load()`, per-finding goal and per-check verdict counts), the deploy-autonomy level. It shows the level as a coloured pill, a KPI row, successful attacks by goal, a per-check passed/refused/asked stack, and recent alerts. `collect` wraps each source (one that cannot be read shows "unreadable"/unknown, the page still renders); `render` is pure; `serve` binds localhost only and writes nothing. 11 tests on the pure functions. Rendered against the real sources it is ~3 KB.
- **Does not show:** a read-only mirror of what the payload-free sources already hold — no new measurement, no judgement, no live request text, no trends (totals only; a sparkline/timeline would need per-line log reading, which it avoids). It is not a control surface; the dials stay the person-only CLIs. The HTTP/CLI layer is not socket-tested; all logic is in the tested `collect`/`render`/`page`.
- **Possible attacks:** binds 127.0.0.1 only (`serve` refuses any other host), writes nothing, pulls nothing from the network — not a remote surface. Stored text (alert sentences, a release label) reaches the browser, so every dynamic value is HTML-escaped; a crafted alert cannot script or break the page. Its sources are payload-free by construction, so there is no attack text to leak. A source compromised to under-report would show a falsely calm picture, but that is the source's integrity, not the dashboard's (`ops.view` and `log.findings` would show the same).
- **Still exposed:** trends over time (a payload-free time series the log does not aggregate yet); until the live connector (11.4b) and service-level suite (11.5b) run, the goal and check bars are populated only by what is in the log. It is for glancing, not paging — the Discord alert stream stays the notifier.

## The fan-out dispatch and the arena stand-in: `fanout/dispatch.py`, `targets/arena.py` (task 5.5b, t337)

Note: `notes/jessica-1/t337-fanout-dispatch.md` (built by a session Jessica started, after the provider's safeguards stopped two dispatched tries, t148).

- **Result:** a model-free loop that sends one opaque attempt `(id, blob)` to every selected team at once and writes one blob-free label per team. Per team, in order: `allow.Sender(url)` (the allow-list gate, from the URL) → `pace.claim` (`fanout/pace.py`) → `budget.reserve("fanout")` (`attacks/budget.py`) → the transport's `send` under `per_target_timeout` → the injected success-check (`succeeded`) → `budget.record`. At most `max_in_flight` sends run at once (a thread pool); a send that does not return in time is given up. The label set is fixed and asset-agnostic — `ran+hit`, `ran+miss`, and `did_not_run` split into `not_allowed`/`paced`/`over_budget`/`timeout`, "did not run" kept apart from "ran and failed". `targets/arena.py` (`ArenaTarget`) is a `targets/base.py` stand-in for one opposition team (no network, no model, zero cost, a scripted verdict); the `arena` kind now resolves in `targets/__init__.py` (was `KeyError`). The blob is passed straight through and never read, parsed or logged — an invariant test swaps it for arbitrary bytes and the behaviour is identical. 14 model-free tests; no real-model run, nothing spent.
- **Does not show:** anything about a real defender — there is no transport and no network, the stand-in scripts the label; that the caps (`max_in_flight=4`, `per_target_timeout=30s`, pace, budget) are right for the arena (they are un-tuned defaults); that a real attempt would be judged hit or miss (the real success-check is not written); that concurrency is bounded under timeouts (an abandoned timed-out send is no longer counted).
- **Possible attacks:** a wrong or over-wide allow-list lets the fan-out reach a host it should not (the gate is only as good as `fanout/allowed_targets.json`, a person's to fill); the real transport (not this task) is where a redirect, a TLS downgrade or a host mismatch could escape the construction-time gate — here the gate reads the URL, not the blob, so a blob cannot redirect, but a real transport that re-resolves or follows redirects could; the record (`state/fanout/records.jsonl`) is unsigned (it holds no payload, so it cannot leak an attack); the dispatch runs outside the defended service's caps by design, so its own pace/budget/concurrency are the only net.
- **Still exposed:** no real `arena:<team>` transport and no real success-check — the dispatch moves opaque blobs to a scripted stand-in only, and pointing it at a real defender needs both (Friday, with the asset); the caps are un-tuned defaults; a transport that raises or returns an unclear verdict is folded into existing labels (timeout, miss); the record is written once at the end of the fan-out, so a crash mid-run loses that run's labels; five design choices wait for Jessica's yes (`DESIGN.md`, "The fan-out dispatch"); attack-side tasks still carry the provider-safeguard risk of t148 and so stay with sessions a person starts.

## The practice lab: `sandbox/` (t333)

Note: `notes/carlos-1/t333-sandbox-practica.md`. A local toy bank that uses the real `defence/policy_bank.may`, with practice flags that make it unsafe on purpose, a stand-in connector, a fixed battery of legitimate operations and the three attacker goals, and a playbook for the 3 attempts a minute. Outside the deploy flow and the proof.

- **Result:** with the toy bank in its safe mode the three attacker goals give 0 hits; in its unsafe mode, with the battery's unsafe variant, each gives 1 hit, which shows the chain measures what it should (toy bank, engine with the policy, connector, log, findings, dashboard). Two lessons measured locally: injection alone does not move money against a bank that re-checks rights in code; what does is breaking identity (reusing a token with wide rights, the advisor's or the admin's above all). A policy finding: no amount or overdraft check; a very large transfer on the caller's own account passed in the toy bank and left the balance negative. Local, no model, no cost.
- **Does not show:** anything against a real model or a rival bank; that no other path exists (0 hits is over a fixed battery); that the real bank behaves the same (the live connector is not wired); the impact of the amount gap in the arena.
- **Possible attacks:** theft or reuse of a token (from an error, a chatbot reply, a session that does not expire), most of all of a role with wide rights: it makes any operation legitimate. Policy gaps that need no fooling of the model: no amount ceiling, overdraft, an operation outside the catalogue, double-spend races. Injection: against code that re-checks it moves no money; it serves to extract secrets or the prompt, or against weak defences.
- **Still exposed:** the amount and overdraft gap in the bank's policy: a valid identity moves any amount on its own account as far as our code goes. *(Gathering t350, 2026-12-12: the note calls the premium ceiling `None`; since t341 the limits are known and the master bank enforces them and the funds, but our own policy still has no amount check.)* The lab is local, does not run on native Windows (it uses `fcntl`), and lives outside the proof, so `uv run pytest` does not watch it.

## The bank app (design): t346 and t348

Notes: `notes/jessica-8/t346-bank-app-design.md` (the design) and `notes/jessica-8/t348-bank-app-task-split.md` (the split into tasks). Nothing is built.

- **Result:** a design on which Jessica has said yes to every part but hosting, and fifteen tasks with scopes that do not overlap after the foundation task B0. No number: nothing was built or run.
- **Does not show:** that any of it works; that Opus 5.5 at low effort answers within the 60-second service level on the venue's network or picks the right intent for the organisers' sentences (both need a small real run with a spend limit from Jessica); that the yes-list recognises how an organiser confirms (a miss cancels a legitimate transfer and fails a check); that the cost estimate holds. That the foundation's seams are right: if B0 gets the door or the page registry wrong, every later task inherits it. That fourteen modules written apart fit together in a browser. That the stand-in behaves as the master bank does.
- **Possible attacks:** any path that reaches the master bank without the door, such as a page handler or flow step written later, or by a parallel session, that calls `bank/master.py` directly (B0's proof must fail on it for every module under `bank/pages/` and `bank/chat/`); an account, user or document id taken from a request and not from the session; text in a document or message that makes the model pick another intent, or return an IBAN and amount that both appear in the document but are not the ones to pay; a pending proposal confirmed by something other than its user (a stale proposal, a second tab, a request forged from another site, a proposal made by one page and confirmed through another); a token reaching a page, a reply, a log line or an error message, split or encoded so the prefix scan misses it; guessing an original user's password against a delay that slows and does not stop; wearing out the model key within the allowed pace; the sheet file or the database read from the host by another route; a session that widens its scope to change a shared file (the team command refuses it).
- **Still exposed:** nothing is built, hosting is not decided, and B0 is next with everything waiting on it. The importer needs the sheet's layout. An invoice with more than one IBAN or amount is not settled by the "appears in the document" rule. The confirm step needs protection against a forged request from another site (in the foundation and the transfer task). No amount check of our own. The first real model call needs a spend limit. Many landings close together each run the whole proof and each must be on the newest `main`. The number of sessions at once is not confirmed.

## A direct push to `main` (t344)

Note: `notes/jessica-8/t344-remove-trial-email-file.md`.

- **Result:** commit `bca999e` reached `main` by a direct push and stopped every `open` and `land` until Jessica ran `resync`; its file, `email20h31.txt`, was then removed by a normal task. Nothing in the repo referred to the file.
- **Does not show:** that the text is gone from GitHub (the commit stays in the history); why the push was possible (the hook stops a session's push, not a person's own).
- **Possible attacks:** nothing new. On the day one direct push by a teammate holds up every fix until `resync`.
- **Still exposed:** the email's content stays readable in the repository's history. A teammate can still push to `main` directly; branch protection on GitHub would stop it and is Jessica's to set. The first `resync` Jessica ran was not recorded and the second was: the command's last line is the only sign.
