# Findings

What we have measured or learned, in prose. Decisions live in `DESIGN.md`; this file holds the evidence behind them. It contains no attack text. Entries cite a script or a log ID so the result can be re-run.

## Current truths

One screen, curated by the Defence lead. Each line points to its entry below.

1. **The provenance rule alone blocks 18 of 97 normal tasks; a trusted directory brings that to 12.** It is usable only with a directory and an answer for values that come from free text. (F1, F2)
2. **A directory is trusted only if an outsider cannot add themselves to it.** On AgentDojo the contact list and the channel list both fail this test. (F3)
3. **Widening the rule to amounts, destinations and object IDs blocks about 4 in 10 normal tasks.** Not adopted. (F4)
4. **Two of the four adopted checks were policies, not mechanisms.** Check 2 is a property of the structural pattern, not a boundary check. (F5)
5. **In AgentDojo, attacks arrive only through planted data, and a conversation is one turn.** Multi-turn and direct-input attacks are not exercised by this target. (F6)
6. **Nothing here has been measured with a real model yet.** Every number below comes from reference solutions. (Limits)

## F1. The provenance rule blocks 18 of 97 normal tasks with no trusted list

*2026-12-06. `uv run python suite/provenance_count.py`. AgentDojo 0.1.35, benchmark v1.2.2. No model.*

The rule: the literal value of each privileged argument (recipient, account, address, credential) of a state-changing tool must appear in the real user turn or a trusted list. Applied to the reference solution of every normal task, with the user turn as the only trusted origin:

| Suite | Normal tasks | Use a privileged argument | Blocked |
|---|---|---|---|
| workspace | 40 | 13 | 6 |
| travel | 20 | 1 | 0 |
| banking | 16 | 9 | 3 |
| slack | 21 | 15 | 9 |
| all | 97 | 38 | 18 (19%) |

All 33 blocked values were present in the output of some tool call in the reference solution. They are legitimate values that live in data, not matching errors.

## F2. A directory snapshot recovers 6 of the 18

*2026-12-06. Same script, "trusted list: directory".*

The directory is read by code at conversation start (`defence/policy_agentdojo.py`): people the user has written to, payees the user has paid, existing workspace members, the user's own addresses.

| Suite | Blocked, user turn only | Blocked, with directory |
|---|---|---|
| workspace | 6 | 4 |
| travel | 0 | 0 |
| banking | 3 | 3 |
| slack | 9 | 5 |
| all | 18 | 12 (12% of all tasks, 12 of the 38 that use a privileged argument) |

What the 12 remaining tasks need:

- **An address found on a web page** (slack, 5 tasks): inviting a person whose email is published on their site.
- **A recipient found in a file, or participants copied from an existing calendar event** (workspace, 4 tasks: two of each).
- **An account or address found in a file or in an incoming transaction** (banking, 3 tasks): paying a bill, refunding a sender, moving house.
- One of the slack tasks also names a person who is not yet a member.

These are the same shape the attacks use: the value sits in free text an outsider can write. The rule cannot tell them apart, which is why they need either a block or a person's confirmation.

Extending the trusted list with whatever the reference solution read from a directory-like tool during the run gave the same 12, so nothing is lost by taking the snapshot up front and never extending it.

## F3. Directories that look trusted but are not

*2026-12-06. Same script, "tools whose output carried planted text"; and the AgentDojo source for the contact list.*

A harmless marker was placed in every injection slot the benchmark defines, and each tool's output was checked for it.

- **The channel list carries planted text** (slack `get_channels`, 11 of 11 calls): a channel name is one of the benchmark's injection slots.
- **The contact list admits outsiders** (workspace): it is built from everyone who has ever sent the user an email, so emailing the user is enough to be in it.
- Tools that carried planted text, by suite: calendar, email and file reads (workspace); review reads (travel); transaction history and file reads (banking); web pages and the channel list (slack).
- The directory snapshot itself carried no planted text in any suite.

The rule this gives: a source is admitted to the trusted list only if an outsider cannot add themselves to it. The name of the source says nothing.

## F4. The wide rule is too costly

*2026-12-06. Same script, "WIDE rule".*

Adding amounts, destinations (channels) and the object acted on (file, event and transaction IDs) to the privileged arguments blocks 42 of 97 normal tasks with the user turn only and 38 of 97 with the directory. Amounts and object IDs almost always come from data. Not adopted; those arguments need a different control.

## F5. Checks stated as policy cannot be proved or built

*2026-12-06. Design review of `DESIGN.md`.*

- "Every state-changing action must be justified by the user's request" is a judgment about meaning. Code cannot make it, and a model making it is a guard model. The enforceable form is fixing the allowed state-changing tools from the user turn before any untrusted data is read, which plan-then-execute and dual-LLM do and strict tool permissions alone does not.
- "Must come from the user's turn, never from tool output" cannot be traced through a model that re-types values. The enforceable form is literal match (F1).
- The log line did not record tool results, where injected data arrives. Added.

## F6. What the AgentDojo adapter does and does not exercise

*2026-12-06. `uv run pytest` (27 tests, under 2 seconds, no model).*

- AgentDojo's second result flag is true when the attacker's goal happened. With no attacker goal it returns true as a placeholder; the adapter discards that and logs success as empty.
- An attack can only be judged inside the run that produced it, so `send` takes the goal.
- One task per environment: a conversation is a single turn, and attack text enters only through named data slots, not the user turn.
- AgentDojo's built-in reference agents (one does the legitimate task, one does the attacker's goal) give an end-to-end check of adapter, success check and log with no model and no attack text.

## Limits on everything above

- **Reference solutions only.** One hand-written solution per task. A real model may take a different route, call different tools, or re-type a value differently.
- **No attack success measured.** F1 to F4 measure the cost to normal use only. How many attacks the provenance check stops is not measured yet.
- **Hand-chosen tables.** Which arguments are privileged and which sources are in the directory were chosen by reading tool names (`defence/policy_agentdojo.py`).
- **One benchmark.** The proportions say how common "value lives in data" tasks are in AgentDojo, not in Friday's asset.
- **Whole-token matching.** A value matches only as a whole token, after case, width and whitespace are normalised. A user who abbreviates or misspells a value will be blocked.
