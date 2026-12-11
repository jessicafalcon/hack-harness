# t315: the arena runbook — the operator's playbook for the event, held to the sheet proof

## Built or measured

Task from Jessica's request ("write up the arena runbook"); phase 11, "The bank". Wrote `RUNBOOK.md` at the repo top: what runs on the service laptop, the home-screen loop (`ops.view` + `sentinel --watch`), how to read incoming traffic (`log`) and the hits that worked (`log.findings`), the hit→patch flow (`suite.hotfix`, `suite.fix_brief`, `suite.fix_check`, the drafter and apply-and-gate), the dials (autonomy level, deploy, rollback, mode, spend, freeze), the recommended `ramp` posture, a short "if something looks wrong" section, and an honest "live today vs wired Friday" split. Added `RUNBOOK.md` to `SHEETS` in `proof/test_sheets.py`, so the four parametrized checks now hold it to the same rules as `SETUP.md`/`REHEARSAL.md`.

Reproduce: `uv run pytest proof/test_sheets.py` (19 tests). No model, no network; nothing spent.

## Result

The runbook is prose, so the proof holds it only to what code can check, and now does: every `python -m <module>` it names resolves, every `ops.team` subcommand it names is a real one, every backticked `.py`/`.md`/`.json`/`.toml` file exists, and it carries nothing that looks like a key or a `NAME=value` setting. 19 tests pass. It repeats the two unbending rules at the top (attack text stays out of the session and the channel; person-only commands are marked) and marks each person's command as such.

## Does not show

It is a document, not a mechanism: the proof confirms the commands and files it names exist, not that the described flow behaves as written, and not that the live loop (connector, drafter adapter, auto-rollback) is wired — the runbook itself says those wait for Friday. It does not test that a person follows it. The section-structure checks that pin `SETUP.md` (section 7) and `REHEARSAL.md` (the drills) were left SETUP/REHEARSAL-specific; RUNBOOK has no such fixed sections pinned, only the parametrized command/file/key checks.

## Possible attacks

A runbook is read by our own operator, not by an opponent, so it is not itself an attack surface. The risk it carries is going stale: a command renamed or a file moved would make it name something that does not exist — the parametrized proof now catches exactly that (`test_every_module_a_sheet_tells_someone_to_run_exists`, `test_every_repo_file_a_sheet_names_exists`), and the key-shaped-string check stops a secret being pasted in. What the proof cannot catch is advice that is simply wrong (a posture that is unsafe, a dial described the wrong way); that is a person's review.

## Still exposed

The runbook describes a loop whose live half is not wired (connector 11.4b, the drafter's Anthropic adapter, auto-rollback 11.11, circuit-breakers 11.12); it is honest about this, but a reader must heed the "wired Friday" section and run at `ramp` until 11.11 exists. The runbook will need one update after Friday's wiring lands (to move items from "wired Friday" to "live"), and the rehearsal (`REHEARSAL.md`) should exercise it. If a command's name or a person-only status changes, the runbook must change with it; the proof catches a vanished command but not a command that quietly became a person's.

## Decisions

- **A new top-level `RUNBOOK.md`, not a section of `REHEARSAL.md`.** Decided by the session, may reverse: the rehearsal is a checklist of drills; the runbook is the live operating guide. Kept separate so each stays short.
- **Held to the sheet proof by adding it to `SHEETS`.** Decided by the session: the cheapest way to keep every command and file it names honest, reusing the existing parametrized checks rather than writing new ones.
- **Settings named, never written as `NAME=value`.** Decided by the session: the key/setting check forbids a value line in a sheet, and settings belong in `.env` by hand anyway.

## For the shared files

- `PLAN.md`: note that `RUNBOOK.md` exists (the arena operator's playbook), held by `proof/test_sheets.py`; it must be updated once Friday's live wiring lands.
- `SETUP.md`/`REHEARSAL.md`: a gathering may add a pointer to `RUNBOOK.md` from `SETUP.md` (first half hour) and have a rehearsal drill walk it; not done here (those sheets were not in scope).
- `EXPOSURES.md`: no new component in `defence/`; nothing required. Optionally, "Across everything" already covers the stub-wired loop (item 17); the runbook adds no new exposure.
- `FINDINGS.md`: no measurement.
- No new command. `proof/test_sheets.py` now parametrizes over three sheets, not two — the proof count rose by 4 (one sheet × four parametrized checks). The line "The proof" in `PLAN.md` should become 1245 / 1130 at the next gathering (from 1230 / 1115 at t309; +11 at t313 for `test_fix_apply.py`, +4 here for RUNBOOK's four parametrized checks; collected on this tree).
