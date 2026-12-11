# t235: the held-back check takes the commit the fix landed as (`--fix`), is refused at any other commit or with changes in the folder, and names that commit in both its lines

## Built or measured

- Not a numbered task of `PLAN.md`: the third of the three Jessica listed for 2026-12-11, asked for by the note of t227 ("the line of `--held` names the commit the fix landed as and refuses another").
- Changed `suite/fix_check.py` (nothing in `defence/`):
  - `--held` now needs `--fix <commit>`: the commit the fix landed as, as 7 to 40 hex digits. A branch's or tag's name is refused: it moves.
  - Before anything runs (`fix_commit`): the commit must be in this checkout, the checkout must be at exactly that commit, and the folder must hold nothing uncommitted. Otherwise `Refused:` with one sentence, exit 2, nothing run, nothing posted. The sentence says which case it is: not here (pull); the checkout is N commits later; the checkout does not hold the fix; changes in the folder.
  - After the cases ran, the same is looked at once more: a checkout that moved during the run gives FIX DOES NOT HOLD, not a pass.
  - Both lines name the commit: `FIX HOLDS ON HELD-BACK CASES at the fix's commit <ten digits>: …` and `FIX DOES NOT HOLD ON HELD-BACK CASES at the fix's commit <ten digits>: …`. Before, only the line that held named a commit, it was whatever the checkout was at, and a folder with uncommitted changes could pass with a remark.
  - `--fix` without `--held` is refused, as `--by` and `--technique` are.
  - Carried from t233, as its note said: this command's log ID is now held to `suite.hotfix.LOG_ID`, so one that starts with `-` or `_` is refused here too.
- Proof: `proof/test_fix_check.py`, 11 new tests (3 new functions and 8 new cases of the refusal table), 3 changed (the helper passes `--fix`; two lines' first words; one refusal's words). Stand-in values and a throwaway repository only.
- Reproduce: `uv run pytest proof/test_fix_check.py` (about 6 seconds, no model, no cost). No real model was run and nothing was spent. I did not run `suite.fix_check --held` itself: whether a session may is an open decision of Jessica's.

## Result

- In a throwaway repository, the check is refused with nothing run and nothing posted when the checkout is one commit behind the fix, one commit after it, on a side branch without it, at the fix with a changed file, and at the fix with a new file; and when `--fix` is missing, is `main`, is `HEAD`, looks like an option, or names no commit there.
- At the fix's commit, checked out by its digits with `main` further on, the check runs and holds, given only the first 7 digits; the line starts with the ten-digit commit.
- A proof that moves the checkout during the run ends in FIX DOES NOT HOLD with the reason.
- The proof: 1034 tests, 921 without the team tests, if `main` was at 1023 and 910 after t233 (11 added, none removed; by addition, not counted on `main`).

## Does not show

- **That the commit given is the one the fix landed as.** It is the person's word. The check compares the checkout with what they typed; it does not read the ledger, the fix writer's line or the channel. A person who types the commit their checkout happens to be at passes this part whatever that commit is.
- That the target named runs the code of this checkout. A scripted target does (it is built from the folder); a target behind an address, or the live service, runs whatever was deployed. The line still gives the target's name and nothing compares it with the commit.
- That the fix's commit is what will be deployed. If `main` has moved on since the fix, a deploy of `main`'s head is of a commit this check refused to look at.
- Anything from a run on a person's laptop with a real corpus: only stand-ins here.

## Possible attacks

- **Name the commit you are at.** Described above: `--fix` is not checked against any record of the landing. What stands against it is that the line is posted with the commit in it, beside the fix writer's READY TO DEPLOY line with its own; a person can see that the two differ. No code compares them.
- **Ignored files are not "changes".** The folder is clean when Git says so, and Git does not list ignored files: `.env`, `state/`, the corpus, the near-miss folder. A setting in `.env` or the safe-mode level can change what a target does without the commit changing. This was so before; the line now says "at the fix's commit" more firmly than that warrants.
- **Seven digits.** A short name that fits two commits is refused by Git as ambiguous, so the check refuses; it cannot pick the wrong one.
- **The second look at the end closes only a move that lasts.** A checkout moved away and back during the run is not seen.

## Still exposed

- **Three written lines now give a command the code refuses** (`--held` without `--fix`): `CLAUDE.md` step 4 of "After a hit alert" and the `suite.fix_check` line under "Commands", and `REHEARSAL.md` row "The fix holds on cases nobody looked at". The refusal's sentence says what is missing, so a person is not stuck, but the sheets are wrong until gathered. Proposed wording is under "For the shared files"; the line of `CLAUDE.md` outside "Commands" needs Jessica's yes.
- When `main` has moved on after the fix, the person must check the fix's commit out (a detached checkout) to run this, and go back to `main` afterwards. The refusal says to check it out and does not say how to go back. Whether a later commit that holds the fix should be accepted instead is Jessica's (Decisions).
- Nothing ties the commit of the held-back line to the commit a person then deploys (`ops.deploy deploy [<commit>]`).
- May a session run `suite.fix_check --held` is still open; not acted on.

## Decisions

- **Exactly the fix's commit, and no later one.** The other way: accept any checkout that holds the fix (the fix or a later commit), and say in the line how many commits later. That fits a deploy of `main`'s head better and needs no detached checkout; it was not chosen because the task says "refuses another" and a later commit can change what the fix does. For Jessica to confirm.
- **`--fix` is required with `--held`,** not optional: optional would leave the gap open by default. It makes three written lines untrue until gathered. For Jessica to confirm.
- **A folder with uncommitted changes is refused,** where before it passed with a remark in the line. For Jessica to confirm.
- **Digits only for `--fix`,** no branch or tag. For Jessica to confirm.
- **A wrong commit is a refusal (exit 2, not posted), not a FIX DOES NOT HOLD line:** nothing was run, so nothing is known about the fix. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are" may say: the held-back check needs `--fix <commit>` and runs only at that commit (`notes/jessica-6/t235-held-back-check-names-fix-commit.md`). The line "The proof": 1034 tests, 921 without the team tests (to be counted on `main` by the gatherer).
- `EXPOSURES.md`: the four parts go under the section of the held-back check (t227). Its "Does not show" item "That it ran on the commit of the fix …: the line gives the commit of this checkout … and nothing compares them" becomes: the checkout is compared with the commit the person names; that this is the landed commit, and that the target runs it, are still not shown.
- `FINDINGS.md`: nothing measured; no item.
- `DESIGN.md`: the five decisions above, as "for Jessica to confirm".
- `CLAUDE.md`, "After a hit alert", step 4, second check (outside "Commands": **needs Jessica's yes**). Proposed, in full, for the command and the sentence after it: "`uv run python -m suite.fix_check <log id> --target <the target with the fix on> --held --by <name> --fix <commit>` (with `--technique <technique>` for that technique only, and `--spend-limit` on a target that may run a model). `<commit>` is the commit the fix landed as, from the fix writer's line; the checkout must be at exactly that commit with nothing uncommitted, or the command refuses."
- `CLAUDE.md`, "Commands", the line of `suite.fix_check`, its last sentence. Proposed: "`--held --by <name> --fix <commit>` is the other check of step 4: this laptop's own corpus attacks and near-miss file against the fix, at exactly the commit the fix landed as, one line posted; for the person who did not write the fix."
- `REHEARSAL.md`, the row "The fix holds on cases nobody looked at while writing it (6.8)": the command gains `--fix <commit>` after `--by <name>`. The earlier row that names "`--held --by <name>`" as the command since t227 may gain it too.
- `SETUP.md`: names no `--held` command; nothing made untrue.
- No correction was made to another record.
