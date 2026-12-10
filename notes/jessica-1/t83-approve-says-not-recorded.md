# t83: approve now ends with "NOTHING WAS RECORDED" whenever it recorded nothing, says what was typed against the word it needs, and says "approved" only after reading the ledger again

## Built or measured

Task 8.2b in `PLAN.md`; Jessica said to do it on 2026-12-10. It follows finding `t74` (a yes that is not recorded leaves no trace, and says so in one line).

- `ops/team_cli.py`:
  - an answer that is not the word `yes` is refused with what was typed, cut to 20 characters: "Refused: not approved. You typed 'Yes'; the answer must be the word yes, in lower case, with nothing else". The word needed is unchanged: `yes`, with spaces around it allowed as before;
  - whenever `approve` at a terminal records nothing, for any reason (the answer, a task that is not open, a name that owns none of the change, a push that did not arrive), the last line is "NOTHING WAS RECORDED: t70 is NOT approved. Read the line above, then run the command again." After a "Stopped:" it adds that if `status` already shows the approval, it was recorded after all;
  - after the approval is sent, the command reads the ledger again and says "approved" only if the approval is there: "jessica approved t70 as published (…). The ledger shows it: status says (approved by jessica). Its session runs land again." If it is not there, it stops and says so;
  - `at_terminal()` and `typed_yes()` are functions of their own so that the proof can stand in for a terminal.
- `proof/test_team_cli.py`: the approval test now runs the command as at a terminal with five answers that are not `yes`, a task that is not open, and a yes; one new test for an approval that was sent and is not on the ledger. 26 tests in the file.

To reproduce: `uv run pytest proof/test_team_cli.py`. The whole proof is 716 tests. No model, no spend.

## Result

On stand-in repositories: `Yes`, `y`, `yes.`, an empty answer and a 500-character answer each record nothing, leave the ledger where it was, say what was typed and end with the line in capitals; a yes ends with "approved" and "The ledger shows it". An approval that was sent without reaching the ledger is reported as stopped and not as approved. Not yet run by a person at a real terminal.

## Does not show

- That a person reads the last line. It is plainer and it is last; nothing more.
- What happened at the first run for t70. This changes what a later person sees, not what is known of that run.
- The message as it looks in a real terminal; the proof stands in for one.

## Possible attacks

- What was typed is printed back, cut to 20 characters and shown with `repr`, so control characters do not reach the terminal as such. Nothing typed is written to a file or the ledger.
- The second read of the ledger is one more call to GitHub. If it fails after the approval was recorded, the command says "Stopped" and "NOTHING WAS RECORDED" when something was; the added sentence points at `status`, which is what counts. A person could then approve twice; a second approval of the same change is harmless.
- The command is still not what guards an approval: `--by` takes any name, and the check is that `land` refuses without the approval on the ledger.

## Still exposed

A run of `approve` that records nothing still leaves no trace in any file: a person and a session can still disagree about whether it was run, and only `status` settles it. The second clone is still on the laptop.

## Decisions

- Confirmed by Jessica 2026-12-10: do 8.2b.
- For Jessica to confirm, chosen in this task: the last line in capitals; echoing what was typed, cut to 20 characters; reading the ledger again before saying "approved", which the task's text did not ask for; no file that records a failed run; the line also shown when the refusal comes before the question (a task that is not open).

## For the shared files

- `PLAN.md`: tick 8.2b. "Where we are": 8.2b is done (2026-12-10, t83); the proof is 716 tests. **A correction:** the line for t78 there says "gathered by t80"; the gathering task was t81 (its landing message also says t80 and cannot be changed).
- `FINDINGS.md`: under `t74`, that since t83 the command ends with "NOTHING WAS RECORDED" when it recorded nothing and reads the ledger before saying "approved".
- `EXPOSURES.md`, "The team rules": the four parts above.
- `SETUP.md`, section 7, the row for `approve`: the last line is either "… approved …. The ledger shows it" or "NOTHING WAS RECORDED".
- `CLAUDE.md`, "Commands": the proof count is 716 tests on 2026-12-10 (624 without the team tests is unchanged). Step 5 already says the last line must say "approved"; still true.
- `DESIGN.md`: the choices above.
