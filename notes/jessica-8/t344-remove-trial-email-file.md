# t344: removed `email20h31.txt`, a trial file that reached `main` by a direct push

## Built or measured

- **Task in `PLAN.md`:** none; Jessica asked for the file to be removed (2026-12-12).
- **What happened:** commit `bca999e` ("Add hackathon logistics email", by gpolytechnique, 10:08) was pushed to `main` directly and added 92 lines to `email20h31.txt`. The file had been added empty by an earlier commit (`fd5c8c8`). The team command refused every `open` and `land` until Jessica ran `resync`, which recorded the commit.
- **Changed:** `email20h31.txt` is deleted. No code and no test changed.
- **Reproduce:** `git log --oneline -- email20h31.txt` shows the three commits; `uv run python -m ops.team status` shows "1 commit(s) reached the line outside the rules and were recorded by a person".

## Result

- The file is no longer on `main`. Nothing in the repo referred to it (searched the Python, Markdown and JSON files).
- The proof is unchanged by this task.

## Does not show

- That the text is gone from GitHub. Commit `bca999e` and its content stay in the history; only a rewrite of `main` would remove them, which the team rules do not allow a session to do.
- Why the direct push was possible. The hook on each laptop refuses a push from a session; a person's own push is not stopped by it.

## Possible attacks

- Nothing new. A direct push to `main` stops every claim and landing for the whole team until `resync` is run, so on the day one push by a teammate can hold up a fix.

## Still exposed

- The content of the email remains readable in the history of the GitHub repository to anyone with access to it. Jessica was told and chose removal of the file only.
- A teammate can still push to `main` directly. Branch protection on GitHub would stop it; that is a setting of the repository and Jessica's to change.
- The first `resync` Jessica ran was not recorded (the ledger still refused afterwards); the second was. The command's last line is the only sign.

## Decisions

- Remove the file entirely rather than put it back to empty: confirmed by Jessica, 2026-12-12 ("you can remove it"; told of the choice and did not object).

## For the shared files

- `PLAN.md`, "Where we are": one line that a direct push (`bca999e`) was recorded by `resync` on 2026-12-12 and its file removed by t344.
- `EXPOSURES.md`, "Across everything" or the team-rules section: a direct push by a person still stops the team until `resync`; branch protection is not set.
- `SETUP.md`: nothing made untrue. A line worth adding for teammates, for Jessica to decide: "do not push to `main`; use the team command".
- `CLAUDE.md` "Commands", `REHEARSAL.md`: nothing made untrue.
