# t74: the approve of t70 that was not found, reviewed from the ledger and the code: one approval reached the ledger, and a yes that is not recorded leaves no trace

## Built or measured

A follow-up to task 8.2 in `PLAN.md`, asked for by Jessica on 2026-12-10 ("I did say yes to the uv run. Review it"). Nothing was built. Read: the history of the ledger branch with its times, the push record of the main checkout, and the path of `approve` in `ops/team_cli.py` and `ops/team_git.py`. No model, no spend.

To see the same: `git log origin/team -6 --format='%h %ci %an | %s'` and `git reflog show origin/team --date=iso` in the main checkout.

## Result

- **One approval of t70 reached the ledger, not two.** It was committed at 11:56:32 and pushed at 11:56:34 on 2026-12-10, from the main checkout, as "t70 approved by jessica". t70 was claimed at 11:52:55 and landed at 11:56:51. Between the claim and 11:56:32 the ledger has no step at all.
- **Jessica says she answered yes the first time.** The ledger holds nothing from that run. A run of `approve` that records nothing leaves no trace anywhere, so which of the following happened cannot be told from the files:
  1. the answer was not exactly `yes` in lower case with nothing else (`Yes`, `y`, `yes.` are all a no): the command prints "Refused: not approved; nothing was recorded";
  2. the push did not reach GitHub: it prints "Stopped:" and that nothing shared is half-done;
  3. the name after `--by` owned none of the change, or the task was not open: "Refused:" with the reason;
  4. others changed the ledger first three times running: not possible here, nothing else moved.
  On a yes that is recorded, the line is "jessica approved t70 as published (…). Its session runs land again."
- **`status` and `land` read GitHub each time,** not a copy kept in the clone, so the session's two looks that found no approval were true at the time they were made. The second look was made before 11:56:34: the session checked while the second `approve` had not yet been sent.

## Does not show

What the first run printed. Nobody kept it, and the session never sees a person's terminal. That the first answer was mistyped is the likeliest of the four and is not shown.

## Possible attacks

- A person who believes they approved, and a session that finds no approval, disagree with nothing to settle it. The easy way out is for the person to tell the session to get the work in anyway. The command refuses that; the pressure is on the session and on the person.
- A refusal by `approve` is one line that starts with "Refused:" after a screen of the change. It can be missed, and the person then tells the team the change is approved.

## Still exposed

A run of `approve` that records nothing leaves no trace: not on the ledger, not in a file. The answer must be exactly `yes`, and the line that says it was not taken is easy to miss. Sofia and Carlos will meet this on their first approval.

## Decisions

- Told by Jessica 2026-12-10: she answered yes at the first run of `approve`.
- For Jessica to decide, not done: whether `approve` should say more clearly that nothing was recorded, and what was typed against what is needed (a change to `ops/team_cli.py`, hers, with its test). The exact word `yes` would stay.
- Chosen in this task, for her to confirm: the review written as a note of its own before the gathering, since a gatherer may add nothing a note does not say.

## For the shared files

- `FINDINGS.md`: with the finding `t69`, as `t74`: one approval on the ledger at 11:56:32; a run of `approve` that records nothing leaves no trace; the four ways a typed answer records nothing.
- `EXPOSURES.md`, "The team rules: several agents on one repo": the "Still exposed" line above.
- `SETUP.md`, section 7, the row for `approve`: add that the answer is the word `yes` exactly, and that the last line must say "approved"; a line starting "Refused:" or "Stopped:" means nothing was recorded.
- `PLAN.md`: a possible small task under phase 8, waiting for Jessica's yes: `approve` says plainly when nothing was recorded.
- `DESIGN.md`: nothing.
