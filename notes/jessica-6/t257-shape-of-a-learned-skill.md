# t257: the shape of a learned skill is written as rules in `ops/skills.py`, and the proof fails on a file under `skills/learned/` that is not that shape; no skill is written yet

## Built or measured

- Task 5.6a of `PLAN.md` (first part of 5.6, from the review of 2026-12-09).
- New `ops/skills.py` (nothing in `defence/`): `problems(path)` says what is wrong with one file under `skills/learned/`, as fixed sentences; `checkable(command)` says whether a "done when" command is one a command can check; `uv run python -m ops.skills` lists the files that are not a skill. It reads files and changes nothing; it runs no command and no model.
- The shape, which a gathering carries into `DESIGN.md` "Skill bank" (the text is under "For the shared files"):
  - the file is `skills/learned/<name>.md`, lower case with `-`, at most 60 characters, no folder under it, at most 150 lines and 8000 characters;
  - the first line is `# <name>: <one sentence>`, with the file's name;
  - exactly four `## ` headings, in order: **Makes** (one artifact, named once in backticks), **Call it when** (2 to 8 lines starting `- `, each a phrase of 3 to 80 characters), **Steps**, **Done when** (1 to 6 lines starting `- `, each with exactly one command in backticks). Nothing comes after "Done when";
  - a "done when" command is `uv run pytest ...`, `uv run python -m <module> ...` or `uv run python <file> ...`, with the test file, module or file in the repository; no pipe, redirect or second command; no `--spend-limit`; not a command a person runs in their own terminal; no place a session never opens, no `.jsonl`, `.env` or `state/`;
  - nothing that looks like a key or a webhook address (the pattern of `ops/notes.py`).
- Proof: new `proof/test_skills.py`, 36 tests, with stand-in skills in a throwaway folder. One of them is the gate: every file under `skills/learned/` in the repository is a skill.
- Reproduce: `uv run pytest proof/test_skills.py` (under a second, no model, no cost). No real model was run and nothing was spent.

## Result

- A skill of the shape has nothing wrong. 31 ways of not being one are each named by a fixed sentence: a wrong name or first line, a heading missing, renamed, out of order or added after "Done when", two artifacts or none, too few or too many phrases, a "done when" line with no command or two, a test file or module that is not there, a pipe, a spend limit, six commands of a person's, a closed place, a key, too long.
- The read-only forms of a person's command may check (`ops.team status`, `ops.deploy drill`, `ops.deploy` alone, `attacks.budget` alone); `land`, `open`, `halt`, `rollback`, `--test-alert`, `python -c`, `bash` and a second command after `;` may not.
- `uv run python -m ops.skills` in the task folder: "0 file(s) under skills/learned/, 0 that are not a skill". The folder does not exist yet, so the gate holds nothing today.
- The proof: 1117 tests, 1002 without the team tests, counted in the task folder (36 added to 1081 and 966).

## Does not show

- That a skill of this shape is true, useful or asset-agnostic. The rules look at form. Whether the steps are right, whether it holds a fact about one target, and whether it was drafted from the findings alone are the review's.
- That the "done when" commands pass, or that they check what the skill made. Nothing runs them.
- That agents load a skill only after review. Nothing loads one yet: the writer session, the review step and the with-and-without measurement are the rest of 5.6.
- That the list of a person's commands is complete. It is a second copy of what `CLAUDE.md` says, written by hand, and catches the plain cases.

## Possible attacks

- **A skill is instructions.** A file that passes every rule can still tell a session to do something it should not, in "Steps", in words. The shape limits length and what the checks may be, not what the steps say. The review before landing is the control, and `skills/` is on no owner's list, so today such a file lands on the proof alone.
- **A "done when" command that does more than check.** A module in the repository can be named with arguments this list does not know (a new person's command added after today; a script under `suite/` that spends without `--spend-limit`). The rule that the module must exist in the repository does not say it is harmless.
- **Attack text in a skill.** The rules look for a key, not for attack text; a skill-writer that was given a payload could carry it into "Steps". The design gives the writer the findings only.
- **The phrases that call it** could be written to match everything, so the skill is loaded for every task. Eight phrases of 80 characters at most narrows that; it does not stop it.

## Still exposed

- `skills/learned/` has no owner in `ops/team_owners.json`: the design says the Defence lead reviews each skill through the landing gate, and nothing holds a landing there for her yes. That is the owners file, which is hers.
- Whether a freeze lets a skill land is not decided; I did not look at or change the freeze.
- The rest of 5.6: the writer session, the review step, the measurement.
- The list of a person's commands in `ops/skills.py` drifts from `CLAUDE.md` when a command is added.

## Decisions

- **The rules live in `ops/skills.py`, as a note's live in `ops/notes.py`,** and the shape is four headings: Makes, Call it when, Steps, Done when. For Jessica to confirm.
- **A skill is plain markdown with these headings, not a file with a front-matter block** as Claude Code's own skills have: these are read by our sessions through our own hand-over, and one format beside the notes is less to hold. The other way is the front-matter form, if they are to be loaded by the editor's skill mechanism. For Jessica to confirm.
- **The numbers** (2 to 8 phrases, 1 to 6 checks, 150 lines, 8000 characters) are mine and easy to change. For Jessica to confirm.
- **A check may be the read-only form of a person's command** (`ops.team status`, `ops.deploy drill`). The other way: none of those modules at all. For Jessica to confirm.
- **No skill written and no folder made:** the first skill is the writer's, after the review step exists. For Jessica to confirm.
- **For Jessica, not chosen here:** whether `skills/` gets an owner, so a skill waits for her yes at landing as the design says.

## For the shared files

- `PLAN.md`: tick 5.6a; 5.6 stays open. "Where we are": the shape of a skill is held by the proof, no skill exists (`notes/jessica-6/t257-shape-of-a-learned-skill.md`). The line "The proof": 1117 tests, 1002 without the team tests (to be counted on `main`).
- `DESIGN.md`, "Skill bank", a new item after "Content": "**Shape (task 5.6a, t257; for Jessica to confirm):** a skill is `skills/learned/<name>.md`, at most 150 lines. Its first line is `# <name>: <one sentence>`. It has four parts, in order: *Makes* names the one artifact it produces, once, in backticks; *Call it when* lists 2 to 8 short phrases that should call it; *Steps*; *Done when* ends it, with 1 to 6 lines that each hold one command a session may run and that spends nothing (`uv run pytest ...` or `uv run python ...` on a file in the repository, never a person's command). The rules are `ops/skills.py`, and the proof fails on a file there that does not follow them. The rules look at form; whether a skill is true and asset-agnostic is the review's." And the decisions above, as marked.
- `EXPOSURES.md`: a new section, "The shape of a learned skill (task 5.6a, t257)", with the four parts above. For "Across everything", if Jessica wants it: a learned skill is instructions, and `skills/` has no owner.
- "Commands" in `CLAUDE.md`, a new line: "`uv run python -m ops.skills`: which files under `skills/learned/` are not a skill of the shape in `ops/skills.py`, by file name and fixed sentences (under a second, no model, no cost; changes nothing; fine from a session). Exit 1 if one is not."
- `FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
- A new task I think is needed, scope `ops/skills.py proof/test_skills.py`: hold the list of a person's commands against the "Commands" section of `CLAUDE.md` by a test, as `proof/test_sheets.py` does for the sheets.
- No correction was made to another record.
