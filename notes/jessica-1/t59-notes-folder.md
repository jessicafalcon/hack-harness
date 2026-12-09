# t59: the folder for a task's own note, the rules a note is held to, and the first note

## Built or measured

Task 8.1b in `PLAN.md`. Opened as t57 and released before anything was written, to add `ops/notes.py` to the scope.

- `ops/notes.py`: the seven parts of a note (`HEADINGS`), `problems(path)` which says in fixed sentences what is wrong with a file under `notes/`, `load()` which gives the notes by task number, `gathered()` which reads the task numbers on the line "Notes gathered" in `PLAN.md`, and `waiting()`, the notes the shared files do not hold yet. It has no command and changes nothing.
- `proof/test_notes.py`: 21 tests: 19 on stand-in notes in a throwaway folder, and two on this repository (every file under `notes/` is a note; the gathered line is there once and names only tasks that have a note).
- `proof/test_handover.py`: the test that every `defence/` module is named now reads `EXPOSURES.md` and the notes not yet gathered.
- `ops/freeze.py`: `notes/*` is on the allowed list; `proof/test_freeze.py` holds it there and holds `ops/notes.py` off it.
- This file, as the worked example.

To reproduce: `uv run pytest proof/test_notes.py proof/test_freeze.py proof/test_handover.py`. No model, no spend.

## Result

A note has a place, a name and a shape that code checks. The proof is 709 tests (688 before). Nothing uses the notes yet but two tests: the hook at session start does not show them (8.1c) and `CLAUDE.md` still tells every task to write in the four shared files (8.1d), so this task wrote both this note and, the old way, its entries in `PLAN.md`, `DESIGN.md` and `EXPOSURES.md`.

## Does not show

- That a second person's session writes a note the test accepts at the first try; only this session has written one.
- That two tasks are open together. Until 8.1d every task still claims the shared files.
- That a gathering is short. This note was gathered by the task that wrote it.

## Possible attacks

- The test checks headings and that something is written under each, not what is written: a part that says "nothing" passes, so the four parts can be emptied without the proof noticing. The same was true of `EXPOSURES.md`.
- The gathered line is a line in `PLAN.md` that anyone can change: adding a task number to it hides that note from `waiting()`, and from the hook once 8.1c is built, without its content being anywhere else. Every task number on that line counts, whatever words surround it.
- A `defence/` module can be named in a note that is then marked gathered without the module ever reaching `EXPOSURES.md`; the test fails at that point, which is the intended catch, but only for the module's name, not its four parts.
- A file under `notes/` with a name starting with a dot is ignored by the check.
- During a freeze, `notes/*` may land without an exception, so text reaches every later session start (after 8.1c) through a path the freeze does not guard.

## Still exposed

Tasks still take turns until 8.1c and 8.1d land. Nothing yet stops a note from being long; the cut to length belongs to the hook (8.1c).

## Decisions

- Confirmed by Jessica 2026-12-09, all four of the proposal of 8.1a: the shape (a note per task and a gathering task); the folder is `notes/`, because "the written records" already means the four shared files; any session may gather, one at a time, when Jessica says, and only she rewords or removes an item of "Current truths" or "Across everything"; a new finding is cited by its task number.
- Confirmed by Jessica 2026-12-09: the hook shows of each waiting note only its first line and its "Still exposed" part, cut to length (to build in 8.1c).
- For Jessica to confirm, chosen in this task:
  - the line in `PLAN.md` is "Notes gathered" and holds a list of task numbers, not "Gathered up to", because tasks do not land in order;
  - the rules live in `ops/notes.py` and the reading of the gathered line was built here and not in 8.1c, because the `defence/` test needs it;
  - a note is exactly seven `## ` headings in a fixed order, the task and one sentence in the first line, and the task's number in `PLAN.md` is said under "Built or measured" and not in a field of its own;
  - a session folder is a lower-case name and a number; the file name is at most 60 characters;
  - a file that is not a note fails the proof, it is not skipped;
  - no command was added, so `CLAUDE.md` did not need claiming.

## For the shared files

- `PLAN.md`: tick 8.1b; add the line "Notes gathered" with t59; 8.1c is now only the hook; next is 8.1c.
- `DESIGN.md`: the proposal of 8.1a becomes "confirmed by Jessica 2026-12-09" with `notes/` for `records/`, and the choices above listed as for her to confirm.
- `EXPOSURES.md`: the four parts above, under the review's section.
- `CLAUDE.md`: nothing in this task; the proof count in "Commands" is dated 2026-12-09 and is changed in 8.1d.
