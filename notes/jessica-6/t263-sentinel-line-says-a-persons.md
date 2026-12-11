# t263: the sentinel's line in "Commands" says in the list's usual words that it is a person's, and the test of t261 now reads it

## Built or measured

- Not a numbered task of `PLAN.md`: the thought the note of t261 left; Jessica's "ok fix the wording" 2026-12-11.
- `CLAUDE.md`, "Commands", the line of `uv run python -m sentinel`, one sentence added at its end: "Apart from the test alert when Jessica asks, the sentinel is for a person in their own terminal only: do not try to run it from a session." The line already said a session does not run the sentinel, and that `--test-alert` is run only when Jessica asks; no rule changed.
- `proof/test_skills.py` (no new test, two changed): a line marked so with no command word of its own is read as the module with any argument; the sentinel is among the commands the reading must find (18 now), and it is refused as a skill's check alone, with `--watch 5` and with any word.
- Nothing in `defence/`. Reproduce: `uv run pytest proof/test_skills.py` (under a second, no model, no cost). The sentinel was not run. No real model, nothing spent.

## Result

- The reading finds 18 commands of a person's; all are refused as a check.
- The proof: 1119 tests, 1004 without the team tests: none added.

- The first landing was refused once: the sentence named the option in backticks after the line's last command, and `proof/test_sheets.py` (t213) read it as an option of `suite.hotfix`. The sentence now says "the test alert" in words.

## Does not show

- Another command marked for a person in other words, or one in no line of "Commands".
- That `--test-alert` is refused or allowed anywhere by code: as a skill's check it is refused, with the rest of the sentinel.

## Possible attacks

- As t261: a new person's command written into "Commands" without the sentence is not seen by the test.

## Still exposed

- `skills/` has no owner.
- The exception in the sentence (`--test-alert` when Jessica asks) is words: nothing ties a session's run of it to her asking.

## Decisions

- **The sentence keeps the exception for `--test-alert`** that the line already had, rather than saying "with any argument", which would have changed a rule. For Jessica to confirm.
- **This working task claimed `CLAUDE.md`,** since the document is what the task is for. Confirmed by Jessica 2026-12-11 ("ok fix the wording").

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": nothing beyond the line for t261. The line "The proof": 1119 tests, 1004 without the team tests.
- `EXPOSURES.md`: in "The shape of a learned skill (task 5.6a, t257)", with what t261 carries: the sentinel is marked with the sentence since t263 and read by the test.
- `DESIGN.md`: the first decision, as "for Jessica to confirm".
- "Commands" in `CLAUDE.md`: already changed by this task; nothing to carry.
- **A correction in my own notes folder:** `notes/jessica-6/t261-skills-list-held-to-commands.md` says the sentinel is "held by hand only"; since t263 the test holds it. Marked in that note.
- `FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
