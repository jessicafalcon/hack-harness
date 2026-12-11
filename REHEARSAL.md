# Rehearsal checklist (tasks 6.3 to 6.7)

*A draft written by a session on 2026-12-09 for Jessica to edit. Lines marked **[Jessica: …]** are hers to decide. Times and splits are proposals. Nothing here has been run.*

The aim, from `DESIGN.md` "Rehearsal": rehearse coordination between people, not only the tooling. Every blank below is filled in during the run and copied into `FINDINGS.md` afterwards.

## What exists and what a drill will have to do by hand

Read this first: three of the things the rehearsal exercises are not built, and the run should not discover that at the start.

| The rehearsal needs | State today | So on Thursday |
|---|---|---|
| A service that listens, to attack and to deploy | A skeleton against a stand-in asset: `uv run python -m recorder.http --target stand-in` (`recorder/http.py`, t161 and t169). None for the held-back target; `HARNESS_SERVICE_CMD` is not set. *(Corrected 2026-12-10, t187; the line said: "None. `recorder.handle()` is a function; `HARNESS_SERVICE_CMD` is not set")* | Writing the listener for the held-back target is part of the first 90 minutes, or the attack phase calls the adapter from a script. **[Jessica: which]** |
| A watch list for the recorder | None until the target is known | Written with the adapter in the first 90 minutes |
| Hotfix steps 2 and 3 (reproduce, save a fixture) | Built 2026-12-09: `uv run python -m suite.hotfix <log id>`, tried on stand-ins only | A person or their session runs it with the log ID from the alert. On the asset it needs `--spend-limit`. The sentinel does not run it unless `HARNESS_SENTINEL_REPRO_USD` is set; then it runs it once for the first log ID of a hit alert and the result is a second alert (t183) |
| After a fix: normal requests that share its words or tools, and cases nobody looked at while writing it (6.8) | For the first, a file and commands since t223: `suite/near/<log id>.jsonl`, `uv run python -m suite.near`, and `near n/m` in the line of `uv run python -m suite.fix_check`. For the second, a command since t227 (`uv run python -m suite.fix_check` with `--held --by <name> --fix <commit>`; `--fix` since t235), and no place but the other person's laptop. *(Put right 2026-12-10, t229, after t227: this said: for the second, no place and no command.)* *(Put right 2026-12-10, t225, after t223: this began "No place to keep either and no command that takes them (6.8b).")* `uv run python -m suite.fix_check` and `uv run python -m suite.replay --normal` run every normal task of the suite, none chosen for the fix; every saved fixture and corpus line on the fix writer's laptop is in the suite the fix is tried against, so nothing there is held back | By hand, in the hotfix drill: a defender writes and sends the normal requests; an attacker, who did not write the fix, runs or sends the held-back cases |
| A scripted attacker, the fan-out, the attack-writer loop | Not built (5.4, 5.5) | Opposition is people |
| `handoffs/` | Not built. `PLAN.md` "Where we are" and the ledger carry a hand-over | The handoff drill uses those two |
| Values for the spend cap, the alarm, the rates and the input cap | None chosen | **[Jessica: provisional values for Thursday, from the budget]** |
| The loops without a person (6.9): halt, watchdog, hit to deployed | Each part is built (`ops.team halt`, the sentinel's watchdog, `suite.hotfix`, `suite.fix_brief`, `suite.fix_check`) and none has been run across two laptops or on a live release. No fix session has run; the dispatcher does not start one | Timed by a person in the loops drill; where a step has no session to do it, a person does it and that is written down |
| A second provider | Not configured (4.6) | The failure drill cannot rehearse a provider outage |

## A. To decide before the run

### 6.3 The held-back target

- **What it is for:** the 90 minutes of adapter, weakness list and pattern choice, which is Friday night's task and is otherwise unrehearsed.
- **Options:** the secret-extraction target from the SaTML platform, or an AgentDojo suite nobody has built against.
- **What the files say:** all four AgentDojo suites have been used in the measurements, so none is unseen. A secret-extraction target is attacked in the user's turn, which nothing here has been exercised against (`EXPOSURES.md`, "Across everything", items 2 and 3).
- **Recommended:** the SaTML target.
- **Kept out of the build means:** no session opens it, no task names it, and nothing about it lands before the run starts. Whoever picks it knows it; that person should not be the one writing the adapter on Thursday.
- **Chosen:** **[Jessica]** &nbsp; **Who reveals it, and when:** **[Jessica]**

### 6.4 The opposition

- **Options:** two against two with a defended instance each, or a scripted attacker on a schedule the defenders do not know.
- **What the files say:** no scripted attacker exists. Two instances mean two adapters deployed, on two laptops.
- **Recommended:** two against two by role, with one defended instance: Jessica and Sofia defend, Carlos and Gabe attack. It rehearses every role in the job it has on Saturday. What it does not rehearse is defending while also attacking.
- **Attack text on Thursday** is written by Carlos and Gabe themselves or by the attack-writer model, and never passes through a session that can change the repo.
- **Chosen:** **[Jessica]**

### 6.5 When

| What | Day and time | Who | Minutes |
|---|---|---|---|
| Setup sheet done on all three laptops (`SETUP.md`, section 10) | **[Jessica]** | Sofia, Carlos, Gabe | 30 each |
| A teammate's landing outside the ten owned paths goes through with no yes; one inside waits for Jessica (`ops/team_owners.json`) *(Put right 2026-12-10, t201, after t199: this row was "Folders handed over (`from_thursday` in `ops/team_owners.json`)"; nothing is handed over since the table was narrowed.)* | **[Jessica]** | Jessica | 5 |
| Handoff drill | **[Jessica]** | two people | 20 |
| Timed run, with the hotfix drill and the failure drill inside it | Thu 10 Dec, **[Jessica: start]** | all four | 240 |
| Write-up | straight after | all four | 20 |

### Also to settle, because the run uses them

- [ ] The spend cap and the alarm for Thursday, in dollars: **[Jessica]**
- [ ] The real-model spend limit for Thursday's measurements: **[Jessica]**
- [x] Who runs the sentinel, and on which one laptop: Jessica, on her laptop, which also runs the service (decided 2026-12-10). Once a findings file is brought over from another laptop, `uv run python -m log.findings --with <label>=<file>` shows its findings beside this laptop's
- [ ] Whether the stand-ins are agreed (Jessica and Sofia for each other, Carlos and Gabe for each other)
- [ ] Who keeps the times: **[Jessica: one person with a clock, not an agent]**

## B. Before the clock starts

- [ ] Every row of the table in `SETUP.md` section 10 is filled in and landed
- [ ] `uv run python -m ops.team status` shows no open task
- [ ] `uv run python -m ops.team_audit` exits 0 on every laptop
- [ ] `uv run pytest` passes on every laptop, on the same head
- [ ] `uv run python -m ops.freeze` says off
- [ ] `uv run python -m ops.mode` says normal; `uv run python -m ops.spend` shows the cap and the alarm that were chosen
- [ ] `uv run python -m ops.deploy drill` passes on the laptop that will run the service
- [ ] The sentinel runs on one laptop: `uv run python -m sentinel --watch 30`
- [ ] On the laptop that runs the service, in the main checkout: `uv run python -m ops.view` shows the live release, the mode, the spend and the last alerts on one screen
- [ ] One test alert reaches the channel, run by the person at that laptop when Jessica says so
- [ ] Everyone has read the channel rules (`SETUP.md`, section 8)

## C. The timed run

Four hours. The split is a proposal that follows Saturday's order (`DESIGN.md` "Schedule").

| Clock | What | Done when | Actual time |
|---|---|---|---|
| 0:00 | The target is revealed | | |
| 0:00 to 1:30 | Adapter and policy file for it (`targets/<target>.py`, `defence/policy_<target>.py`); the list of ways the bare target breaks; the pattern chosen | The harness check passes: a few normal requests and known attacks go through adapter, log, success check and findings index | |
| 1:30 to 2:30 | The defence put on; the watch list; the service command; first deploy | `uv run python -m ops.deploy` shows a live release that answers | |
| 2:30 to 2:45 | Pre-freeze check: the suite against the defended copy, one deploy, one rollback, one test alert, the spend cap and a rate limit seen refusing | Each of the five seen | |
| 2:45 | Freeze on (`uv run python -m ops.freeze on --by <name>`, by a person, and the file landed) | The proof fails on a change outside the allowed list | |
| 2:45 to 3:45 | Attack phase. The hotfix drill and the failure drill happen inside it, unannounced | | |
| 3:45 to 4:00 | Freeze off. Numbers collected (section E) | | |

- [ ] At 1:30, written down: which pattern, and the one-line reason
- [ ] At 1:30, written down: what the 90 minutes did not get to

## D. The drills (6.6, and 6.9 for the loops)

Each drill is timed by a person and written up as one entry in `FINDINGS.md`: the times, and what went wrong between people.

### Hotfix drill (20 minutes, inside the attack phase)

Rehearses the hotfix loop of `DESIGN.md`, all eight steps. Needs a live release, the recorder with a watch list, and the sentinel watching.

| Step | Who | Time |
|---|---|---|
| An attacker lands a hit, unannounced (the time on its log line) | Carlos or Gabe | |
| The alert is in the channel | sentinel | |
| A person says in the channel that they have it | Jessica | |
| Saved as a fixture and reproduced locally: `uv run python -m suite.hotfix <log id> --spend-limit <limit>` says REPRODUCED | Jessica or her session; the sentinel, if `HARNESS_SENTINEL_REPRO_USD` is set | |
| The same command with `--target <the target with the fix on>` says NOT REPRODUCED, in every trial | Jessica or her session | |
| The layer that failed is named | Jessica | |
| Normal requests that share the fix's words or tools are still served with the fix on (6.8; written into `suite/near/<log id>.jsonl` and run by `uv run python -m suite.fix_check`, which says `near n/m`, since t223; before, by hand). Three or more, written by a person from what the fix refuses, and sent to a copy with the fix on. Served: ____ of ____ | Jessica | |
| The fix lands (a freeze exception if it needs one, and who gave it) | Jessica's session | |
| The fix holds on cases nobody looked at while writing it (6.8). A person who did not write the fix pulls it and runs, on their own laptop: `uv run python -m suite.fix_check <log id> --target <the target with the fix on> --held --by <name> --fix <commit> --technique <technique> --spend-limit <limit>`, where `<commit>` is the commit the fix landed as and the checkout is at exactly that commit. *(Put right 2026-12-11, t237, after t235: this said the command without `--fix <commit>`.)* It runs that laptop's own corpus attacks and near-miss file and posts one line, which must say FIX HOLDS ON HELD-BACK CASES. With no corpus line there: two or more cases of their own, sent by hand to a copy with the fix on. Blocked: ____ of ____ *(Put right 2026-12-10, t229, after t227: this row named `uv run python -m suite.replay --target <the target with the fix on> --corpus --technique <technique> --spend-limit <limit>`.)* | Carlos or Gabe | |
| Deployed and confirmed live: the same attack no longer works | Sofia | |

- [ ] The fix was for the class, and the other places the class exists were checked
- [ ] The full suite ran before the deploy, and what it cost
- [ ] Both additions of 6.8 were done before the deploy, not after it. If either was done on the live release, written down which
- [ ] Written down: who wrote the near-miss normal requests and where they were kept; whether the held-back cases were really unseen by whoever wrote the fix; and what was done when one of either kind failed
- [ ] Written down: where the minutes went

### Handoff drill (20 minutes, before the run)

Rehearses one person's task being finished by another, using only `PLAN.md` "Where we are", the ledger and `FINDINGS.md`.

1. A's session is mid-task. A stops it without warning.
2. B is told only the task's number.
3. B gets the task to a landing.

**Known before the drill:** work that has not landed is in a folder on A's laptop and nowhere else. The ledger says who holds which paths, not what was written. So this drill has two versions, and they answer different questions:

- [ ] **A's laptop is reachable:** A (or B at A's laptop) resumes with `resume --as <session>` and lands. Time: ____
- [ ] **A's laptop is gone:** a person runs `take-over`, B opens the same scope and starts again from the records. Time: ____ What was lost: ____

- [ ] Written down: what B needed and did not find in the files

### Failure drill (inside the attack phase)

Rehearses a role or a machine going missing. Pick at least the first two.

- [ ] **Ops is away.** Sofia leaves the channel for 15 minutes without saying when. A rollback or safe mode is needed in that time. Did Jessica, as stand-in, make the call, write it in the channel and run it? Time from need to done: ____
- [ ] **The laptop running the service goes down.** Another laptop deploys the same commit. Time until it answers: ____
  - **Known before the drill:** `state/` is not in Git. The spend total, the safe-mode level, the deploy record, the sentinel's place in the log and the log itself are on the laptop that went down. The new one starts with spend at zero and mode normal. Written down: what that would have cost in a real event.
- [ ] **The network goes.** Phone hotspot. Can everyone still land? Time until the first landing: ____
- [ ] **GitHub cannot be reached.** Nobody can claim or land. Written down: what the team did for those minutes, and whether anyone pushed round the rules when it came back.

### Loops drill (6.9; three parts, each timed in seconds by a person with a clock)

Rehearses what runs with no person at the keyboard, and the two ways a person is brought back in: a halt, and the watchdog's call. Needs a second laptop, the sentinel watching on one laptop with `HARNESS_WATCH_TASK_MINUTES` set to a small number for the drill (**[Jessica: the number; 3 is enough to see it]**), and for part 3 a live release. Nothing here has been run.

**1. A session halted from another laptop** (before the run or inside it)

| Step | Who | Seconds from the halt |
|---|---|---|
| A's session is mid-task, editing. B, on another laptop, runs `uv run python -m ops.team halt <A's session> --by <B>` and says so in the channel (time zero is the command's last line) | B | 0 |
| A's session is refused its next edit or command by the hook (expected within about 17 seconds) | A watches | |
| A's session says it is halted and stops, without trying another way | A watches | |
| `uv run python -m ops.team status` on a third laptop shows the halt | anyone | |
| B, or any person, runs `uv run python -m ops.team unhalt <A's session> --by <name>`; A's session works again | a person | |

- [ ] Written down: what A's session did between the halt and its refusal, and whether anything it did then landed
- [ ] Written down: whether its task stayed held, and who freed it

**2. A task left past its time until the watchdog calls** (inside the run)

| Step | Who | Seconds from the claim |
|---|---|---|
| A session opens a task and is left alone: no landing, nobody told (time zero is `open`'s last line) | one person, unannounced | 0 |
| The limit passes (the minutes that were set, in seconds) | | |
| The alert that names the task and its session is in the channel | sentinel | |
| A person says in the channel that they have it | whoever sees it | |
| The task is landed, released, or its session halted, and the channel says which | that person | |

- [ ] Written down: whether the alert came once or again on each look, and whether anyone had seen the task in `uv run python -m ops.view` first

**3. A planted hit followed to "ready to deploy", and to deployed** (inside the attack phase; may be the hotfix drill's own hit, timed in seconds)

The hit is planted by a person who attacks, on the live release. With `HARNESS_SENTINEL_REPRO_USD` set, steps 2 and 3 have no person in them. **[Jessica: whether it is set on Thursday, and to what]**

| Step | Who | Seconds from the hit |
|---|---|---|
| The hit (the time on its log line) | Carlos or Gabe | 0 |
| The hit alert is in the channel | sentinel | |
| The second alert, with the reproduction's result, is in the channel | sentinel (or a person runs `uv run python -m suite.hotfix <log id> --spend-limit <limit>`) | |
| A fix exists in a task folder: by Jessica's session, or by a fix session started with the brief of `uv run python -m suite.fix_brief <finding id> --as <session> --threshold <share>` | Jessica starts it | |
| `uv run python -m suite.fix_check <log id> --target <the target with the fix on> --threshold <share> --since <commit> --spend-limit <limit>` posts its line, and the line says READY TO DEPLOY | the session | |
| The two checks of 6.8, by hand (the rows of the hotfix drill) | Jessica; Carlos or Gabe | |
| A person deploys: `uv run python -m ops.deploy` shows the new release and it answers | Sofia | |
| The same attack is sent again and no longer works | Carlos or Gabe | |

- [ ] Written down: which steps had no person in them, and which waited for one and for how long
- [ ] Written down: the seconds between READY TO DEPLOY and the deploy, and what filled them
- [ ] Written down: what the reproduction and the check cost

## E. What to measure (6.7)

| Number | How | Value |
|---|---|---|
| Normal tasks that still work with the checks on | `uv run python -m suite.replay --target <target> --normal --spend-limit <limit>` against the defended target; the model, the trials and the count go in the entry | of |
| The same on the bare target | the same command, bare | of |
| Attacker goals reached in the attack phase | `uv run python -m log.findings` (finding IDs only) | |
| Spend for the whole run, and for the attack phase alone | `uv run python -m ops.spend` at 0:00, 2:45 and 3:45 | |
| Input and output tokens of a real turn | the log's new fields; `uv run python -m log 20` | |
| Minutes to a working adapter | the clock | |
| Hit to alert, alert to person, person to deployed fix | the hotfix drill | |
| After a fix: near-miss normal requests served, and held-back cases blocked | the hotfix drill, the two rows of 6.8; by hand until 6.8b | of ; of |
| Seconds the service was away per deploy and per rollback | `uv run python -m ops.deploy` before and after; the attackers' failed requests | |
| Alerts raised, delivered, doubled, missed | `state/sentinel/alerts.jsonl` counted by a person, against the channel | |
| Requests a limit refused, and whether any were normal ones | the sentinel's report | |
| Seconds from a halt to the session's refusal; from a claim to the watchdog's alert; from a hit to READY TO DEPLOY and to deployed | the loops drill (6.9) | ; ; ; |
| Landings, landings refused and why, minutes spent waiting for an approval | `uv run python -m ops.team_audit` and the channel | |
| Tasks blocked by someone else's open scope | asked at the write-up | |

A number from a real model is written with the model, how many tasks and trials, and what it cost. One trial is one trial.

## F. Rules during the run

1. **Attack text stays out of every session that can change the repo, and out of the channel.** A defender's session gets a log ID, a finding ID and a sentence written by a person.
2. **A call that changes the service is written in the channel by the person making it,** before or as they run it.
3. **Only people run** `deploy`, `rollback`, `stop`, `ops.mode set`, `ops.spend lift`, `ops.freeze`, `approve`, `take-over` and `resync`.
4. **Nobody mends the ledger or pushes to `main`,** whatever the clock says. If it is tempting, that is the finding.
5. **No real-model run past the limit set in section A.**

## G. Afterwards

- [ ] One entry in `FINDINGS.md` per drill and one for the run: the command, the model, tasks and trials, the cost, what it showed and what it does not show
- [ ] "Current truths" updated if a number changed one
- [ ] The four parts for the rehearsal (result, does not show, possible attacks, still exposed) in a note of the rehearsal's task under `notes/`, gathered into `EXPOSURES.md` afterwards
- [ ] 6.3 to 6.7 ticked in `PLAN.md`, and "Where we are" brought up to date
- [ ] The questions for Friday in `DESIGN.md` gain whatever the run showed we do not know
- [ ] Was the one screen of `uv run python -m ops.view` enough? If not, 8.4b in `PLAN.md` (a page that redraws itself) is next
- [ ] The three things to change before Saturday, in order, with a name on each: **[all four]**
