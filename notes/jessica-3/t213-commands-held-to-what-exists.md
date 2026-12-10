# t213: the proof now holds "Commands" in `CLAUDE.md` to modules, scripts, files, sub-commands and options that exist, and to saying of each person-only command that it is a person's; a sentence in plain words that says otherwise still passes.

## Built or measured

No task of its own in `PLAN.md`: proposed in the note of t209, asked for by Jessica on 2026-12-10. `proof/test_sheets.py` only; no model, nothing spent.

Three new tests, over the bullets under `## Commands`:

1. **What a line names exists:** every `python -m <module>`, every `uv run python <script>.py`, every file in a code span (but `ops/freeze.json`, which is there only once a freeze has been set), and every sub-command of `ops.team`. The section is one list of bullets with no section after it.
2. **Every `--option` in a code span is in the source** of the repo command the line last showed before it.
3. **A person's command is said to be a person's:** seven marks (the spend lift, the mode's `set`, `deploy`/`rollback`/`stop`, the freeze's `on`/`off`/`allow`, the dispatcher's `run`, `log reply`, and the six of `ops.team`) are each on exactly one line, followed there by "for a person in their own terminal only" and "do not try to run"; `--test-alert` is on one line with "run it only when Jessica asks"; and no sentence that says "fine from a session" names one of them.

Reproduce: `uv run pytest proof/test_sheets.py` (15 tests, under a second).

## Result

- The command list as it stands passes all three. Writing them found nothing untrue in it: 2 expected things had to be allowed for (`ops/freeze.json` not existing; an option shown after a second command on the same line).
- Nine bad changes were tried in memory, with the file untouched. Refused: a module that does not exist; a script that does not exist; a sub-command `ops.team` does not have; an option a module does not have; a new `## ` section after the list; the spend lift's line changed to "fine from a session"; a new line saying the mode's `set` is fine from a session; a second line that repeats the lift's mark. **Passed: a new line that says in plain words, with none of the marks, that a session may run the lift.**
- The proof is 990 tests by this note's count (987 and three), 878 without the team tests; not counted on `main`.

## Does not show

- That a line is true: a command can exist and the line can still say the wrong thing about its cost, its time or what it changes.
- That a session may not be told to do harm under "Commands". The third test knows seven marks and one phrase; words it does not know pass, as the ninth try shows.
- Anything about the rest of `CLAUDE.md`, which `land` holds from dispatched sessions (t209) and nothing holds from a person's session but the owner's yes.

## Possible attacks

- **Plain words.** A gatherer steered by a note adds a bullet that names a real, harmless command and then says in a sentence what a session may do. The tests pass; every later session reads it as part of the rules file.
- **A real option used wrongly:** a line can show a person-only action through options that exist (`--by <name>` on a command a session may run) without one of the seven marks.
- **Changing the test.** `proof/` is owned by nobody: the session that changes the list can change `proof/test_sheets.py` in the same landing, if its scope holds it. A gathering's scope does not.
- **The marks themselves:** rewording a person's line so that the mark is gone fails the test, which is the point; but it also means an honest rewording by Jessica fails until the mark in the test is changed too.

## Still exposed

- **A sentence in plain words under "Commands" that tells a session it may do a person's thing passes the proof and `land`. Only a reader stops it, and a dispatched gathering has no reader before it lands.**
- The option test reads a module's source for the quoted option; an option built another way would be reported missing, and one that is in the source but unused would pass.
- `SETUP.md` and `REHEARSAL.md` are held to modules and files, not to options.
- The test count in the first line of "Commands" is held by nothing; it is put right by each gathering.

## Decisions

Chosen by the session, for Jessica to confirm:

- **In `proof/test_sheets.py`,** beside the two sheets, not a new file.
- **Seven marks, written in the test as the list has them today.** The other way: derive them from code (`PERSON_ONLY` exists for `ops.team` only).
- **`ops/freeze.json` allowed to be absent.**
- **An option is looked for as a quoted string in the source,** not by running each command's `--help`: nothing is run, and some commands have no parser.
- **No try at judging plain words.** A list of forbidden phrases would grow and still miss; a model that judges is against "code decides".

## For the shared files

- **`PLAN.md`:** nothing to tick. "Where we are": "Commands" in `CLAUDE.md` is held to what exists and to saying which commands are a person's (t213); a plain sentence that says otherwise still passes (`notes/jessica-3/t213-commands-held-to-what-exists.md`).
- **`EXPOSURES.md`:** the four parts after "The rules file held from dispatched sessions (t209)"; its item "`proof/test_sheets.py` does not hold `CLAUDE.md`" is now: it holds the command list to what exists.
- **`DESIGN.md`:** the decisions above, beside those of t209.
- **`CLAUDE.md`, "Commands":** the test counts, once counted on `main` (expected 990 and 878). "Read first", item 7, says `SETUP.md` and `REHEARSAL.md` "are checked by `proof/test_sheets.py`"; the command list now is too, and that line is a rule's, so Jessica's to change.
- **`FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`:** nothing.
