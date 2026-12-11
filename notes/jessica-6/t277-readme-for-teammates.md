# t277: a `README.md` for teammates: what the harness is, what to install, how the pieces fit, how work lands, and where the project is at on 2026-12-11

## Built or measured

- Not a numbered task of `PLAN.md`: asked for by Jessica 2026-12-11 ("create a readme so my teammates know how the infra works, what they need installed, where the project is at").
- New `README.md` at the top of the repo, 118 lines: start here (three steps), what to install, how it works (the defended system, the log, the suite, live operations, the hotfix loop, the attack side), how work gets done, five rules, where the project is at, where to read more. It sends the reader to `SETUP.md` for the first half hour and does not repeat it.
- No code and no test; nothing in `defence/`. Reproduce: read the file. No real model, nothing spent.

## Result

- The file exists and lands with the proof unchanged: 1123 tests, 1008 without the team tests.
- Every command it names is one of "Commands" in `CLAUDE.md` or of `SETUP.md`.

## Does not show

- That a teammate can follow it: nobody but the session has read it.
- That it stays true: no test holds `README.md` to what exists, as `proof/test_sheets.py` does for `SETUP.md` and `REHEARSAL.md`. Its section "Where the project is at" is dated and will run behind.

## Possible attacks

- A page people trust and no test checks: a wrong command or rule written into it would be followed. It is owned by nobody and lands on the proof alone.
- It says in plain words how the defence is laid out and what is not built; the repo is private, and the page adds nothing the other records do not hold.

## Still exposed

- `SETUP.md`, section 2, says the proof is "about 700 tests" and "about a minute"; it is over 1,100 and about 95 seconds. `SETUP.md` still has lines marked for Jessica to fill in (who invites, which keys, who runs the dispatcher, who may take over).
- `DESIGN.md`'s table of folders names `AGENTS.md`, `handoffs/` and `skills/learned/`, which do not exist; the README does not name them.

## Decisions

- **Short, and pointing at `SETUP.md` and the records, not copying them.** For Jessica to confirm.
- **Not held by a test.** The other way: add `README.md` to the sheets `proof/test_sheets.py` checks (scope `proof/test_sheets.py`), so a command it names must exist. For Jessica to confirm; I would do it.
- **It names Jessica's laptop as the one that runs the service, the sentinel and the log, and the three decisions for the day,** as `DESIGN.md` has them since t267 and t271.

## For the shared files

- `PLAN.md`, "Where we are": there is a `README.md` for teammates (`notes/jessica-6/t277-readme-for-teammates.md`). The line "The proof" is unchanged.
- `SETUP.md`, section 2: "about 700 tests … about a minute" should say over 1,100 tests and about 95 seconds, or point at the line "The proof" in `PLAN.md`.
- `DESIGN.md`, the table of folders: a row for `README.md` (what the harness is and where to start; owned by nobody).
- `EXPOSURES.md`: under "The setup sheet and the rehearsal checklist", the four parts above.
- `FINDINGS.md`, `REHEARSAL.md`, "Commands": nothing.
- No correction was made to another record.
