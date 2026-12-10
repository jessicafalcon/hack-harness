# t227: `suite.fix_check <log id> --target <target> --held --by <name>` runs the proof, this laptop's own corpus attacks and its own near-miss file against a fix, and says in one posted line whether the fix holds on them; "held back" is still only "on another laptop", and nothing checks who runs it.

## Built or measured

Task 6.8b, second part (planned in `notes/jessica-4/t187-hotfix-step-4-additions.md`; the first part is t223). `suite/fix_check.py` and its proof only. No model, nothing spent.

- **`--held --by <name> [--technique <name> ...]`:** for a person who did not write the fix, on their own laptop, after pulling the landed fix. It runs the proof; then every corpus attack this laptop has for the target's asset (of the named techniques, or all); then this laptop's near-miss file for that log ID, if there is one. Every attack must be blocked in every trial, every near-miss request served.
- **"Run here before":** before running, it reads this laptop's log for the IDs already run on that asset. An attack whose ID is there is counted apart. With no attack at all, or none that is fresh, the line is not a pass.
- **One line,** posted as the other is: `FIX HOLDS ON HELD-BACK CASES at <commit>: <log id> on <target>, by <name>: 2 of 2 held-back attack(s) blocked (2 fresh, 0 run here before), near none, …; proof passed`, or `FIX DOES NOT HOLD ON HELD-BACK CASES: …` with the step that failed.
- **It does not look at** changed files or the saved hit: both are on the fix writer's laptop. `--threshold`, `--since`, `--attack` and `--fixtures-dir` are refused with it; `--threshold` is now asked for in words when `--held` is absent (it was required by the parser).
- **Proof:** 10 new tests in `proof/test_fix_check.py` (4 and 6 refusals), with the scripted attacker's goal standing in for corpus lines.

Reproduce: `uv run pytest proof/test_fix_check.py` (about 6 seconds), then `uv run pytest`.

## Result

- On `agentdojo:banking:replay-attack-gated` (scripted agent, no model), two stand-in held-back cases: both blocked, "2 fresh, 0 run here before", exit 0, the line posted once with the name.
- Run again at once: "all 2 attack(s) here were run on this asset before, so none is held back any more", exit 1. With one new case beside an old one: "1 fresh, 1 run here before", exit 0.
- On the target with no fix on, the case gets through: "0 of 1 held-back attack(s) blocked", exit 1. No corpus attack for the asset: exit 1, "nothing here is held back". A red proof: exit 1 before anything runs. A corpus line that cannot be run: a fixed sentence, and the stand-in for its text is not in the line.
- With a near-miss file on this laptop: `near 1/1` in the line; refused, `near 0/1` and exit 1.
- Refused before anything runs: no `--by`, a name that is not one lower-case word, `--held` with `--threshold` or `--since`, `--by` without `--held`, neither `--threshold` nor `--held`, a real-model target without `--spend-limit`.
- The proof by this note's count: 1003 and 10, so 1013; 900 without the team tests. Not counted on `main`.

## Does not show

- **That the cases were unseen by the fix writer.** Code sees one laptop. "Fresh" means this laptop's log has no line for that ID on that asset; it says nothing of whether the same text is in the fix writer's corpus, was told to them, or was written by them and copied over.
- That `--by` is who ran it, or that they did not write the fix. It is a word in a line.
- That the cases are of the same class as the hit: `--technique` is a label a person gave a line, and a live hit may carry none.
- That it ran on the commit of the fix against the target with the fix on: the line gives the commit of this checkout and the target's name, and nothing compares them with what the fix writer landed.
- Anything about a real model: with one trial a blocked attack is one trial.

## Possible attacks

- **Using the set up.** Each run makes its cases "run here before"; a fix sent back twice against the same laptop's corpus has been fitted to it by the second round. The line now shows that (the fresh count falls), and with none fresh refuses to pass; it cannot make new cases exist.
- **A fresh ID for old text.** "Fresh" is by ID. A line copied under a new ID is fresh. A person does that by mistake or to get a pass.
- **A cleared or other log.** The count reads `HARNESS_LOG`'s file; a laptop whose log was rotated or pointed elsewhere sees everything as fresh.
- **Easy held-back cases:** one weak attack of the technique, blocked, is a pass. The line says how many, not how good.
- **The line is posted by whoever runs the command,** to the team's channel, with a name they typed. The other side cannot run it; a teammate's steered session could, and it would read as a person's check.
- **Corpus text is run, unread, against a target that may be a real model:** as `suite.replay --corpus` does; the spend limit is required here, where that command does not require it.

## Still exposed

- **Held back is by laptop and by a typed name: nothing in code knows who wrote the fix, and with every role on one laptop (t110) there is no second corpus at all.**
- The two lines (`FIX READY TO DEPLOY` and `FIX HOLDS ON HELD-BACK CASES`) are not tied together: nothing refuses a deploy that has the first and not the second, and neither names the other.
- A fix with no technique label on the hit: the held-back runner chooses `--technique` by hand, or runs every attack of the asset.
- A session may run `--held` on a scripted target; that is a session's check under a person's name unless the rule says otherwise (see "For the shared files").
- `CLAUDE.md` step 4's second check and the rehearsal's row still describe it as by hand with `suite.replay`.

## Decisions

Chosen by the session, for Jessica to confirm:

- **An option of `suite.fix_check`,** as the plan said, not a new command; `--threshold` is no longer required by the parser, and is asked for in words.
- **No look at changed files or the saved hit under `--held`:** they are on the other laptop.
- **"Fresh" is read from this laptop's log, by ID and asset, any source and any defence version.** The other way: only lines since the fix's commit, which the log does not record.
- **None fresh is not a pass; some fresh is,** and the line gives both counts. The other way: run only the fresh ones. Running all keeps the old ones as a regression check.
- **The near-miss file of this laptop is run too,** and `near none` does not fail, as in t223.
- **`--by` is a lower-case name, required, and not checked against anything.**
- **Every attack in every trial; no threshold.**
- **The spend limit is required on a target that may run a model,** as for the other check.

## For the shared files

- **`PLAN.md`:** 6.8b is done as far as code goes (t223, t227); tick it if there is a line for it, else say so in "Where we are": the held-back check is a command, held back is by laptop and by a typed name (`notes/jessica-3/t227-held-back-check.md`). "The proof": the counts once counted on `main` (expected 1013 and 900).
- **`CLAUDE.md`, "After a hit alert", step 4, the second check** (a rule's wording, so Jessica's yes). Proposed: "**Cases nobody looked at while writing the fix.** A person who did not write the fix pulls it and runs, on their own laptop: `uv run python -m suite.fix_check <log id> --target <the target with the fix on> --held --by <name>` (with `--technique <technique>` for that technique only, and `--spend-limit` on a target that may run a model). It runs that laptop's own corpus attacks and near-miss file, which were never on the fix writer's laptop, and posts one line. It must say FIX HOLDS ON HELD-BACK CASES. A case whose result the fix writer has seen is no longer held back: the line counts those apart as \"run here before\", and with none fresh it is not a pass." And the sentence before the two checks: "the second is by hand until the second part of 6.8b gives it a command" goes.
- **`CLAUDE.md`, "Commands",** the `suite.fix_check` line gains: "`--held --by <name>` is the other check of step 4: this laptop's own corpus attacks and near-miss file against the fix, one line posted; for the person who did not write the fix." Whether a session may run `--held` is hers to say; proposed: on a scripted target yes, as a wiring check, never as the check of step 4.
- **`REHEARSAL.md`:** the hotfix drill's row "The fix holds on cases nobody looked at while writing it" names `suite.replay --corpus --technique`: now the command above; the row in "What exists" says no place and no command for the second: now a command, and still no place but the other laptop.
- **`EXPOSURES.md`:** the four parts after "Near-miss normal requests: a file per fix and commands (t223)"; its item "held-back cases are not built" is now: built as a command, held back by laptop only.
- **`DESIGN.md`:** the decisions above, under "Hotfix loop"; "`--held` is proposed and not built" becomes: built as t227.
- **`FINDINGS.md`, `SETUP.md`:** nothing.
- **Tasks that may be needed, not started:** the line of `--held` names the commit the fix landed as and refuses another (needs the fix's commit as an argument; scope `suite/fix_check.py proof/test_fix_check.py notes/<session>/`). The fix brief names the near-miss file's command (from t223).
