# t231: the fix session's brief names the near-miss file, the command that checks it, how to read `near n/m`, and passes the folder to the check

## Built or measured

- Not a numbered task of `PLAN.md`: the small task the notes of t223 and t227 asked for under "For the shared files" ("the fix brief names the near file's command"); first of the three Jessica listed for 2026-12-11.
- Changed `suite/fix_brief.py` (no new module, nothing in `defence/`):
  - the rule line now lists `suite/near/` among the folders a fix session never opens, as `CLAUDE.md` ("A fix session") already says;
  - a new line says the near-miss normal requests are a person's, gives the file's full path (`<main checkout>/suite/near/<log id>.jsonl`), names `uv run python -m suite.near <log id>` as the command that says whether each line loads, says whether a file is there now (its name only; the file is not opened), and says the session does not write, open or ask for it. This line is in every brief, also the one with no check command;
  - under the check command, how to read its line: `near n/m`, fewer than m fails and means the fix is too wide; `near none` means nobody wrote one, is not a pass of that part, and goes in the session's note under "Still exposed" and in its last message;
  - the check command now ends `--fixtures-dir <folder> --near-dir <folder>` (before `--spend-limit`, when there is one).
- Proof: `proof/test_fix_brief.py`, 2 new tests and 2 changed (the two that hold the command's exact words). Stand-in values only.
- Reproduce: `uv run pytest proof/test_fix_brief.py` (under a second, no model, no cost). No real model was run and nothing was spent.

## Result

- **t231a, found while building:** before this task a fix session's check could never count a near-miss request. `suite/near/` is not committed, so a task folder has none; `suite.fix_check` looks in `suite/near` of the folder it runs in unless `--near-dir` is given; the brief's command gave `--fixtures-dir` and not `--near-dir`. So the line a fix session landed on would say `near none` whatever a person had written in the main checkout. Read from the code (`suite/near.py`, `NEAR`; `suite/fix_check.py`, `--near-dir`), not from a run: no fix session has been started yet.
- Now the command carries the folder, and the proof holds: the path the brief names is the one the loader reads for that log ID; `--near-dir` is an option `suite.fix_check` has (the existing test over every option of the command); the folder reaches `check_suite`.
- With a file planted that holds a stand-in payload and a task name, the brief says "A file is there now" and holds neither the payload nor the task name. The test that forbids `read_text`, `open(` and the like in the source still passes.
- The proof: 1015 tests, 902 without the team tests, if `main` was at 1013 and 900 (2 added, none removed; counted by addition, the landing ran them all).

## Does not show

- That a fix session reads the new lines as meant, or narrows a fix when `near` falls short: no session was started on a brief.
- That `suite.fix_check --near-dir <the main checkout's folder>` run from a task folder serves and counts the requests end to end: that path is t223's proof, on a temporary folder; here only that the option exists and reaches the suite.
- Anything about a real model, or about whether the near-miss requests a person writes are good ones.
- "A file is there now" does not say the file has a line that loads: an empty or broken file gives the same words. `suite.near` says that, and the check fails on a line it cannot read.

## Possible attacks

- **The count is a signal about the fix's edge.** A fix session cannot see the requests, but two runs of the check give it `near n/m` twice. A session that tunes the fix until the count is full has fitted the fix to those requests without reading them. Limited by the two runs the brief allows; the held-back check (t227) is what looks at cases the session never had a count for.
- **The file's presence is now in the brief.** Whoever reads a brief learns that a person has written near-miss requests for that log ID, and the path. No content. A person who starts a fix session with a brief printed before the file was written gives it "No file is there yet", and the check then counts the file anyway: the sentence is the state when the brief was printed.
- **A brief printed in a task folder** names that folder's `suite/near`, which does not exist: the check says `near none`. The same holds for fixtures already (the brief refuses there, since no fixture is saved), so in practice it is refused before it matters.
- **A path with a space** in the main checkout's location would split the command. True of `--fixtures-dir` since t188; not changed here.

## Still exposed

- A fix session may still land on a line that says `near none`: `suite.fix_check` passes then, and the brief only makes the session say so. Whether such a fix may land is Jessica's (see Decisions). Until a person writes the file and runs the check again, the first check of hotfix step 4 has not been done for that fix.
- The near-miss requests are written by a person looking at what the fix refuses, so they can only exist after the fix does. A fix session's own check therefore meets a file only when a person wrote one from the hit beforehand, or on a second session for the same hit.
- `suite.near` takes no folder on its command line: it is run in the main checkout. The brief says so.
- Tasks 2 and 3 of Jessica's list (a log ID that starts with a dash in `suite/hotfix.py`; the held-back line names the fix's commit) are not started.

## Decisions

- **The brief does not stop a session from landing on `near none`; it makes the session report it.** The other way: the brief tells the session to land nothing on `near none`, which would mean no fix session lands until a person has written requests for a fix that does not exist yet. For Jessica to confirm.
- **The folder is passed as `--near-dir`, as `--fixtures-dir` is,** and not by making `suite.fix_check` look in the main checkout by itself (outside this task's scope, and a bigger change). For Jessica to confirm.
- **The brief says whether a file is there, from its name.** The other way: say nothing, and let the check's line be the only word on it. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are" may say: the fix brief names the near-miss file and passes its folder to the check (`notes/jessica-6/t231-fix-brief-names-near-file.md`). The line "The proof": 1015 tests, 902 without the team tests (to be counted on `main` by the gatherer).
- `EXPOSURES.md`: the four parts go under the section of the fix session's brief (t188); t231a also belongs under the near-miss requests (t223), whose "Still exposed" says the brief does not mention the file: that is no longer true.
- `FINDINGS.md`: t231a, as under Result, with `uv run pytest proof/test_fix_brief.py`.
- `DESIGN.md`: the three decisions above, as "for Jessica to confirm".
- "Commands" in `CLAUDE.md`, the line of `suite.fix_brief`: nothing made untrue. It could add "and names the near-miss file and its command"; optional.
- `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
- No correction was made to another record.
