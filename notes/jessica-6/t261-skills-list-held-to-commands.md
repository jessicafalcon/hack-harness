# t261: a test holds the list of a person's commands in `ops/skills.py` against "Commands" in `CLAUDE.md`: every command given there to a person is refused as a skill's check

## Built or measured

- Not a numbered task of `PLAN.md`: the task the note of t257 proposed; Jessica's "ok" 2026-12-11.
- Changed `proof/test_skills.py` only, 2 new tests. `ops/skills.py` did not need a change (nothing in `defence/`).
- The test reads the "Commands" section of `CLAUDE.md`: on each line that starts with a `uv run python -m <module>` command, every sentence with the words "for a person in their own terminal only" gives the commands named in backticks in it, or, with none, the line's own command. Each must be refused by `skills.checkable`.
- Reproduce: `uv run pytest proof/test_skills.py` (under a second, no model, no cost). No real model was run and nothing was spent.

## Result

- The reading finds 17 commands of a person's in today's list (the spend lift, the budget reset, the mode, three of deploy, three of the freeze, six of the team, the dispatcher's `run`, `log reply`); all 17 are refused as a check.
- The test bites: with `lift` taken out of the module's list in memory, `ops.spend lift` is named as allowed.
- The 17 are also written in the test, so a rewording of the list that the reading no longer follows fails it and does not empty it.
- The proof: 1119 tests, 1004 without the team tests, by addition (2 added to 1117 and 1002).

## Does not show

- A person's command that the list marks in other words. The sentinel is one: its line says a session does not run it, and `--test-alert` "only when Jessica asks", without the sentence the test reads. `ops/skills.py` refuses the sentinel by its own list; this test does not hold that.
- A command that is in no line of "Commands".
- Anything about what a skill's "Steps" tell a session to run: only the "done when" checks.

## Possible attacks

- **The test reads `CLAUDE.md`, which a gathering changes:** a line for a new person's command written without the sentence is not seen, and a skill could then name it as a check. The owner's yes for a dispatched change to that file, and the review of a skill, stand against it.
- The 17 written in the test are a third copy; they fail loudly, not silently, when the list changes.

## Still exposed

- Any command marked for a person in other words is held by hand only. *(Put right 2026-12-11, t263: this said the sentinel and any command marked in other words are held by hand only; the sentinel's line carries the sentence since t263 and the test reads it.)*
- `skills/` still has no owner.

## Decisions

- **The reading lives in the test, not in `ops/skills.py`:** the module does not come to depend on the wording of `CLAUDE.md` when it runs. The other way: `checkable` reads the list itself. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": the skills module's list is held to "Commands" (`notes/jessica-6/t261-skills-list-held-to-commands.md`). The line "The proof": 1119 tests, 1004 without the team tests (to be counted on `main`).
- `EXPOSURES.md`: in "The shape of a learned skill (task 5.6a, t257)", "Still exposed": "the list of a person's commands drifts from `CLAUDE.md` when a command is added; the note proposes a task" is now: held by a test for the commands marked with the sentence "for a person in their own terminal only"; the sentinel is not marked so.
- `DESIGN.md`: the decision, as "for Jessica to confirm".
- "Commands" in `CLAUDE.md`: nothing to change. A thought for Jessica, not a line: the sentinel's line could carry the same sentence, so the test reads it too.
- `FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
