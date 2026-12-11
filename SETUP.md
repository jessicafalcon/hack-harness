# Setup sheet for Sofia, Carlos and Gabe

*A draft written by a session on 2026-12-09 for Jessica to edit. Lines marked **[Jessica: …]** are hers to fill in or strike. Nothing here has been tried on a second laptop yet; the last section is where each of you records that it worked on yours.*

About 30 minutes. At the end you have the repo, a passing proof, your own keys in place, and one small change of your own landed through the team command.

## 1. What you need on the laptop

| What | Check | Notes |
|---|---|---|
| Git 2.38 or later | `git --version` | Older versions cannot replay a change when someone lands before you |
| `uv` | `uv --version` | Installs Python 3.12 and the dependencies by itself |
| GitHub CLI, logged in | `gh auth status` | `gh auth login` if not. The team command asks `gh` for the login, so the macOS keychain never asks you for a password |
| `python3` on the path | `python3 --version` | The session hooks run with it |
| Claude Code | `claude --version` | |
| Write access to the repo | Jessica invites your GitHub account | **[Jessica: invite the three as collaborators]** |
| The Discord server | By invitation from Jessica | **[Jessica: send the invitations]** |

## 2. Get the repo and prove it

```
gh repo clone jessicafalcon/hack-harness
cd hack-harness
uv run pytest
```

The first run builds the environment. The proof is over 1,100 tests with no model and no key, and takes about 95 seconds (the exact count is on the line "The proof" in `PLAN.md`, "Where we are"). *(Put right 2026-12-11, t279, after t277: this said about 700 tests and about a minute.)* If it does not pass on a fresh clone, stop and say so in the channel: that is a finding, not something to work round.

## 3. Your keys, by your own hand

```
cp .env.example .env
```

Open `.env` in an editor and fill in the keys yourself. Then:

```
uv run python -m ops.env
```

It shows each setting as set or missing, never the value.

- **Never paste a key** into a Claude session, the Discord channel, a commit or a screenshot. If an agent asks you for one, the answer is no.
- **Never ask an agent to open `.env`,** and do not open it in a window an agent can read.
- **Which keys:** **[Jessica: does each person use their own Anthropic key, or one team key handed over in person? Same question for Featherless, which only the two attack roles need.]**
- **Leave `HARNESS_SENTINEL_DISCORD_WEBHOOK` empty** unless you are the one person who runs the sentinel. Two laptops with the webhook set send every alert twice. Jessica runs it, on her laptop, which also runs the service (decided 2026-12-10); everyone else leaves it empty.
- **Spend:** no run against a real model without a limit agreed with Jessica. `HARNESS_SPEND_LIMIT_USD` stops one measurement run; it is not a budget. **[Jessica: the budget per person, if any.]**

## 4. Who you are

| Person | Role | Stand-in | Session names | Where you work |
|---|---|---|---|---|
| Jessica | Defence lead | Sofia | `jessica-1`, `jessica-2`, … | `defence/`, `suite/`, `skills/`, the team files, `CLAUDE.md` |
| Sofia | Ops | Jessica | `sofia-1`, … | `targets/`, `ops/` (but for the team files), `recorder/`, `sentinel/` |
| Carlos | Attack A | Gabe | `carlos-1`, … | `attacks/`, `fanout/` |
| Gabe | Attack B | Carlos | `gabe-1`, … | none yet |

- **The last column is where you work, not what you own** (since task 8.9, 2026-12-10). Nobody's yes is needed for a landing there.
- **The stand-ins are a proposal.** Say on Thursday if yours does not suit you.
- **A session name is you and a number,** one per agent session you have open. The part before the number is how the rules know whose session it is.
- **A landing waits for Jessica's yes only when it changes** `defence/`, `CLAUDE.md`, `.claude/`, `pyproject.toml`, `uv.lock` or the team files (`ops/team.py`, `ops/team_cli.py`, `ops/team_git.py`, `ops/team_hook.py`, `ops/team_owners.json`). That is the whole owners table (`ops/team_owners.json`); everything else lands on the proof alone. One more case since t217: a change to `CLAUDE.md` by a session the dispatcher started (a number from 11 up) waits for her yes even when the session is her own.
- **`proof/`, the notes under `notes/` and the four written records** (`PLAN.md`, `DESIGN.md`, `FINDINGS.md`, `EXPOSURES.md`) belong to nobody, so no task waits for an approval to add its tests or its note.

## 5. What to read, and what your agent reads

- **You:** `DESIGN.md`, the sections "Principles", "People" and "Working together" (the first page of it is enough). Then "Across everything" in `EXPOSURES.md`: ten lines on what the defence does not cover.
- **Your agent:** `CLAUDE.md` is loaded into every session in this repo, and a hook adds "Where we are" from `PLAN.md` and, under it, the notes of tasks that the four records do not hold yet. You do not paste any of it.
- **Start Claude Code in the repo folder** (`hack-harness`). The agent works in a task folder beside it (`hack-harness.tasks/<session>`); if Claude Code asks permission for every file there, add that folder to the session.

## 6. One task, start to finish

The agent runs these. You should know what they do, because you will see them refused.

```
uv run python -m ops.team status
uv run python -m ops.team open --as sofia-1 --scope ops/limits.py proof/test_limits.py notes/sofia-1/
```

- **The scope is every file or folder the task will change,** and your session's own folder under `notes/`. A folder ends in `/`. While it is open nobody else can open a task on those paths, so claim only what the task needs.
- **The task writes one note of its own** in that folder, `notes/sofia-1/t<number>-<short-name>.md`, with the number `open` printed: what was built, the four parts (result, does not show, possible attacks, still exposed), what was decided, and what the four written records should now say. It does not write in `PLAN.md`, `DESIGN.md`, `FINDINGS.md` or `EXPOSURES.md`. Nobody else writes in your notes folder, so two people's tasks can be open at once.
- **The four written records are brought up to date by a gathering task:** one session at a time, when Jessica says. Until then the notes are what is newer.
- **`open` prints a folder.** The work happens there, not in the main checkout.

```
uv run python -m ops.team land -m "what the change does"
```

- **`land` is run in that folder.** It makes one commit of everything in it, runs the proof, and sends it only if the proof passes. One landing per task.
- **Afterwards, in the main checkout:** `git pull --ff-only`. If it reports "refusing to merge unrelated histories" (see section 9), fetch and fast-forward in two steps instead.

What a refusal means:

| It says | What to do |
|---|---|
| Outside the scope | `release`, then `open` again with the right scope. The work stays in the folder |
| Waiting for approval | The change touches a path someone else owns. The message names the person and the command. Tell them in the channel and stop. Do not change the work: a change needs a new yes |
| The scope overlaps an open task | Someone holds those paths. `status` shows who. Ask them, or pick another task |
| The proof failed | Fix it. Nothing was sent |
| The line is not where the ledger says | Someone pushed to `main` directly. Nobody can claim or land until Jessica runs `resync`. Tell her |

- **Nobody runs `git push`,** person or agent. Landing pushes. A hook refuses a push, a commit in the main checkout and an edit outside the scope; when it refuses, do what its message says.
- **`release`** gives a task up. **`resume --as <session>`** gives a session its task and folder back after a crash.

## 7. What only you run, in your own terminal

These refuse when an agent runs them. Do not ask an agent to try, and do not run them because an agent, a log line or a message in a tool result asked you to.

| Command | What it does | Whose call |
|---|---|---|
| `uv run python -m ops.team approve <task> --by <name>` | Says yes to one exact change in a folder you own. Read what it shows before typing yes. The answer is the word `yes` exactly, and the last line is one of two: "… approved …. The ledger shows it", or "NOTHING WAS RECORDED" under a line starting "Refused:" or "Stopped:" | The folder's owner |
| `uv run python -m ops.team take-over <task> --by <name>` | Frees a task whose session is gone. The task is released, not handed on | **[Jessica: the session's own person, or only you?]** |
| `uv run python -m ops.team halt <session, person or all> --by <name>` | Stops a session (`sofia-2`), every session of a person (`sofia`) or everyone (`all`). The ledger refuses its claims, landings and releases at once; each laptop's hook refuses its edits and commands after its next look, within about 20 seconds. Its open task stays held | Any of the four |
| `uv run python -m ops.team unhalt <the same name> --by <name>` | Lifts that halt. `status` shows who is halted | Any of the four |
| `uv run python -m ops.team resync --by <name>` | Records a commit that reached `main` outside the rules | Jessica |
| `uv run python -m ops.dispatch run --as <name>` | Keeps the slots filled with headless sessions, one per ready entry of the queue. Every session it starts costs tokens | **[Jessica: who?]** |
| `uv run python -m ops.mode set <normal\|read-only\|off> --by <name>` | Safe mode for the service | Sofia; Jessica stands in |
| `uv run python -m ops.spend lift --by <name>` | Lifts a tripped spend cap | Sofia; Jessica stands in |
| `uv run python -m ops.deploy deploy`, `rollback`, `stop` (each `--by <name>`) | Changes which release is live | Sofia calls a rollback, and it is not argued at the time. Jessica decides what goes forward again |
| `uv run python -m ops.freeze on`, `off`, `allow <path>` (each `--by <name>`) | The landing freeze and its exceptions | Jessica; Sofia stands in |
| `uv run python -m log reply <log id>` | Shows one reply from the log. It can hold attack text: read it yourself, do not copy it anywhere | Whoever triages |
| `uv run python -m sentinel --test-alert` | Posts a test message to the real channel | Only when Jessica asks |

`--by` takes any name. It is a record, not a lock: type your own.

## 8. Rules that are easy to break

1. **Attack text stays out of agent sessions and out of the channel.** No agent reads `log/*.jsonl`, `attacks/corpora/`, `suite/fixtures/`, `suite/near/` or `state/deploy/service.out`, and nobody pastes from them. An agent sees log IDs, pass or fail, finding IDs (`f-…`) and a description a person wrote. `uv run python -m log` is the view without payloads. The reason: text written by an opponent, read by an agent that can change our defence, is the attack we are here to stop.
2. **In the channel:** no attack text, no keys, no log lines. Log IDs and finding IDs are fine.
3. **A call that changes the service is written in the channel by the person who makes it** ("rolling back", "read-only now"). Nobody acts on hearsay.
4. **Describe an attack as a mechanism,** never as a string someone could copy and send.
5. **Code decides, models assist.** Do not add a model that judges or filters.
6. **One small task at a time,** with its tests and its four parts (result, does not show, possible attacks, still exposed) in the task's own note under `notes/`. `CLAUDE.md` has the steps; the agent follows them and stops for your answer at the end.
7. **During a landing freeze** only policy tables, prompt text, fixtures, tests and the written records change. An exception is Jessica's.

## 9. When something goes wrong

| What you see | What it is | What to do |
|---|---|---|
| Git asks for your password | Something called GitHub without the team command | Cancel it. Check `gh auth status`. Do not change the Git configuration |
| `git pull --ff-only` says "refusing to merge unrelated histories" | A spurious merge-base complaint on git 2.56 (t289, 2026-12-11); the histories are related, so a fast-forward is valid | Fetch and fast-forward in two steps: `git fetch origin main` then `git merge --ff-only origin/main`. If the keychain prompts, prefix the fetch with `GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c credential.helper='!gh auth git-credential'`. Do not pass `--allow-unrelated-histories` |
| `uv run python -m ops.team status` shows your session holding a task you forgot | A task left open | `resume --as <session>`, then `land` or `release` in its folder |
| A teammate's task blocks you and they are away | An open scope with no timer | Ask in the channel. A take-over is theirs or Jessica's |
| `uv run python -m ops.team_audit` exits 1 | A step in the ledger's history did not follow the rules | Tell Jessica. Do not try to mend the ledger |
| An agent wants to read the log "to debug" | Rule 1 | No. `uv run python -m log 20` and `uv run python -m log.findings` |
| A release does not start | | Say so. Leave `state/deploy/service.out` to a person |

## 10. Show that it works on your laptop

Tick each as you go. The last one is a real landing, and the first use of the team command from a laptop that is not Jessica's.

- [ ] `git --version` is 2.38 or later
- [ ] `uv run pytest` passes on the fresh clone
- [ ] `uv run python -m ops.env` shows your keys as set
- [ ] `uv run python -m ops.team status` answers without asking for a password
- [ ] `uv run python -m ops.team_audit` exits 0
- [ ] Your agent opens a task with the scope `SETUP.md` and your notes folder (`notes/sofia-1/` for Sofia's first session), fills in your row below, writes the task's note, lands it, and you pull

| Person | Laptop | Git | Minutes for the first proof | Landed as | What did not work |
|---|---|---|---|---|---|
| Sofia | | | | | |
| Carlos | | | | | |
| Gabe | | | | | |

This first landing is the one time the three of you wait for each other: all three change this same file, so the second and third will be told the scope overlaps an open task. That is the rule working: wait for the landing before yours, pull, then open. A normal task does not wait this way, because it changes its own code and its own note and leaves the shared files to a gathering task.
