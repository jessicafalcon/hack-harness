# hack-harness

The team's harness for the Paris AI Hackathon, Cybersecurity Edition: an authorised attack-and-defend competition. We defend one AI system (the asset) while up to 19 other teams send it requests, and we send attempts to theirs. This repo is the tooling for that: the defence checks, the test suite, the log, the alerts, and the rules that let four people and their coding agents work on one repo without stepping on each other.

*Written 2026-12-11. For the state of the work after that date, read "Where we are" at the top of `PLAN.md`.*

## Start here

1. **Do `SETUP.md`.** About 30 minutes: tools, clone, the proof, your keys, and one small landing of your own.
2. **Read this page** for how the pieces fit.
3. **Read "Across everything" in `EXPOSURES.md`:** what the defence does not cover.

Your coding agent does not need any of this pasted in: `CLAUDE.md` is loaded into every session started in this folder, and a hook adds the current state from `PLAN.md`.

## What you need installed

| What | Check |
|---|---|
| Git 2.38 or later | `git --version` |
| `uv` (it installs Python 3.12 and the dependencies) | `uv --version` |
| GitHub CLI, logged in | `gh auth status` |
| `python3` on the path | `python3 --version` |
| Claude Code | `claude --version` |
| Write access to this repo, and the team's Discord server | Jessica invites you |

Then, in the clone:

```
uv run pytest                 # the whole proof: over 1,100 tests, no model, no key, about 95 seconds
cp .env.example .env          # fill in your keys yourself, in an editor
uv run python -m ops.env      # which settings are present; never shows a value
```

Never paste a key into an agent session or the channel, and never ask an agent to open `.env`.

## How it works

**The defended system.** Around the model sit checks written as code in `defence/`: where data came from, a gate on tool calls, a scope and a plan for the task, a table of permitted tools, and a scan of what goes out. Code decides; no model judges or filters. What is specific to one asset lives in two files per target: `targets/<target>.py` and `defence/policy_<target>.py`. Only Anthropic models are used for the defence.

**One log.** Every attempt, ours or another team's, is one line in an append-only file under `log/`. The log can hold attack text, so no agent reads it. Agents and terminals use the views without payloads: `uv run python -m log` and `uv run python -m log.findings`.

**The suite** (`suite/`) replays normal tasks and attacker goals against a target and says what passed. `uv run python -m suite.replay --target <target> --normal --goals` is the full run; on a scripted target it is free.

**Live operations** (`ops/`, `recorder/`, `sentinel/`), all on one laptop, Jessica's:

- `ops.deploy` says which release is live and where a rollback goes.
- `ops.mode` is safe mode (normal, read-only, off); `ops.spend` is the spend cap; `ops.freeze` is the landing freeze.
- The recorder captures incoming requests and marks which got through.
- The sentinel looks at the log, the release, the spend and the team ledger, and posts an alert to Discord. It only alerts; it never changes anything.
- `uv run python -m ops.view` is one screen of all of it.

**When an attack gets through** (the hotfix loop; the steps are in `CLAUDE.md` under "After a hit alert"): the alert carries a log ID; `suite.hotfix` saves the hit and reproduces it; someone writes the fix; `suite.fix_check` says in one line whether it holds; a person deploys. A second person later runs the same check on attacks the fix writer never saw.

**The attack side** (`attacks/`, `fanout/`): techniques, a corpus that people write by hand, a budget per loop that refuses when it is used up, and a list of allowed targets with nothing on it until a person adds one. The loops that send attempts are not built yet.

## How work gets done

One small task at a time, each with its tests, landed through the team command. `SETUP.md` section 6 walks through it; the short version:

```
uv run python -m ops.team status
uv run python -m ops.team open --as <you>-1 --scope <the files the task changes> notes/<you>-1/
# work in the folder it prints, not in the main checkout
uv run python -m ops.team land -m "what the change does"
git pull --ff-only            # afterwards, in the main checkout
```

- **A scope is exclusive.** While your task is open nobody else can change those paths, so claim only what the task needs.
- **`land` runs the whole proof** and sends the change only if it passes. Nobody runs `git push`.
- **Each task writes one note** under `notes/<session>/`: what was built, the result, what it does not show, how it could be attacked, what is still exposed, and what was decided. The shared records (`PLAN.md`, `DESIGN.md`, `EXPOSURES.md`, `FINDINGS.md`) are brought up to date from the notes by a separate gathering task.
- **A few paths wait for Jessica's yes at landing:** `defence/`, `CLAUDE.md`, `.claude/`, `pyproject.toml`, `uv.lock` and the team files. Everything else lands on the proof alone.
- **Sessions without a person.** `ops.dispatch` can keep a queue of tasks worked by headless sessions. On Jessica's laptop a session is closed after 30 minutes and one run starts at most 10. Starting it is a person's command.

## Rules that matter most

1. **Attack text stays out of agent sessions and out of the channel.** No agent reads `log/*.jsonl`, `attacks/corpora/`, `suite/fixtures/` or `suite/near/`. In the channel: log IDs and finding IDs, never the text.
2. **Describe an attack as a mechanism,** never as a string someone could copy and send.
3. **No run against a real model without a spend limit from Jessica.**
4. **Some commands are a person's, in their own terminal:** deploy, rollback, safe mode, the spend lift, the freeze, approve, halt. `SETUP.md` section 7 lists them. Do not ask an agent to run them.
5. **When a hook or a command refuses, do what its message says.** Do not look for a way round.

## Where the project is at (2026-12-11)

**Built and proven without a model:**

- The defence checks and three structural patterns, measured on a public benchmark (AgentDojo) as a stand-in for the asset.
- The suite, the log, the findings index, and the hotfix loop from alert to "the fix holds".
- Deploy, rollback, safe mode, the spend cap, rate limits, the freeze, and the one-screen view.
- The recorder behind an HTTP address, against a stand-in asset.
- The sentinel and its watchdog over the team ledger, the queue and the budgets.
- The team command, its hook, the queue and the dispatcher.

**Waiting for the asset.** We do not know yet what system we defend. Until then: no full real-model runs, no asset-specific policy, and no values for the service's spend cap or the attack budgets.

**Waiting for people:**

- Each teammate's first landing from their own laptop (`SETUP.md` section 10). Nothing has been tried on a second laptop yet.
- The rehearsal (`REHEARSAL.md`): the timed run and the drills.
- The attack corpus and the stand-in arena, which Jessica is building.

**Decided for the day of the event** (`DESIGN.md`, "Decisions for the day of the event"):

- One laptop, Jessica's, runs the service, the sentinel and the log.
- A fix to the asset's policy lands on the proof and `suite.fix_check`; the deploy stays a person's.
- The check on held-back cases does not hold back a deploy; a second person runs it as soon as they are free.

## Where to read more

| File | What it holds |
|---|---|
| `SETUP.md` | Your first half hour, and the commands only a person runs |
| `PLAN.md` | Phases and tasks with their status. Start at "Where we are" |
| `DESIGN.md` | Every decision, and why |
| `EXPOSURES.md` | For each thing built: what it showed, what it does not show, how it could be attacked |
| `FINDINGS.md` | What has been measured. "Current truths" is one screen |
| `REHEARSAL.md` | The checklist for the rehearsal |
| `CLAUDE.md` | The rules your agent works by, and the full list of commands |
| `notes/` | One note per task; newer than the files above until gathered |
