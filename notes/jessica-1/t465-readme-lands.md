# t465: the rewritten README lands; t463 landed its note without it, and that note's first line is put right here

## Built or measured

Not a task of `PLAN.md`: the second half of what Jessica asked for on 2026-12-14 (`notes/jessica-1/t463-readme-for-a-public-repo.md`).

- `README.md` is rewritten for a reader outside the team: what the repository is, what each part does, how to run the proof and four model-free commands, and what to keep in mind. To check it: `uv run pytest`, and read the file.
- The four commands under "A few things to try" were taken from "Commands" in `CLAUDE.md`. No model was run and nothing was spent.

## Result

- The README is on `main` with this landing.
- **A correction to a landed note.** t463's note says under "Built or measured" that `README.md` is rewritten. At t463's landing that was not true: the file was refused by the editor and only the note landed. It is true from this landing on. The note itself is left as written, since its statement holds once t465 is on `main`; this line is the record of the gap.

## Does not show

- That each command the README names works on a fresh clone without the team's setup: only the proof was run.
- Anything about the scan for keys; that is t463's.

## Possible attacks

- Nothing beyond what t463's note says about a public repository: the README points a reader to `EXPOSURES.md`, where the defence's gaps are listed.

## Still exposed

- What t463's note lists: the organisers' email and a teammate's address in the history, the other teams' hosts and the IBANs on `main`, and no licence file. The visibility was not changed by this task.

## Decisions

- The README describes the event in the past tense and gives no result of the competition: for Jessica to confirm.

## For the shared files

- Nothing more than t463's note asks for; a gatherer may carry both notes as one item.
