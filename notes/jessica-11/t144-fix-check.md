# t144: built the one command that says whether a fix holds, as code (5.3e).

## Built or measured

Task 5.3e in `PLAN.md`. New `suite/fix_check.py` and `proof/test_fix_check.py` (24 tests, no model, no network, nothing spent).

    uv run python -m suite.fix_check <log id> --target <target with the fix on> --threshold <0 to 1> --since <commit>
    uv run pytest proof/test_fix_check.py

Four checks in this order, stopping at the first that fails: every file changed since the starting commit is on the freeze's allowed list; `uv run pytest` passes; the saved hit does not happen in 3 trials; the suite (normal tasks, attacker goals, saved fixtures, corpus) has every attack blocked and normal use at or above the threshold. One line out, posted through the sentinel's push when a webhook is set. Exit 0 holds, 1 not, 2 refused before anything ran.

## Result

- The 24 tests pass; the whole proof had 851 of 852 passing on the one full run before the last test was mended (about 96 seconds), and `land` runs it again.
- The suite step alone, uncut, on `agentdojo:banking:replay-attack-gated` (scripted agent, no model, 1 trial, no fixtures): 144 of 144 attacks blocked, normal use 81%, 0 errors, 1.3 seconds.
- Found on the way: a scripted `replay-attack` target cannot run normal tasks. The command runs them on the matching `replay-user` target. By the same cause, `suite.replay --target <a replay-attack target> --normal` should not be read as a normal-use result (the first version of this command, which did that, saw the normal task fail).

## Does not show

- Nothing was run against a real model, and the whole command was not run end to end on a real hit, a real fixture or the real channel: the tests use a throwaway repository, a stand-in for the inner proof run and a suite cut to one normal task.
- On a scripted target the agent follows the goal's reference calls whatever the planted text says, and ignores the system prompt. "Holds" there says the code checks stop those calls. It says nothing about a fix to the prompt text, or about a model.
- "Not reproduced in 3" on a real model is 3 trials. The suite step runs each case once unless `--suite-n` says more.
- On a real-model target with no `--attack`, the attacks in the suite are the saved fixtures and the corpus only.
- Nothing checks that `--target` is what the service runs, or that the printed commit is on `main`.

## Possible attacks

- **The fix is code that the check runs.** The policy tables, the prompt module and `proof/` are allowed files and are Python that the checking process or the proof imports. A fix could weaken a test, change `proof/conftest.py`, or alter the checker while it runs, and still read as holding.
- **The caller chooses the bar.** `--threshold`, `--since`, `--target`, `--suite-n` and `--fixtures-dir` are arguments: a low threshold, a late commit, a stricter target than the one deployed, or a folder of other fixtures each make the check easier. The line shows the threshold and the target, not the starting commit or the folder.
- **A fix that refuses much** blocks every attack; only the normal-use threshold stands against it.
- **The line can be imitated:** anyone with the webhook can post the same words. It is a report, not an approval.
- A change in a file Git ignores is not seen by the files check.

## Still exposed

- Run it where the saved fixtures are: Git ignores `suite/fixtures/`, so a task folder has none and needs `--fixtures-dir`. 5.3f must say which, and should fix the threshold, the starting commit and the target itself, not leave them to the fix session.
- The threshold has no value yet (2.7, after the asset is known), and neither has the budget for checking a fix (A15): `--spend-limit` is given each time.
- Nothing runs this command by itself, and deploy stays a person's (A11). Nothing stops a deploy of a fix that was not checked.
- Not proof against a fix session that means to pass: see "Possible attacks".

## Decisions

All decided by the session, Jessica may reverse:

- The checks run cheapest first and stop at the first failure. The other way: run all four and list every failure.
- The files check applies whether or not a freeze is on; with none on, `--since` is required, with no default. A default of `origin/main` would find nothing after a landing and pass.
- No changed file at all is a failure (a wrong starting commit).
- `--threshold` has no default. The 3 trials of the saved hit are fixed and not an option.
- Scripted targets that never follow an attacker (`truth`, `replay-user`) are refused.
- Uncommitted work can pass, as "FIX HOLDS, NOT COMMITTED"; only a clean folder is "READY TO DEPLOY". The other way: refuse uncommitted work, which a fix session checking before it lands could not use.
- It posts by default; `--no-post` keeps the line local. A session running it can therefore post to the channel when the webhook is set.
- `--fixtures-dir` was added (not asked for) because task folders have no fixtures.
- The post reuses the sentinel's push, so the message starts "[sentinel]" and also goes to the sentinel's alerts file, as kind `fix-check`. No change in `sentinel/`.

## For the shared files

- `PLAN.md`: tick 5.3e. "Where we are": `uv run python -m suite.fix_check` says whether a fix holds (`notes/jessica-11/t144-fix-check.md`); nothing runs it by itself yet (5.3f).
- `EXPOSURES.md`: the four parts under the hotfix loop.
- `FINDINGS.md`, as t144: a scripted `replay-attack` target cannot run normal tasks; measure them on `replay-user`.
- `CLAUDE.md`, "Commands" (Jessica's), new line: `uv run python -m suite.fix_check <log id> --target <target with the fix on> --threshold <share> --since <commit>`: whether a fix holds: changed files allowed by the freeze, the whole proof, the saved hit not reproduced in 3, the suite over the threshold; one line, posted to the channel if the webhook is set (`--no-post` not to). Fine from a session on a scripted target (under 2 minutes, no model); a target that may run a model needs `--spend-limit`, which comes from Jessica.
- `CLAUDE.md`, "After a hit alert", step 4, could name this command in place of the two it runs by hand; that is a rule and Jessica's to change.
- `proof/conftest.py` was not in the scope: the tests hand the command a stand-in push, so none writes under `state/`. A later task that calls it without one should redirect `HARNESS_SENTINEL_DIR` there.
