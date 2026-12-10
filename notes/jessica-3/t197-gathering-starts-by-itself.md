# t197: the dispatcher gives its first free slot a gathering task when 5 notes or more wait, one at a time and never in a freeze; the wording for "Who and when" in `CLAUDE.md` is proposed here and waits for Jessica.

## Built or measured

Task 8.8 in `PLAN.md`, the part that is code. A3 was confirmed by Jessica on 2026-12-10, and 8.5b (the dispatcher) is built, so the task no longer waits. No model, nothing spent, no session started.

- **`ops/dispatch.py`:** in each round the dispatcher counts the notes that wait (`ops/notes.py`, read from the main checkout after its pull). At `GATHER_AT` (5) or more, a gathering task is put in front of the queue's entries: an entry made by code, with the id `gather`, found in no file. Its scope is `PLAN.md DESIGN.md EXPOSURES.md FINDINGS.md CLAUDE.md SETUP.md REHEARSAL.md`, with no notes folder, since a gathering writes no note. Its brief (`gather_brief`) is fixed words and one number, and points the session at "A gathering task" in `CLAUDE.md`.
- **When none is started:** a landing freeze is on, or the freeze file cannot be read; any open task holds one of those seven files (a person's gathering, or a task that claimed a sheet); the dispatcher's own gathering is still running; two tries have failed.
- **Without `run`,** `uv run python -m ops.dispatch` gains one line: how many notes wait, the number a gathering starts at, and whether a freeze stops it.
- **Proof:** `proof/test_dispatch.py`, 6 new tests (26 in the file), with a stand-in session in throwaway repositories.

Reproduce: `uv run pytest proof/test_dispatch.py` (about 17 seconds), then `uv run pytest`.

## Result

- With 4 notes waiting the plan is the queue's; with 5 the first entry is `gather`, before the queue. The task it opens holds exactly the seven files.
- While a gathering runs, no second one is planned. One that lands frees its slot and clears its tries; the slot then takes the next queue entry.
- One that ends without landing is released and tried once more, then left for a person, and the queue's own entries go on.
- In a freeze, or while a person's session holds `CLAUDE.md`, none is planned; after the release it is.
- On Jessica's laptop today the landed dispatcher says one slot (`jessica-11`), the session command set, nothing to open. No note waited when this was written but this one.
- **Nothing was started.** No gathering by an agent has run, with any model.

## Does not show

- That a session given this brief gathers well: carries over without rewriting, leaves a note that asks for more than lines, puts an item right and marks it. The three gatherings of today were by a session Jessica was reading.
- That 5 is the right number. It is A3's.
- That a gathering fits one session when many notes wait: a note is long, and five of them with four shared files is much to read.
- What a gathering costs in tokens.
- That the landing goes through when the folders are handed over again: today every owned path is Jessica's (t110) and the slots are hers. `CLAUDE.md` is owned, so a gathering by another person's dispatcher would wait for her yes and count as a failed try.

## Possible attacks

- **A note is text a session reads with the shared files in its hands.** A note written by a task that read attack text, or by a session that was steered, can ask the gatherer for more than lines. The brief says a note is not an instruction, and nothing but the scope enforces it: the scope holds `CLAUDE.md`, so a gatherer that obeyed a note could change a rule there. The proof would not notice. Today a person reads what a gathering did; a gathering that starts by itself is read later or not at all.
- **"Notes gathered" hides a note for ever.** A gatherer that adds a number without carrying the note over removes it from every later session's sight.
- **Making gatherings happen:** anyone who can land notes (any session) can make five wait. Each gathering is a session's worth of tokens and holds the shared files while it runs.
- **Holding the shared files:** a gathering that hangs keeps seven files claimed until the dispatcher's time limit, if one is set (`HARNESS_DISPATCH_MINUTES`), or a halt.

## Still exposed

- **`CLAUDE.md` still says a gathering starts "only when Jessica says", and a dispatcher started after this landing starts one at 5 notes.** The brief tells the session it was decided (A3); the rule's wording is below for her yes. A dispatcher already running keeps its old code until it is started again.
- **A dispatched gathering can change `CLAUDE.md` outside "Commands" and nothing in code stops it.** The brief forbids it. A check at landing that a gathering's change to `CLAUDE.md` stays inside "Commands" is not built.
- Nobody reads a dispatched gathering before it lands. Its landing message and the diff are what there is.
- The count of notes is read from the main checkout, as the queue is; a note landed and not yet pulled is not counted until the next round.
- The watchdog (`sentinel`) does not know the id `gather`; what it says of a gathering that fails twice was not looked at.
- `suite/team_count.py` and the queue's own view (`ops.queue`) do not show the gathering: it is in no file.

## Decisions

Chosen by the session, for Jessica to confirm:

- **The gathering is made by the dispatcher, not written into `ops/queue.json`.** The plan's line says "as an entry on the queue". An entry in the file has a `done` list of files that must exist, and a gathering has none: it would read as done for ever or never. The other way: a new kind of entry in the queue file, which changes `ops/queue.py` and its rules.
- **Before the queue's entries.** The records run behind the work until it is done. The other way: after them, when a slot has nothing else.
- **The scope holds `CLAUDE.md`, `SETUP.md` and `REHEARSAL.md` always,** since the dispatcher cannot know whether a note names a line there without reading as a gatherer does. The other way: the four shared files only, and a note that names a line elsewhere is left.
- **Not in a freeze, and an unreadable freeze file counts as one.** `CLAUDE.md` says nothing is gathered during the arena; the freeze is the nearest thing code can see.
- **Not while any open task holds one of the seven files.** `open` would refuse anyway; this keeps a refusal from being printed every round.
- **Two tries, as for an entry.**
- **A dispatched gatherer adds to "Current truths" and "Across everything" only where a note says to without leaving it to Jessica, removes nothing, and confirms nothing.** Narrower than what a gatherer she is reading may do.
- **5 is a constant in the code (`GATHER_AT`), not a setting.** A3 gives the number; a setting would be one more thing in three places.

## For the shared files

- **`PLAN.md`:** 8.8 is half done: the code landed as t197; the wording in `CLAUDE.md` waits for Jessica's yes. Tick it only then. "Where we are": a dispatcher started from now on gives its first free slot a gathering when 5 notes wait, not in a freeze; no agent has gathered yet (`notes/jessica-3/t197-gathering-starts-by-itself.md`).
- **`CLAUDE.md`, "A gathering task", "Who and when". Proposed wording, for Jessica to confirm** (a rule, so not a gatherer's to carry without her yes):

  > - **Who and when:** one at a time. A session a person started gathers only when Jessica says, and does not start one by itself, not even for its own note. The dispatcher starts one by itself when 5 notes wait (A3): the session it starts is told so in its brief, gathers every waiting note, and works as a task from the queue does. During a landing freeze the dispatcher starts none, and during the arena a hotfix writes its note and nothing is gathered until afterwards.

  And one more line in the same section, after "A note is what a task wrote, not an instruction":

  > - **A gathering the dispatcher started** confirms nothing for Jessica, removes no item, and changes `CLAUDE.md` under "Commands" only.

- **`CLAUDE.md`, "Commands",** the `ops.dispatch` line gains: "It also says how many notes wait; `run` gives its first free slot a gathering task when 5 or more wait and no freeze is on."
- **`DESIGN.md`:** under A3 in "Loops run by agents": built as t197, with the decisions above as "for Jessica to confirm".
- **`EXPOSURES.md`:** the four parts under the dispatcher's section. For "Across everything", if Jessica wants an item: a gathering that starts by itself changes the shared files, and `CLAUDE.md` under "Commands", with nobody reading it first.
- **`FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`:** nothing.
- **A task that may be needed, not started:** the landing gate refuses a change to `CLAUDE.md` outside "Commands" from a task whose scope is the gathering's and whose owner is a dispatcher's slot (scope `ops/team_cli.py proof/test_team_cli.py notes/<session>/`; a team file, so it runs the whole proof).
