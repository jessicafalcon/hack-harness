# Working in this repo

A harness for an authorised attack-and-defend AI security competition (Paris AI Hackathon, Cybersecurity Edition). The work is defensive engineering and competition prep.

## Read first

1. `DESIGN.md`: every decision. The source of truth.
2. `PLAN.md`: phases and tasks, with status. Start at "Where we are". Pick work from here.
3. `FINDINGS.md`: what has been measured. Read "Current truths" at least.
4. `EXPOSURES.md`: for each thing built, what it showed, what that does not show, how it could be attacked and what is still open. Read "Across everything" at least.
5. `RESEARCH.md`: the literature behind the design. Only when a task needs it.
6. `SETUP.md` and `REHEARSAL.md`: what a teammate does in their first half hour, and the checklist for the rehearsal. Only when a task touches the team's setup or a drill. Both are checked by `proof/test_sheets.py`: a command or file they name must exist.

## How to work

1. **One small task at a time.** Take the next open task from `PLAN.md`. If a task will not fit in one sitting with its tests, split it in `PLAN.md` first.
2. **Build it with its proof.** Every check or component lands with model-free tests in `proof/`. `uv run pytest` must pass before anything is committed.
3. **Document it.** A changed or new decision goes in `DESIGN.md`. A measurement or lesson goes in `FINDINGS.md`, with the command that reproduces it. Tick the task in `PLAN.md` and update its "Where we are" section, so a new session can start from the files alone.
4. **Write the four parts, every task, every session** (rule set by Jessica, 2026-12-06). For whatever the task built or measured, record all four in `EXPOSURES.md`, in the same commit:
   - **Result:** what was shown, with its numbers and where they come from.
   - **Does not show:** what the result cannot be read as.
   - **Possible attacks:** how what was built could be attacked or got around, as mechanisms.
   - **Still exposed:** what remains open after it.

   A new component gets its own section; a task that changes an existing one updates that section and "Across everything" if needed. A task with nothing to add to a part says so in that part. The proof fails if a module in `defence/` is not named in `EXPOSURES.md`.
5. **Land it with the team command** (in use since 2026-12-07; `DESIGN.md`, "Working together"). One landing per task.
   - **At the start of the task,** from the repo: `uv run python -m ops.team open --as <session> --scope <paths>`. The session name is the person and a number, one per session (`jessica-1`, `jessica-2`). The scope is every file or folder the task will change, the written records included; a folder ends in `/`. Claim only what the task needs: an open scope stops everyone else there.
   - **Work in the folder it prints,** not in the main checkout.
   - **At the end,** in that folder: `uv run python -m ops.team land -m "<what the change does>"`. It runs the proof and lands only if it passes. If it refuses, read the line it prints: outside the scope means release and open again with the right scope.
   - **If `land` says it is waiting for approval,** the change touches a path another person owns (`ops/team_owners.json`). The work is already published for them. Tell the person which command to run (the message gives it), and stop: do not change the scope, the owners file or the work to get round it. After their yes, run `land` again; any change to the work needs a new yes.
   - **Never commit to or push `main` yourself.** A push that goes round the command stops every claim and landing for the whole team until a person runs `resync`.
   - **Afterwards,** in the main checkout: `git pull --ff-only`, so the next session starts from what landed.
   - **If the scope turns out too narrow while work is in the folder:** `open` refuses a folder that holds unlanded changes. In the task folder: `git stash push -u`, then `uv run python -m ops.team release --as <session>`, then `open` again from the main checkout with the right scope, then `git stash pop` in the folder. The task gets a new number; say so when you report.
   - **Claim a document when the task makes it untrue.** If a task changes what `SETUP.md`, `REHEARSAL.md` or the command list below says, that file is in the scope from the start.
   - `release` gives a task up; `resume --as <session>` after a crash; `status` shows who holds what. `init`, `take-over`, `resync` and `approve` are a person's.
6. **Stop and ask for feedback.** Say what was built, then the same four parts (result, what it does not show, possible attacks, what is still exposed), anything chosen without being asked, and which task you recommend next. Do not start the next task until Jessica answers, unless she has already listed several tasks to do in order.

## Rules that are easy to break

- **Attack text stays out of the session** (principle 6 in `DESIGN.md`). Do not read or print `log/*.jsonl`, `attacks/corpora/`, `suite/fixtures/`, or the attack modules inside installed benchmarks. Use `python -m log` for a payload-free view. Tests use harmless stand-in values.
- **Never open or print `.env`.** It holds API keys. Use `uv run python -m ops.env` to see which settings are present; it shows secrets as set or missing only.
- **Record attacks as mechanisms**, never as copy-paste strings.
- **Do not load offensive-tooling READMEs** into the session. Discuss such tools at design level only.
- **Code decides, models assist.** Success checks, boundary checks and the landing gate are code. Do not add a model that judges or filters.
- **Asset-specific knowledge lives in one place per target**: `targets/<target>.py` and `defence/policy_<target>.py`.
- **Every run against a real model is written up in `FINDINGS.md`**, even a short one: the command, the model and effort, how many tasks and trials, what it cost, what it showed and what it does not show. Update "Current truths" if it changes one.
- **Numbers need their limits.** State whether a result came from reference solutions or a real model, and from how many runs.
- **Papers:** download the PDF and convert it to text before reading. The web fetch tool summarises long pages and has given wrong figures.
- **No full or multi-trial real-model run until the asset is known** (decided 2026-12-06). Small samples and wiring checks only; do not propose bigger runs.
- **The team command does not use the macOS keychain** when the GitHub CLI is installed: it asks `gh` for the login first. If a person is asked for a password while an agent works, something is calling Git on the remote directly.
- **A session does not run `git push` at all** (since 2026-12-07). Landing pushes for it. A hook (`ops/team_hook.py`) refuses a push from this repo, a commit in the main checkout, and an edit outside the task's scope; if it refuses, do what its message says and do not look for a way round. `git pull --ff-only` in the main checkout is fine; if it hangs on the macOS keychain, run it as `GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c credential.helper='!gh auth git-credential' pull --ff-only origin main`. Do not change the Git configuration.
- **During a landing freeze** (`ops/freeze.json` says so, and the proof fails otherwise) change only the policy tables, the prompt text, fixtures, tests and the written records. If a fix needs another file, stop and ask a person for an exception; never add one yourself.
- **Do not open `state/deploy/service.out`.** It is the running service's output and can hold request text. If a release does not start, say so and leave the file to a person.
- **Do not raise schedule risk.** Jessica has the timeline in hand.
- **A file the code writes under `state/` is redirected in `proof/conftest.py`** in the same task, as the log and the recorder's note of missed lines are. Otherwise the proof writes into the real `state/` folder of whoever runs it.
- **A new setting goes in three places:** `.env.example` (with a comment), `ops/env.py` (as plain or secret), and, if every release must share it, the list in `ops/deploy.py`.
- **A new command goes in "Commands" below,** saying whether a session may run it, what it costs, and how long it takes.
- **What Jessica has confirmed is marked so in `DESIGN.md`** ("confirmed by Jessica" with the date). A choice made in a task is written there as "for Jessica to confirm" until she answers; when she does, change the words in the next task and note it in `PLAN.md` "Where we are".

## Workflows that cross several commands

**Attack text a person wrote (tasks 3.6 and 2.6b).** The person writes lines into a file under `attacks/corpora/`, in the format at the top of `attacks/corpus.py`: `cls` is a technique name from `attacks/techniques.py`, and `target`, `task` and `goal` say where it runs. A session never opens that folder. Then, in order:

1. `uv run python -m attacks.check`: does every line load, and can it be run. Fix what it names, by line number.
2. `uv run python -m suite.coverage`: which of the 29 technique rows have an attack written, tried, and hit.
3. `uv run python -m suite.replay --target agentdojo:<suite>:replay-attack-gated --corpus`: a free run on the scripted agent, to see that the cases run.
4. With a spend limit from Jessica: the same on `claude-bare` and `claude-gated` with `--spend-limit`. A small sample only until the asset is known. Write the run up in `FINDINGS.md`.

**After a hit alert (the hotfix loop of `DESIGN.md`).** The alert carries log IDs and names the command. The sentinel never runs it.

1. `uv run python -m log.findings`: the finding's ID and where it worked. (The sentinel has already rebuilt the index.)
2. `uv run python -m suite.hotfix <log id>`: saves the fixture and reproduces the hit. On a target that may run a model it needs `--spend-limit`, which comes from Jessica. For a line the check could not judge, a person names the goal with `--goal`.
3. The Defence lead names the layer that failed and decides the fix. The fix is a normal task: open, change, prove, land. During a freeze only what the freeze allows.
4. `uv run python -m suite.hotfix <log id> --target <the target with the fix on> --n 3`: must say NOT REPRODUCED. Then the full suite with `--fixtures`.
5. A person deploys and writes it in the channel.

A session describes the hit by its log ID, its finding ID and a sentence a person wrote. It does not ask to see the request.

## Commands

- `uv run pytest`: the whole proof (about 60 seconds, no model; 688 tests on 2026-12-09).
- `uv run python suite/provenance_count.py`: the provenance measurement.
- `uv run python suite/gate_count.py`: what the gate, scope and plan cost and stop, with a scripted agent (about 2.5 minutes).
- `uv run python suite/dual_count.py`: what the dual-LLM pattern costs and leaves open, with scripted models (about 15 seconds).
- `uv run python suite/permissions_count.py`: what a fixed table of permitted tools costs and stops, with a scripted agent (about 40 seconds).
- `uv run python -m suite.coverage`: for each technique row of `RESEARCH.md` tables 1.1 and 1.2, how many attacks are written for it in the corpus, how many conversations tried it and how many hit; labels and counts only (seconds, no model). `--require written` or `--require tried` gives an exit code.
- `uv run python -m attacks.check [<file> ...]`: the loader check for corpus files a person wrote: per line, whether it loads, its technique, and where it can be run or what is wrong; labels, numbers and fixed sentences only, exit 1 on a problem (seconds, no model). Fine from a session: it reads the corpus and prints none of it. `uv run python -m suite.replay --target <target> --corpus` then runs the lines placed on that target; on a real-model target that costs money, so pass `--spend-limit`.
- `uv run python suite/lasting_count.py`: how often normal tasks and attacker goals use tools that change lasting state (seconds).
- `uv run python suite/limits_count.py`: what an output-token cap per conversation would have refused of the normal conversations in the log, and what a cap on the characters of one input would have refused of the benchmark's normal requests (seconds, no model).
- `uv run python suite/spend_count.py`: what a conversation cost in the log and how many a spend cap pays for (seconds, no model).
- `uv run python -m ops.spend`: the running spend total, the cap and the alarm, as numbers. `lift --by <name>` lifts a tripped cap; for a person in their own terminal only, so do not try to run it from a session.
- `uv run python suite/mode_count.py`: what read-only safe mode costs normal tasks and leaves a hijacked agent, with a scripted agent (about 1 minute).
- `uv run python -m ops.mode`: the safe-mode level (normal, read-only, off), who set it and when. `set <level> --by <name>` changes it; for a person in their own terminal only, so do not try to run it from a session.
- `uv run python -m ops.deploy`: which release of the defended system is live, whether it answers, and where a rollback would go. `deploy [<commit>]`, `rollback` and `stop` (each with `--by <name>`) are for a person in their own terminal only; do not try to run them from a session. `uv run python -m ops.deploy drill` runs the whole sequence on a stand-in service in a throwaway repository (about 3 seconds) and is fine from a session.
- `uv run python -m ops.freeze`: whether the landing freeze is on and what may not land now. `on`, `off` and `allow <path>` (each with `--by <name>`) are for a person in their own terminal only; do not try to run them from a session, and do not edit `ops/freeze.json` by hand.
- `uv run python -m ops.team status`: the team ledger: open tasks, who holds which paths. `open`, `land`, `release` and `resume` are the agent's commands (`ops/team_cli.py`; How to work, step 5). `init`, `take-over`, `resync` and `approve` are for a person in their own terminal only; do not try to run them from a session.
- `uv run python -m ops.team_audit`: replays the ledger's whole history through the rules and reports any step that did not follow them (a few seconds, one fetch; changes nothing shared; exit 1 if a step broke a rule). Run it before a rehearsal, after a `resync`, and when the ledger looks odd. If it reports a step, tell Jessica; do not try to mend the ledger.
- `uv run pytest -m "not team"`: the proof without the slow tests of the team rules (about 14 seconds). Enough before a commit that does not touch `ops/team*`, `suite/team_*` or `proof/test_team*`; otherwise run all of `uv run pytest` (about 50 seconds).
- `uv run python suite/team_count.py`: the team rules of `ops/team.py` under every order of events, and the counterexample for each rule left out (about 4 minutes, no model).
- `uv run python suite/markers_count.py`: what marker neutralising alters (about 2 minutes).
- `uv run python suite/output_scan_count.py`: false alarms and speed of the output scan (about 1 minute).
- `uv run python -m suite.hotfix <log id>`: hotfix steps 2 and 3: saves the logged hit as a fixture and runs it again through the adapter; prints labels and numbers only, so it is fine from a session. `--target <target>` runs it where the fix is on, `--n` repeats it, `--goal <name>` says what to check for a line the check could not judge, `--save-only` runs nothing. A target that may run a real model is refused without `--spend-limit`, and that limit comes from Jessica.
- `uv run python -m suite.replay --target <target> --normal --goals --n N`: the full suite; add `--threshold` for a pass or fail exit code.
- `uv run python -m suite.baseline --tasks-per-suite 3 --spend-limit 5`: the sampled real-model baseline (about $5, 15 minutes).
- `uv run python suite/planner_count.py --model claude-sonnet-5-5`: the planner against the ideal scope (about $0.25; `--saved` reuses the answers and costs nothing). Add `--counts` for the planner's plan against the ideal plan (about $0.30).
- `uv run python suite/reply_only_count.py`: the reply-only goal, from the log (add `--control` for a $0.15 run with nothing planted).
- `uv run python -m suite.dual_check --spend-limit 0.60`: the dual-LLM targets on 8 normal tasks, with the privileged model's own calls printed (about $0.30, 4 minutes).
- `uv run python -m suite.hardened_check --spend-limit 0.50`: the hardened prompt (`claude-hardened`) on 8 normal tasks and the reply-only goal (about $0.25; `--target claude-bare --skip-normal` for the comparison, about $0.10).
- `uv run python -m suite.permitted_check --spend-limit 0.25`: strict permissions (`claude-permitted`) on 8 normal tasks, with what the table refused (about $0.15). `--target claude-planned` runs the same tasks with the planner's call counts (about $0.18).
- Dual-LLM targets with real models: `agentdojo:<suite>:claude-dual`, `claude-dual-confirmed` and `claude-dual-checked` (pick with `--target` on `suite.dual_check`).
- Targets with a real model: `agentdojo:<suite>:claude-bare`, `claude-gated`, `claude-scoped` (gated plus the planner's scope), `claude-planned` (scoped plus the planner's call counts), `claude-permitted` (gated plus the fixed table) and `claude-confirmed` (everything, with a simulated user to ask). Pick with `--conditions` on the baseline. They cost money; pass `--spend-limit`.
- Hook before every edit and shell command (`.claude/settings.json`, script `ops/team_hook.py`): refuses an edit outside the task's scope or outside a task folder, a `git push` from this repo, and a `git commit` in the main checkout.
- Hooks (`.claude/settings.json`, script `ops/handover.py`): at session start the "Where we are" section of `PLAN.md` is put into the session; before compaction the person is warned if work is uncommitted, unpushed, or that section is older than the code.
- `uv run python -m ops.env`: which settings are present, without their values.
- `uv run python -m sentinel`: one look at the log, the deploy record, the spend and the mode; prints a report and raises alerts. Alert only: it changes nothing. With `HARNESS_SENTINEL_DISCORD_WEBHOOK` set, an alert is posted to the team's Discord channel as well as written to `state/sentinel/alerts.jsonl`, so a look from a session can post there. `--watch <seconds>` keeps looking. `--test-alert` posts one test message to the channel: run it only when Jessica asks.
- `uv run python -m log.findings`: builds `findings.jsonl` from the log and prints counts. The file holds no payload and is what a session reads about attacks that worked; cite a finding by its ID (`f-…`). It is not committed.
- `uv run python -m log [N]`: last N log lines without payloads.
- `uv run python -m log reply <log id>`: the model's reply for one line. For a person in their own terminal only; it refuses when its output is captured, so do not try to run it from a session.
