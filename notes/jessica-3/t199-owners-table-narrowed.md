# t199: the owners table now asks for a yes only on `defence/`, `CLAUDE.md`, `.claude/`, the dependencies and the five team files, all Jessica's; every other path lands on the proof alone, and the wording Jessica approved for 8.8 is in `CLAUDE.md`.

## Built or measured

Task 8.9 in `PLAN.md` (A4, confirmed by Jessica 2026-12-10; started at her word the same day). No model, nothing spent.

- **`ops/team_owners.json`:** `owners` holds ten entries, all `jessica`: `defence/`, `CLAUDE.md`, `.claude/`, `pyproject.toml`, `uv.lock`, `ops/team.py`, `ops/team_cli.py`, `ops/team_git.py`, `ops/team_hook.py`, `ops/team_owners.json`. Gone from it: `ops/` (but for those five files), `targets/`, `recorder/`, `sentinel/`, `attacks/`, `fanout/`, `suite/`, `skills/`, `proof/conftest.py` and `AGENTS.md` (no such file exists). The table `from_thursday` is removed: every entry left is Jessica's, so there is no hand-over to make.
- **`proof/test_team_git.py`:** the test of the real file is rewritten: one table, every entry Jessica's, the ten guarded, and sixteen named paths owned by nobody.
- **`CLAUDE.md`, step 5:** the sentences on t110 and on the split by person are replaced by one that names what is owned. **"A gathering task":** "Who and when" and one new line, in the words Jessica said yes to on 2026-12-10 (task 8.8, proposed in `notes/jessica-3/t197-gathering-starts-by-itself.md`).
- **`SETUP.md`, section 4:** the table's last column is "Where you work"; two lines say what a landing waits for.

Reproduce: `uv run pytest proof/test_team_git.py` (about 12 seconds), then `uv run pytest`.

## Result

- The proof passes with the new table. The code that reads it (`ops/team_git.py`, `ops/team.py`) is unchanged: the most specific entry wins, and a path with no entry needs nobody's yes.
- For a session of Jessica's nothing changes today: every path was hers since t110.
- For a teammate's session, once there is one: a landing under `ops/`, `targets/`, `recorder/`, `sentinel/`, `attacks/`, `fanout/`, `suite/` or `skills/` waits for nobody, whoever the person is; a landing that touches one of the ten waits for Jessica.
- Not tried with a second person: no teammate's session has landed under this table.

## Does not show

- That the ten are the right ten. They are A4's list, with `.claude/` added by the session (see "Decisions").
- That a teammate's landing now goes through without a wait: read from the rules and the test of `owner_of`, not from a landing by `sofia-1` or `carlos-1`.
- That less waiting makes the team faster. Nothing was measured.

## Possible attacks

With the table narrow, these paths change what the team's agents do or what is defended, and no person's yes stands in front of them. The proof and the hook still do.

- **`ops/queue.json`:** a landing by any session can add an entry, and a dispatcher then starts a session on it. The rule that a session only proposes an entry is words in `CLAUDE.md`.
- **`ops/freeze.json`:** the hook and the proof guard it against a session's edit; an owner no longer does.
- **`ops/dispatch.py`, `ops/handover.py`, `ops/notes.py`:** what a dispatched session is told, what every session is shown at its start, and which notes count as gathered.
- **`suite/`:** the checks that say a fix holds (`suite/fix_check.py`, `suite/hotfix.py`, `suite/fix_brief.py`), and the threshold's reading. A fix session cannot change them (its scope), any other session can.
- **`proof/conftest.py` and `proof/`:** a test weakened or a setting added to the ignored list lands without a yes. `proof/` was never owned; `conftest.py` now joins it.
- **`targets/`, `recorder/`, `sentinel/`:** the three in front of the adapter (mode, spend, limit) are called from `targets/__init__.py`; the log and the alerts are written there. A change that drops a check in front lands on the proof alone.
- **`skills/`:** text agents load.
- A steered session of any person is enough for each of these; before, it had to be a session of the owner.

## Still exposed

- **Everything in "Possible attacks": a yes is asked for ten paths and the rest lands on the proof alone, including the queue file, the freeze file, `suite/`, `proof/conftest.py` and the code in front of the defence in `targets/`.** If one of them should keep an owner, it is one line in the table.
- One owner: every entry is Jessica's, so nothing a `jessica` session lands waits for a second person, as since t110. Her stand-in cannot approve.
- `REHEARSAL.md` still has the row "Folders handed over (`from_thursday` in `ops/team_owners.json`)", 5 minutes, and `PLAN.md` 4.8e still speaks of the hand-over: both are now untrue (see "For the shared files").
- `DESIGN.md` "Repo layout" and "Working together" still describe the split by person as what the code enforces.
- `CLAUDE.md` names the ten in a sentence no test holds to the file; `SETUP.md` likewise.

## Decisions

- **Confirmed by Jessica 2026-12-10 ("yes to the wording, ok to the choices"):** the wording for "Who and when" and the line on a dispatched gathering, landed here; and what was chosen in t197 (the gathering made by the dispatcher and not written in the queue file; before the queue's entries; the scope of seven files always; none in a freeze or while a shared file is held; two tries; what a dispatched gatherer may not do; 5 as a constant).
- Chosen by the session, for Jessica to confirm:
  - **`.claude/` stays owned.** A4 names `defence/`, `CLAUDE.md`, the team files, `pyproject.toml` and `uv.lock`. `.claude/settings.json` is what runs the hook on every laptop; without an owner one landing could switch the hook off for everyone. The other way: A4 to the letter, without it.
  - **"The team files" are the five `CLAUDE.md` has always meant:** the four `ops/team*.py` and the owners file. Not `ops/team_audit.py`, `ops/dispatch.py`, `ops/queue.json` or `ops/freeze.json`. The other way: a wider reading.
  - **`from_thursday` removed,** and the test changed to hold one table. With every entry hers there is nothing to hand over. The split by person is in the note of t67 and in Git.
  - **`AGENTS.md` dropped from the table:** no such file exists. If one is added it is unowned until a line says otherwise.
  - **`SETUP.md` claimed,** since the plan's line for 8.9 names it; its last column renamed "Where you work".
  - **The 8.8 wording landed in this task,** since both change `CLAUDE.md` and she had said yes to both.

## For the shared files

- **`PLAN.md`:** tick 8.9 (t199) and 8.8 (code t197, wording t199). 4.8e: the words "hand the folders over by replacing `owners` with `from_thursday`" are no longer true; there is no hand-over. "Where we are": the line on t110 ("the split by person is kept…") now reads: since t199 ten paths are owned, all by Jessica, and the rest lands on the proof alone.
- **`REHEARSAL.md`:** the row "Folders handed over (`from_thursday` in `ops/team_owners.json`)" is untrue: nothing is handed over. Proposed: remove the row, or make it "A teammate's landing outside the ten goes through with no yes; one inside waits for Jessica".
- **`DESIGN.md`:** A4 built as t199, with the decisions above; "Working together" ("Who owns what", "Until the teammates are set up…") and "Repo layout" say the table is the split by person: now ten paths, one owner. Under "Loops run by agents": 8.8 and 8.9 have landed, so the rules of `CLAUDE.md` they changed are in force.
- **`EXPOSURES.md`:** the four parts under the owners' section (after t110). The items of t110 and 4.8g that say "handing over again is one small task" are no longer true. For "Across everything", if Jessica wants an item: an owner's yes stands in front of ten paths only; the queue file, the freeze file, `suite/` and the code in front of the defence land on the proof alone.
- **`CLAUDE.md` "Commands":** the `ops.dispatch` line as the note of t197 gives it; nothing more from this task.
- **`FINDINGS.md`:** nothing.
