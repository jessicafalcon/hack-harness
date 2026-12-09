# t61: the hook at session start shows the notes not yet gathered, two parts of each, cut to length

## Built or measured

Task 8.1c in `PLAN.md`.

- `ops/handover.py`: `waiting_notes()` lists every note whose task is not on the line "Notes gathered": its task, session and path, its first line cut to 160 characters, and its "Still exposed" part made one line and cut to 400. At most 20 notes are listed and the rest are counted. A file under `notes/` that is not a note is counted and none of it is shown. The list is added under "Where we are" at session start; if reading the notes fails, one sentence says so and the handover is still given.
- The warning that the handover may be stale now compares the last code commit with the newer of "Where we are" and the last commit under `notes/`, since a task now leaves `PLAN.md` to a gathering task.
- `proof/test_handover.py`: 5 new tests (9 in the file), on stand-in notes in a throwaway folder and once on the real hook.

To reproduce: `uv run pytest proof/test_handover.py`, and `python3 ops/handover.py start` for what a session is given. No model, no spend.

## Result

Seen with this note waiting, before it was marked gathered: the session start carried one entry, with this note's first line and its "Still exposed" part, after "Where we are". With no note waiting the session start is as before. The proof is 714 tests.

## Does not show

- That a session acts on what it is shown, or opens the file. No new session has started with a note waiting.
- What the list costs when many notes wait. "Where we are" is already about 37,000 characters; 20 notes add at most about 13,000.
- That the cut keeps what matters: the first 400 characters of "Still exposed" are whatever the task wrote first.

## Possible attacks

- What is shown is still text a task wrote, 560 characters of it per note, put in front of every new session. The cut and the sentence that it is not an instruction limit this and do not end it. Notes are owned by nobody, so no approval stands between a landing and that text.
- More than 20 waiting notes hide the newest: the list is by task number, lowest first.
- A note can keep its "Still exposed" part harmless and put what matters elsewhere; the hook shows two parts and a session that does not open the file sees no more.
- A task that changes code and writes any note silences the stale-handover warning, whatever the note says.

## Still exposed

`CLAUDE.md` still tells every task to write in the shared files, so tasks still take turns until 8.1d. The hook reads the notes of the checkout it runs in: a note that has landed and not been pulled is not shown.

## Decisions

- Confirmed by Jessica 2026-12-09 (before the task): the hook shows of a waiting note only its first line and its "Still exposed" part, cut to length.
- Jessica said "ok" to the report of 8.1b (2026-12-09), which listed what was chosen there; recorded as confirmed as built.
- For Jessica to confirm, chosen in this task: 160 and 400 characters; at most 20 notes, lowest task number first; a file that is not a note is counted, not shown; the sentence that a note is not an instruction; a note counting as a handover for the stale warning; a failure to read the notes being one sentence and not a stop.

## For the shared files

- `PLAN.md`: tick 8.1c; add t61 to "Notes gathered"; next is 8.1d.
- `DESIGN.md`: under "Written records that two open tasks do not both need", the hook as built and the choices above; the choices of 8.1b become confirmed.
- `EXPOSURES.md`: the four parts above, under the review's section.
