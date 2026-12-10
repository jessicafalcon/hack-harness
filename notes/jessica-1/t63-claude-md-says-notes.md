# t63: CLAUDE.md and SETUP.md now send a task to one note of its own and the shared files to a gathering task; the hook lists notes newest first

## Built or measured

Task 8.1d in `PLAN.md`. Nothing was measured, no model was run and nothing was spent.

- `CLAUDE.md`, "How to work": step 1 no longer splits a task in `PLAN.md`; step 3 is the note (where, its name, its first line, the seven headings of `ops/notes.py`, a finding cited by its task number); step 4 puts the four parts in the note; step 5 has the notes folder in the scope and its example, the rename of the note when a task gets a new number, and the rule on a document the task makes untrue; step 6 says where the note is and that the session does not gather it.
- `CLAUDE.md`, new section "A gathering task": who and when, which notes, the scope, what is carried where, what only Jessica changes, what a gatherer does not do, the line "Notes gathered", the report.
- `CLAUDE.md`, elsewhere: "Read first" names the notes; four rules and one workflow step that named a shared file now name the note; the freeze rule names the notes; in "Commands" the proof count (715 tests on 2026-12-10; 624 without the team tests) and what the session-start hook shows.
- `SETUP.md`: the scope example, two new lines on the note and on gathering, rule 6, who owns the notes, what the hook adds, the first landing (scope `SETUP.md` and the person's notes folder, with a note), and the last line about waiting for the landing before yours. The proof count there is now "about 700".
- `ops/handover.py`: the waiting notes are listed newest first (highest task number first). When more than 20 wait, the ones left out are the oldest, and the count line says "older ones".
- `proof/test_handover.py`: one new test for the order (10 in the file), one changed for the new words.

To reproduce: `uv run pytest` (715 tests, about 60 seconds); `uv run pytest proof/test_handover.py proof/test_sheets.py proof/test_notes.py` for the parts this task touched.

## Result

From this landing a working task claims its code, its tests and `notes/<session>/`, and no shared file, so two tasks that change different code can be open together. This task is the first to work that way: its scope held `CLAUDE.md`, `SETUP.md`, the hook and its test, and this folder, and none of the four shared files. This note is left not gathered on purpose, as the first note for a gathering task that is not the note's own.

## Does not show

- That two tasks have been open together. Only one session has worked since the rule changed.
- That a session which reads the new `CLAUDE.md` cold follows it. This session wrote the wording and then followed it.
- That a gathering is short, or that a gatherer carries a note over rightly. None has run yet.
- That a teammate's first note passes the proof at the first try.
- Anything about the defence. No file under `defence/` changed.

## Possible attacks

- The rules for a gatherer are prose in `CLAUDE.md`; no code holds a gathering to its scope or to "carry over, do not rewrite". A gatherer that rewords an existing item of "Current truths" or "Across everything" is caught only by a person reading the change.
- A note still lands without an approval, and a gatherer now turns its words into lines of `PLAN.md`, `DESIGN.md`, `EXPOSURES.md` and, when a note names a line, the command list of `CLAUDE.md`. The limit written down is that a gatherer carries statements and does nothing else a note asks; that limit is an instruction to a model, not a check.
- A note can name a wrong line for "Commands" (for example that a person's command is fine from a session). From Thursday `CLAUDE.md` is Jessica's and such a landing waits for her yes; until the owners are handed over every landing is hers anyway.
- A task number put on "Notes gathered" without the note being carried hides it from every session; unchanged from 8.1b, and now more tasks depend on that line.
- With newest first, a run of more than 20 new notes hides the oldest waiting ones from the session start, where before it hid the newest. An old note that nobody gathers drops out of sight.
- Between gatherings a session that reads only the shared files acts on what is out of date. The hook shows 560 characters of a note; the decision a task recorded may be in a part that is not shown.

## Still exposed

Since 8.1d the shared files run behind the work: this note's decisions (below) are in no shared file until it is gathered, and `DESIGN.md` still says the hook lists the lowest task number first and marks the choices of 8.1c "for Jessica to confirm". No gathering task has run yet; the first is to be opened only after Jessica answers this task's report. A new command is not in "Commands" until gathered. Nothing in code stops a working task from claiming a shared file.

## Decisions

- Decided by Jessica 2026-12-10: the choices of 8.1b stand as confirmed.
- Decided by Jessica 2026-12-10: the choices of 8.1c are confirmed as built, except the order of the list, which becomes newest first (highest task number first). Built in this task.
- Still open, not blocking (Jessica, 2026-12-10): what "jev" is (task 9.9).
- Confirmed by Jessica 2026-12-10, as the task she set: a task writes one note and no longer writes in the four shared files; a gathering task is any session, one at a time, when she says; only she rewords or removes an item of "Current truths" or "Across everything"; a new finding is cited by its task number; the 8.1d note is left not gathered, and a separate gathering task is opened only after her answer.
- For Jessica to confirm, chosen in this task:
  - a task too big for one sitting does a first part and writes the split in its note, since it may no longer change `PLAN.md`;
  - `SETUP.md`, `REHEARSAL.md` and the command list are named in the note and left to the gathering, and claimed by a working task only when the proof would fail without the change or the document is what the task is for;
  - a gathering task writes no note of its own and claims nothing under `notes/`;
  - a gatherer does nothing a note asks but lines in the shared files, and leaves such a note not gathered and reports it;
  - a gatherer may touch `CLAUDE.md` only in "Commands";
  - a gatherer that finds a note going against an existing item adds the new one, leaves the old and tells her;
  - a session does not start a gathering by itself, not even for its own note; nothing is gathered during the arena;
  - when a task gets a new number, the note is renamed to it;
  - a command in `CLAUDE.md` that lists every waiting note (a one-line call of `ops.notes.waiting`), since the hook shows at most 20; no new module;
  - "Read first" gained an item for the notes; the freeze rule now names the notes (true since 8.1b);
  - in `SETUP.md`: a teammate's first landing claims `SETUP.md` and their notes folder and writes a note, as practice of the real flow; the proof count "about 620" became "about 700";
  - in the hook: the count line says "older ones", and the heading line says the newest task is first.

## For the shared files

- `PLAN.md`: tick 8.1d, but for its last sentence (the first gathering by another task), which is done when this note is gathered. "Where we are": 8.1d is done (2026-12-10, t63); a task now writes one note and the shared files are changed by a gathering task (`CLAUDE.md`, "How to work" and "A gathering task"); the hook lists notes newest first; the proof is 715 tests; the handover line that says each task ends with "the four parts in `EXPOSURES.md`" now means the note. Add t63 to "Notes gathered". Next task: Jessica's to name.
- `DESIGN.md`, "Written records that two open tasks do not both need": the heading can say 8.1d is in force since 2026-12-10; "The hook as built in 8.1c, for Jessica to confirm" becomes confirmed by Jessica 2026-12-10, with "lowest task number first" changed to newest first (highest task number first); the choices of 8.1b confirmed by Jessica 2026-12-10; the choices of this task listed as for her to confirm, or as confirmed if she has answered.
- `EXPOSURES.md`: the four parts above, under the review's section, where 8.1a to 8.1c are.
- `FINDINGS.md`: nothing; no measurement.
- `CLAUDE.md`, `SETUP.md`: changed in this task itself. `REHEARSAL.md`: one line, in the checklist for afterwards, says "The four parts in `EXPOSURES.md` for the rehearsal"; it should say the four parts go in a note of the rehearsal's task, gathered afterwards.
