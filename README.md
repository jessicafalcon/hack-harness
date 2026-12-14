# hack-harness

A harness for defending an AI system in an attack-and-defend security competition, and for letting several people and their coding agents work on one repository without stepping on each other.

It was built by a four-person team for the Paris AI Hackathon, Cybersecurity Edition (December 2026), an authorised competition in which each team runs a bank with an AI chatbot, defends it against the other teams, and tries the other teams' banks in turn. The repository is published as it was worked on: the code, the tests, and the full written record of what was decided, measured and left open.

## What is in it

**A defence built from code, not from a model that judges.** Around the model sit checks in `defence/`: where each piece of data came from (provenance), a gate on tool calls, a scope and a plan for the task, a fixed table of permitted tools, a dual-LLM pattern that keeps untrusted text away from the model that acts, and a scan of what goes out. The rule throughout is "code decides, models assist": no model is used to judge or filter a request.

**A bank with a chatbot** (`bank/`). The asset the team defended: accounts, transfers, scheduled payments, invoices, sign-up, an advisor role and an admin role. Every page and flow goes through one door (`bank/door.py`) that takes identity from the session and asks one policy function (`defence/policy_bank.py`, deny by default) on every operation. Money moves only by propose, show, confirm. The chatbot routes fixed flows by code first; the model is limited to closed outputs (an intent from a fixed list, an IBAN, an amount) and to wording. It runs against a stand-in master bank in memory, so everything here works without the competition's servers.

**A test suite that replays normal tasks and attacker goals** (`suite/`, `targets/`). The same adapter contract covers the public AgentDojo benchmark, the bank, and scripted agents that cost nothing to run. Each measurement script says what a check costs normal use and what it stops.

**One log and a payload-free view of it** (`log/`). Every attempt is one line in an append-only file. The log can hold attack text, so agents never read it; they read `python -m log` and the findings index (`python -m log.findings`), which carry IDs, verdicts and counts only.

**Live operations** (`ops/`, `recorder/`, `sentinel/`): deploy and rollback, safe mode (normal, read-only, off), a spend cap, rate limits, a landing freeze, a one-screen view and a local dashboard, and a sentinel that watches the log and the bank's audit table and posts alerts. The sentinel only alerts; it changes nothing.

**A hotfix loop** from alert to "the fix holds": save the hit as a fixture, reproduce it, write or draft a fix from a brief that never contains the request, and gate it with one command (`suite.fix_check`) that runs the proof, replays the hit, and checks that normal requests are still served. A second person then checks the fix against cases its writer never saw.

**A team protocol for people and agents** (`ops/team*.py`, `ops/dispatch.py`, `ops/queue.py`, `CLAUDE.md`). A task claims an exclusive scope of paths, works in its own folder, and lands only if the whole proof passes; a ledger on a separate branch records every claim and landing, and a hook refuses edits outside the scope. A dispatcher can keep a queue of tasks worked by headless sessions. `suite/team_count.py` checks the rules under every order of events.

**The attack side** (`attacks/`, `fanout/`, `sandbox/`): a table of techniques, a loader for a corpus that people write by hand (the corpus itself is not in the repository), a budget per loop that refuses when used up, a pace limit, an allow-list of targets, and a local practice bank.

## The written record

Most of this repository is prose, and it is meant to be read.

| File | What it holds |
|---|---|
| `DESIGN.md` | Every decision, and why |
| `PLAN.md` | Phases and tasks with their status. Start at "Where we are" |
| `FINDINGS.md` | What was measured. "Current truths" is one screen |
| `EXPOSURES.md` | For each thing built: what it showed, what it does not show, how it could be attacked, what is still open |
| `RESEARCH.md` | The literature behind the design |
| `notes/` | One note per task, in the same four parts, written by the session that did the task |
| `CLAUDE.md` | The rules the coding agents work by, and the full list of commands |
| `SETUP.md`, `REHEARSAL.md`, `RUNBOOK.md` | A teammate's first half hour, the rehearsal checklist, and what to run during the event |

Attacks are recorded as mechanisms, never as text that could be copied and sent.

## Running it

You need Git 2.38 or later, [`uv`](https://docs.astral.sh/uv/) (it installs Python 3.12 and the dependencies) and `python3` on the path.

```
uv run pytest -m "not team"   # the proof without the team-rule tests: about 30 seconds, no model, no key
uv run pytest                 # the whole proof: over 1,800 tests, about 95 seconds
```

A few things to try, none of which needs a model, a key or the network:

```
uv run python suite/bank_count.py     # the bank's policy over every role and operation, and the three attacker goals
uv run python -m suite.replay --target bank:defended:standin --normal --goals --n 1
uv run python suite/gate_count.py     # what the gate, scope and plan cost and stop, with a scripted agent
uv run python -m ops.deploy drill     # deploy and rollback on a stand-in service in a throwaway repository
```

Runs against a real model cost money and need keys: copy `.env.example` to `.env`, fill it in yourself, and check with `uv run python -m ops.env`, which shows each setting as set or missing and never prints a value. `CLAUDE.md`, under "Commands", lists every command with what it costs and how long it takes.

## What to keep in mind

- **It was built in about a week for one event.** Many commands and documents assume that team's setup: one laptop that runs the service, a Discord channel, named owners for some paths. The team commands (`ops.team open`, `land`) expect write access to the team's own remote and will not work from a fork without changes.
- **The numbers have limits, and the records state them.** Most results come from scripted agents or small real-model samples, not full runs. Read the "Does not show" part of a result before quoting it.
- **Not in the repository:** the request log, the attack corpus, the saved fixtures of hits, the near-miss requests, the runtime state and every key or token. They are ignored by Git on purpose.
- **It is not a product.** Nothing here has been reviewed for use outside the competition, and the defence's known gaps are listed in `EXPOSURES.md` under "Across everything".
