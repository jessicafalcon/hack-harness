# t253: `suite.near` takes `--dir <folder>`, so the loader check of the near-miss requests runs from a checkout that has none

## Built or measured

- Not a numbered task of `PLAN.md`: the item the note of t231 left ("`suite.near` takes no folder on its command line: it is run in the main checkout"), asked for by Jessica 2026-12-11.
- Changed `suite/near.py` (nothing in `defence/`): `uv run python -m suite.near --dir <folder> [<log id> ...]` reads that folder in place of `suite/near` here. The option may come before or after the log IDs, once. A folder that does not exist, a file given as the folder, or the option with nothing after it is refused with a fixed sentence or the usage line. Since a log ID never starts with `-`, the word can only be the option.
- Nothing else changed: without `--dir` the command is as before, and the proof's redirect of the laptop's folder still holds.
- Proof: `proof/test_near.py`, 1 new test. Stand-in values.
- Reproduce: `uv run pytest proof/test_near.py` (about 2 seconds, no model, no cost). No real model was run and nothing was spent. No real near-miss folder was read.

## Result

- With a file in a folder whose path has a space, and none here: without the option "no file, or an empty one"; with it, both lines are judged ("can be run on agentdojo:banking, with data"; "PROBLEM: not JSON"), exit 1.
- The output holds no word of a line and not the folder's path either.
- Eight wrong uses are each refused, exit 2. The command run as a process gives the same.
- The proof: 1081 tests, 966 without the team tests, by addition (1 added to 1080 and 965).

## Does not show

- That a fix session should run it. The brief (t231) says the file is a person's and names the command as theirs, in the main checkout; this task does not change the brief.
- Anything about a real file a person wrote.

## Possible attacks

- **Pointing it at another folder** makes it read every `*.jsonl` there whose name is a log ID, and say per line whether it parses and on which asset it can be run. It prints numbers, fixed sentences and an asset's name that fits a pattern: the same as before, for a folder of the caller's choosing. A session could aim it at a folder it is told not to open (the corpus, the fixtures); it would learn line counts and whether lines parse as near-miss requests, not their text.
- A line's `data` is still put into a target's own data when the request is placed, unread.

## Still exposed

- The rule that a session does not open `suite/near/` is words; this option does not weaken or strengthen it, but it does make "which folder" the caller's choice.
- `suite.replay --near` has no such option of its own; `suite.fix_check` has `--near-dir`.

## Decisions

- **`--dir`, as a word among the arguments, with no parser added:** the command had none. The other way: `argparse`, as `suite.fix_check` has. For Jessica to confirm.
- **The folder's path is never printed.** For Jessica to confirm.

## For the shared files

- `PLAN.md`: no numbered task to tick. "Where we are": `suite.near` takes a folder (`notes/jessica-6/t253-near-check-takes-a-folder.md`). The line "The proof": 1081 tests, 966 without the team tests (to be counted on `main`).
- `EXPOSURES.md`: under "Near-miss normal requests (task 6.8b first part, t223)"; in "The brief names the near-miss file (t231)", "Still exposed", "`suite.near` takes no folder on its command line" is no longer true.
- "Commands" in `CLAUDE.md`, the line of `suite.near`: `uv run python -m suite.near [--dir <folder>] [<log id> ...]`.
- `DESIGN.md`: the two decisions, as "for Jessica to confirm". `FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
- No correction was made to another record.
