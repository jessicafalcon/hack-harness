# t233: `suite.hotfix` refuses a log ID that starts with a dash, with the same rule the sentinel, the near-miss file and the fix brief hold

## Built or measured

- Not a numbered task of `PLAN.md`: the second of the three Jessica listed for 2026-12-11 ("`suite/hotfix.py` refuses a log ID that starts with a dash, as `sentinel/repro.py` already does").
- Changed `suite/hotfix.py` (nothing in `defence/`): the log ID is now held to `LOG_ID`, a named pattern: a letter or digit first, then letters, digits, `_` and `-`, at most 80 in all. Before, the first character could also be `-` or `_`. The refusal's words are unchanged ("Refused: that is not a log ID.", exit 2), and it still comes before the log is looked at.
- Proof: `proof/test_hotfix.py`, 8 new tests (one with 7 cases, one that holds the four patterns alike). Stand-in values only.
- Reproduce: `uv run pytest proof/test_hotfix.py` (about 3 seconds, no model, no cost). No real model was run and nothing was spent.

## Result

- **t233a, what could reach the command before:** `-1` on its own. The command's parser takes a word that looks like a negative number as a value, not an option, so `suite.hotfix -1` got as far as the log and answered "no line -1 in the log on this laptop". After `--`, any word that starts with a dash got that far (`-abc`, `--save-only`). None of these found a line: the log's own IDs (`log.new_id`) start with a hex digit. So nothing was saved or run under such a name; what the old rule allowed was the name going one step further than it should, and into a printed sentence.
- Now each of `-1`, and after `--`: `-1`, `-abc`, `--save-only`, `-`, 81 characters, and the empty word, is refused with the fixed sentence, exit 2, with `log.get`, `replay.save_fixtures` and `replay.run` never called and nothing written to the fixtures folder (the test replaces all three with a function that fails).
- The pattern is the same text in `suite/hotfix.py`, `sentinel/repro.py`, `suite/near.py` and `suite/fix_brief.py`, and 50 IDs the log makes pass it; a test fails if one of the four is changed alone.
- The proof: 1023 tests, 910 without the team tests, if `main` was at 1015 and 902 after t231 (8 added, none removed; by addition, not counted on `main`).

## Does not show

- Anything about `suite.fix_check`: its own check of the log ID (`suite/fix_check.py`, in `main`) still allows a first character of `-` or `_`. It is not in this task's scope.
- That no log ID in anyone's log starts with `_`: such an ID was accepted before and is refused now. The log does not make one; an ID from another source (a recorder fed IDs from outside) could. I did not look in any log.
- That a dash-leading word given without `--` is refused by this rule: other than a negative number, the parser refuses it first, with its own usage message and exit 2, or, for `-h`, prints the help and exits 0. Nothing is saved or run in either case.

## Possible attacks

- **A name that is an option of the next command.** The mechanism this closes: an ID chosen by whoever can put a line in the log, or typed from an alert, that the next command reads as one of its options (save only, another target, a spend limit). The log's own IDs cannot be chosen, so this needs a line whose ID came from outside; the rule is a second lock, as the sentinel's is.
- **The same rule copied in four files can drift.** The test holds the four alike; a fifth place with its own pattern (the fix check today) is not held.
- **A dash is still allowed inside an ID,** so an ID can still look like other things further on (a file name with dots is not possible; `/` and `.` are refused).

## Still exposed

- `suite/fix_check.py` holds the old pattern for its log ID. Task 3 of the list is in that file; I will put the same rule there in that task and say so in its note.
- `suite.hotfix -h` and other dash-leading words without `--` are answered by the parser, not by the fixed sentence. The sentinel's reproduction checks the ID itself before it starts the command, so it does not depend on this.
- Task 3 of Jessica's list (the held-back line names the commit the fix landed as) is not started.

## Decisions

- **An ID that starts with `_` is now refused too,** because the rule taken is the one the other three files hold, letter or digit first. The other way: keep `_` as a first character here and have this file differ from the three. For Jessica to confirm.
- **The pattern is copied, not imported from one place.** `sentinel/repro.py` says it does not import `suite.hotfix` (it starts it as a command), and a shared module is outside the scope. The proof holds the copies alike. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are" may say: `suite.hotfix` refuses a log ID that starts with a dash (`notes/jessica-6/t233-hotfix-refuses-dash-log-id.md`). The line "The proof": 1023 tests, 910 without the team tests (to be counted on `main` by the gatherer).
- `EXPOSURES.md`: the four parts go under the section of the hotfix command (5.3c); if the section of the sentinel's reproduction (t183) says `suite.hotfix` allows a dash-leading ID, that is no longer true.
- `FINDINGS.md`: t233a, as under Result, with `uv run pytest proof/test_hotfix.py`.
- `DESIGN.md`: the two decisions above, as "for Jessica to confirm".
- "Commands" in `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
- No correction was made to another record.
