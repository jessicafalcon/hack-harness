# t321: the arena runbook names ops.dashboard as the visual home screen beside ops.view

## Built or measured

Task from Jessica ("yes" to naming `ops.dashboard` in the runbook); phase 11, "The bank". Edited `RUNBOOK.md`, "Your home screen" section: `ops.dashboard` is now the first entry (the visual wall on 127.0.0.1), `ops.view` is framed as the same facts as one text screen, and the sentinel line notes it is the notifier while the dashboard is for glancing. No code change.

Reproduce: `uv run pytest proof/test_sheets.py` (19 tests; the parametrized checks hold `RUNBOOK.md` to naming only commands and files that exist — `ops.dashboard` exists since t319).

## Result

The runbook's home-screen section names all three: the dashboard (glance), `ops.view` (text), the sentinel (notify). The sheet proof passes, confirming every command and file the runbook now names exists and it carries no key.

## Does not show

A prose edit; it changes what the operator is told to open, not any behaviour. It does not test that the dashboard looks right, only that the command it names resolves.

## Possible attacks

None new; a runbook is read by our own operator. The proof catches the one failure mode that matters (naming a command or file that does not exist).

## Still exposed

The runbook still has one pending update for after Friday's live wiring (moving items from "wired Friday" to "live"), unchanged by this task.

## Decisions

- **The dashboard listed first, the sentinel still the notifier.** Decided by the session, may reverse: the dashboard is for glancing and the sentinel is what pages, so the runbook says so to avoid the dashboard being mistaken for an alerting path.

## For the shared files

- Nothing new beyond what t319's note already lists for a gathering (the `CLAUDE.md` Commands line for `ops.dashboard`, an `EXPOSURES.md` section, and the `PLAN.md` line). This task only made the runbook name the command, which its proof now guards.
