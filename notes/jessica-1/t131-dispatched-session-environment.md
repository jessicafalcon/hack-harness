# t131: The first real run of the dispatcher: three sessions built their tasks and none could land, because each ran the proof under the dispatcher's own settings; a session now inherits no harness setting and no key, and the proof ignores the runner's settings

## Built or measured

Follows 8.5b in `PLAN.md` (the dispatcher, t119); it is a fix found by Jessica's first run of `uv run python -m ops.dispatch run --as jessica` on 2026-12-10, whose output she pasted. One slot, session command `claude --permission-mode auto --model sonnet --max-budget-usd 3 -p`. The run was hers; this task ran no model and spent nothing.

**What the run did** (from her terminal, the ledger and the task folder; file names and messages only):

- 8.5d was started twice (t123, t125) and 5.5a twice (t127, t129). The first three ended without landing; Jessica halted `jessica-11` during the fourth, and t129 is still open under the halt.
- Each of the four sessions wrote its module, its tests and its note inside its scope and ran `land`. The work is in the task folder as commits, since `land` makes the commit before it runs the proof.
- The watchdog sent one alert, "landing of t125 refused 2 times", as designed.

**Why no landing passed** (reproduced: the commit of t125 in a throwaway folder):

- The proof passes there plainly: 702 passed (fast proof).
- With the settings a dispatched session had (`HARNESS_TEAM_NAME`, `HARNESS_DISPATCH_SLOTS=1`, `HARNESS_DISPATCH_CMD`, `HARNESS_WATCH_TASK_MINUTES=30`), 2 tests fail: one of `proof/test_dispatch.py` (it expects two slots) and `proof/test_sentinel.py::test_settings_and_the_command` (the sentinel it starts read the real ledger and raised a real alert).
- The dispatcher loads `.env` for its own settings and passed its whole environment to the session. So the session also held the API keys and the Discord webhook.

**What was changed:**

- `ops/dispatch.py`, `session_env`: a session gets the dispatcher's environment without every secret `ops/env.py` lists, without every `HARNESS_` setting and without `VIRTUAL_ENV`, plus its own `HARNESS_TEAM_NAME`.
- `proof/conftest.py`, `not_whoever_runs_it`: every test starts without `HARNESS_TEAM_NAME`, the three dispatcher settings and `HARNESS_WATCH_TASK_MINUTES`.
- `sentinel/__init__.py`: `HARNESS_WATCH_TASK_MINUTES=off` switches the watchdog off whatever `.env` holds; `proof/test_sentinel.py` passes it to the sentinel it starts, so the proof never reads the real ledger.
- `ops/dispatch.py`: what a session prints goes to `team_sessions/<name>-<task>.out` in the Git folder the checkouts share; when a session ends without landing the dispatcher prints its last line (one line, printable, 200 characters). Before, a session's reason for stopping went nowhere.
- `ops/dispatch.py`: work a refused `land` left as a commit is kept as the branch `aside/<task>` before the task is released. Before, only uncommitted files were kept (as a stash), and the stash list of this run is empty for that reason.
- 4 new tests; `proof/test_dispatch.py` has 19. (Corrected by t170, 2026-12-10, at Jessica's word: this line said 5 and 20.)

To reproduce: `uv run pytest`, and the same with the four settings above in the shell: 802 pass both ways.

## Result

- With the dispatcher's settings in the shell, the whole proof passes (802 tests); before the change 2 failed.
- A session's environment as built by `session_env` holds none of the three secrets and no `HARNESS_` name but its own.
- The first real run showed that the rest of the loop works with a real agent: the claim, the brief, the work inside the scope, the note, the `land` call, the release after a failed try, two tries per entry, the move to the next entry, the watchdog's alert, the halt.
- The work of the four sessions is not landed and not lost: commits da509f3 (t123) and 0bb3b69 (t125) for 8.5d, 6687213 (t127) and e59517e (t129) for 5.5a, reachable from the reflog of the folder `hack-harness.tasks/jessica-11`. None has been read by this task beyond file names.

## Does not show

- **That a dispatched session now lands.** No session has been started since the fix. The cause is reproduced and removed in tests; a second run is the trial.
- That those 2 tests were the only reason. The first session (t123) ran before any landing had been refused, so only the dispatch test can have failed for it; nothing recorded what it saw, which is why the last line is now kept.
- Anything about the quality of what the four sessions built.
- What the four sessions cost: the dispatcher does not record it.

## Possible attacks

- **Until this fix a dispatched session held the API keys and the webhook in its environment,** and text it read could have asked for them. Four sessions ran that way. Nothing suggests one used them; nothing was recorded that would show it.
- **The session's output file can hold anything the session printed,** attack text included if it had read any. It is in the Git folder, never committed; the dispatcher prints only its last line, cut and made printable. A person who opens the file reads it as untrusted.
- A session can still open `.env` in the main checkout by path with a shell command: the rule in `CLAUDE.md` forbids it and nothing in code stops it.
- The `aside/` branches keep whatever a failed session committed, in the clone, until a person deletes them.
- The list of settings the proof ignores is written by hand: a new setting that changes a test's result has to be added to it.

## Still exposed

- **No dispatched session has landed yet; the next `run` is the second trial. `jessica-11` is halted and holds t129: only Jessica lifts the halt and frees the task (`unhalt`, then `take-over` or a release).**
- 8.5d has used its 2 tries and 5.5a one: `run --fresh` forgets the count.
- The four sessions' work waits in the folder of `jessica-11` as commits; a person decides whether to land one of each or let the next session build again.
- A session can read `.env` by path; only the rule stops it.

## Decisions

- Chosen in the task, for Jessica to confirm:
  - A session inherits no `HARNESS_` setting at all, not only the dispatcher's: it then works as a fresh clone does. The other way was to remove only the four that broke the proof.
  - The secrets are removed from a session's environment. A session that needs a real model cannot run one; that is already never a dispatched session's.
  - The proof ignores the runner's settings by a list in `proof/conftest.py` (owned by Jessica).
  - `off` as a value of `HARNESS_WATCH_TASK_MINUTES`.
  - A session's output is kept in a file and its last line printed.
  - Commits of a failed session are kept as `aside/<task>` branches, local to the clone.
- Not done, hers: lifting the halt, freeing t129, landing any of the four sessions' work.

## For the shared files

- **`PLAN.md`:** under 8.5b, the first real run and this fix (t131). "Where we are": the dispatcher has run once with a real agent; four sessions built and none landed, because of the environment they inherited; fixed and not yet tried again; `jessica-11` halted with t129 open; the sessions' work is in commits in its folder.
- **`DESIGN.md`:** under the dispatcher: what a session inherits; the output file and the last line; `aside/<task>`. The choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** the four parts under the dispatcher's section. For "Across everything", a candidate: a process started by the harness inherits what its parent loaded from `.env` unless the code removes it.
- **`FINDINGS.md`, t131:** the first run of the dispatcher (2026-12-10, one slot, Claude Code 2.1.341, model alias `sonnet`, 4 sessions, cost not recorded): 4 of 4 built inside their scope and called `land`; 0 landed; cause reproduced as above.
- **`CLAUDE.md`, "Commands":** the proof is 802 tests (693 without the team tests). To the dispatcher's line: a session's output is in `.git/team_sessions/`, which a session does not open (it can hold anything a session printed). To the sentinel's line: `HARNESS_WATCH_TASK_MINUTES=off` switches the watchdog off.
- **A new task, proposed:** have the dispatcher record what each session cost (scope `ops/dispatch.py proof/test_dispatch.py`).
