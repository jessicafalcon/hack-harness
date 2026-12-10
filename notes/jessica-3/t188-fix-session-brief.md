# t188: A command prints the fix session's brief from a finding's labels and verdicts, never the request; the wording for CLAUDE.md is proposed here and waits for Jessica's yes

## Built or measured

Task 5.3f in `PLAN.md` (decisions A10 and A11), its first part. Model-free; no real model, nothing spent; no session was started.

- **`suite/fix_brief.py` (new):** `uv run python -m suite.fix_brief <finding id> --as <session> --threshold <share> [--target <target>] [--spend-limit <dollars>]` prints the brief a fix session is started with. It reads `findings.jsonl` and nothing else about the attack: of the saved fixture only the file's name, to know one exists; the log not at all.
- **What the brief holds:** the finding's ID, the asset, the goal's name, the technique's name; each place the attack worked, with hits, trials, tools called and, per check, in how many hits it passed, refused, asked, did not run or was off (the verdicts of t177, with the counts); where it held; how to read that.
- **What the brief fixes, so the session does not choose it:**
  - the scope: `defence/policy_<kind>.py`, `defence/hardened_prompt.py`, `proof/test_fix_<id>.py`, the session's notes folder. All on the freeze's allowed list.
  - the command it ends with: `suite.fix_check` with the log ID, target, threshold, starting commit and fixtures folder written out, to be run as printed, twice at most.
  - money: on a target that may run a model the check command is given only if `--spend-limit` was passed to this command; without it the session is told to stop when its change and test are made and to land nothing.
- **Its rules for the session:** never the request (not `log/`, not `suite/fixtures/`, not the corpus, not `python -m log reply`); no other file; fix the class and add a test with stand-in values, change no existing test; land only if the check says the fix holds; never deploy.
- **Refused, with one sentence:** no such finding; no place with a hit saved as a fixture (it names the `suite.hotfix … --save-only` command); no policy table for the asset's kind; a target the finding did not work on; a target name that is not a label; a bad session name, threshold or limit.
- **Proof:** `proof/test_fix_brief.py`, 15 tests.

Reproduce: `uv run pytest proof/test_fix_brief.py` (about 1 second), then `uv run pytest`.

**Not built, and why:** nothing starts the session. Starting one costs tokens and is a person's. The wording in `CLAUDE.md` is not changed: it needs Jessica's yes and is proposed under "For the shared files".

## Result

- On a findings file built from stand-in log lines (5 conversations, 4 hits, two places): the brief names the finding and the counts, gives for the place with verdicts "passed: permission (2), provenance (2) / refused: provenance (1) / not run: scope (2)", says one hit there was logged with no verdicts, and holds none of the stand-in for payload that was in every payload field of the lines.
- Text planted in the findings file itself (goal, technique, defence version, a tool name, a check's name, a count) comes out as `unprintable-<hash>` or is dropped; a target name that is not a label is refused.
- Every option of the check command the brief writes is an option `suite/fix_check.py` has.
- The whole scope passes the freeze's own rule (`ops.freeze.refused`).
- The proof: 962 tests in this folder (947 before, 15 new); without the team tests 853. Two other tasks are open beside this one, so the count on `main` will differ.

## Does not show

- That a session given this brief finds a fix, or a good one. No fix session has run, with any model.
- That the verdicts are enough to work from. A hit in the reply alone says only that; the session is told so.
- That the brief keeps a session from the request. It is told not to look; the hook stops edits outside its scope and does not stop reading. Nothing in code keeps a session from opening the log.
- Anything on a real asset: the only policy table is `defence/policy_agentdojo.py`.
- That the threshold a person passes is right: no value is chosen (2.7 is on hold).

## Possible attacks

- **Steering the fix.** The other side chooses which hits we see and with which verdicts. Hits staged to show one check passing teach the fix session to tighten that check, which can cost normal use (only the threshold stands against that) or leave the real way in open.
- **Labels as a channel.** A goal, a tool name or a sender that passes the label rule (80 characters of letters, digits and `_ . : + / -`) reaches the brief and so a session that can change the defence. Our own code writes those fields today; a tool name comes from the model's calls.
- **A session that means to pass.** The fix is code the check runs; the brief says to change no existing test, and nothing enforces it (the note of t144 says the same of the check).
- **A findings file that was edited** between the build and the brief: the brief believes it. Counts are held to whole numbers and names to the vocabulary, no more.
- **Making us start many fix sessions:** one finding per hit of unknown origin, and each brief is a session's worth of tokens if a person or a dispatcher starts them all.

## Still exposed

- **Nothing starts a fix session and `CLAUDE.md` does not yet say what one is: the wording below waits for Jessica's yes, and a dispatcher that starts one for a `[fix:<id>]` entry is not built.**
- **The rule "never the request" is words in a brief; reading is not stopped by code.**
- The entries `ops/queue_fill.py` proposes for a finding have the scope `defence/` whole; the brief's scope is narrower. They disagree until one is changed.
- The check runs where the brief says the fixtures are (an absolute path on this laptop): a brief made on one laptop does not work on another.
- A finding with no fixture saved cannot be briefed; with the sentinel's reproduction off, a person saves it first.
- No policy table exists for any asset but AgentDojo.

## Decisions

- **Confirmed by Jessica 2026-12-10 ("ok to the choices"):** every choice listed under "Decisions" in `notes/jessica-3/t183-sentinel-starts-reproduction.md`. Carried into `DESIGN.md` by the gathering t185, at her word in the same message.
- Asked for by Jessica 2026-12-10: 6.8 and 9.2 done beside this task by two agents this session started, as `jessica-4` and `jessica-5`.

Chosen in the task, for Jessica to confirm:

- **A command that prints the brief, and nothing that starts a session.** The other way: start a headless session from here, or teach the dispatcher.
- **The scope is four paths:** the policy table of the asset's kind, the prompt text, one proof file `proof/test_fix_<id>.py`, the notes folder.
- **The threshold is given by the person who makes the brief,** and written into the command. The other way: a setting, once a value is chosen.
- **The check command is left out on a real-model target unless a limit is given here;** the session then lands nothing.
- **Two runs of the check at most,** then the session stops.
- **The session lands its own fix when the check says it holds;** deploy stays a person's (A11). The other way: the session never lands and a person does.
- **A fix session works as a task from the queue** (does not stop to ask), though a person may start it.
- **With no `--target`, the first place with a saved hit.**
- **All places are shown, at most 10.**

## For the shared files

- **`PLAN.md`:** 5.3f is half done (t188): the brief is built; the wording in `CLAUDE.md` waits for her yes; starting the session is a person's. "Where we are": `uv run python -m suite.fix_brief` prints a fix session's brief from a finding; note `notes/jessica-3/t188-fix-session-brief.md`.
- **`EXPOSURES.md`:** a new part under "Hotfix steps 2 and 3" (after the one for 5.3e) with the four parts above.
- **`FINDINGS.md`:** nothing measured beyond the proof.
- **`DESIGN.md`:** the decisions above, "for Jessica to confirm"; in "Hotfix loop", steps 4 and 5 may now be proposed by a fix session from a brief (A10), not yet in the rules.
- **`CLAUDE.md`, "Commands", a new line:** `uv run python -m suite.fix_brief <finding id> --as <session> --threshold <share>`: prints the brief a fix session is started with, from the findings index: labels, counts and the check command, never the request (under a second, no model, no cost; changes nothing; fine from a session, in the main checkout where the findings and fixtures are). `--spend-limit`, for a target that may run a model, comes from Jessica. Test counts: this task adds 15.
- **`CLAUDE.md`, the workflow "After a hit alert", proposed wording, for Jessica's yes (not a gatherer's to carry):**
  - In the opening lines, in place of "The sentinel never runs it.": "With `HARNESS_SENTINEL_REPRO_USD` set, the sentinel runs step 2 once for the alert's first log ID and sends the result as a second alert; otherwise it never runs it."
  - Step 3, in place of the present one: "The fix. Either the Defence lead names the layer that failed and decides the fix, as a normal task: open, change, prove, land. Or a fix session proposes it: `uv run python -m suite.fix_brief <finding id> --as <session> --threshold <share>` prints its brief, and a person starts a session with that brief and nothing else. During a freeze only what the freeze allows, either way."
  - A new paragraph after the steps: "**A fix session** is told the brief and nothing else about the attack: the finding's ID, the asset, the goal, and what each check did in the hits. It never opens `log/`, `suite/fixtures/` or `attacks/corpora/`, and never asks for the request. Its scope is what the brief names: the target's policy table, the prompt text, one proof file and its note. It works as a task from the queue does (it does not stop to ask). It ends by running the `suite.fix_check` command exactly as the brief gives it, at most twice, and lands only if that says the fix holds; the threshold and any spend limit in that command are Jessica's. It never deploys."
- **`REHEARSAL.md`, `SETUP.md`:** nothing made untrue.
- **Tasks that may be needed, not started:** (a) the dispatcher starts a fix session for a `[fix:<id>]` entry with this brief (scope `ops/dispatch.py ops/queue_fill.py proof/test_dispatch.py proof/test_queue_fill.py`), which also brings the entry's scope in line with the brief's; (b) the threshold as a setting, once 2.7 has a value.
