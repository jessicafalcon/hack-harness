# t209: `land` refuses a change to `CLAUDE.md` above its "Commands" heading when the session's name is a dispatcher's slot (a number from 11 up); a session a person started lands a rule as before.

## Built or measured

No task of its own in `PLAN.md`: the check proposed in the note of 8.8 (t197), asked for by Jessica on 2026-12-10. No model, nothing spent.

- **`ops/team_cli.py`:** `check_rules`, called by `land` on every try, before the ledger is asked and before the proof runs. When the change holds `CLAUDE.md` and the owner's name ends in a number from 11 up (`dispatched`), the file as it is on `main` and as the work leaves it are each cut at the first line that is exactly `## Commands` (`rules_part`). The landing is refused unless both have that line and everything up to it is the same. Removing the file, adding it, or renaming the heading is refused.
- **Opened first as t207 and released:** the first landing was refused by the proof, because a slow team test imported `ops/dispatch.py`, which does not bring the whole proof back when it changes. That one assertion moved to `proof/test_dispatch.py`, which needed a wider scope, so the task has a new number.
- **`proof/test_dispatch.py`:** 1 new test: the number in `ops/team_cli.py` is the dispatcher's first slot, and every slot's name is one the check knows.
- **`proof/test_team_cli.py`:** 3 new tests in throwaway repositories: a dispatched session lands a change under the heading and is refused five kinds of change above it; a person's session (`jessica-3`) changes a rule as before, and a dispatched one (`sofia-14`) lands elsewhere as before; the names, the cut, and that the real `CLAUDE.md` has the heading as its last section.

Reproduce: `uv run pytest proof/test_team_cli.py` (about 35 seconds), then `uv run pytest`.

## Result

- As `jessica-11`: a change to a test count and a new line under "Commands", with `PLAN.md` beside it, landed. A changed rule, a heading with a space after it, a second "## Commands" put near the top, the heading renamed, and the file removed were each refused in fixed words, and `main` kept the file as it was.
- As `jessica-3`: a changed rule landed.
- The real `CLAUDE.md` has `## Commands` on a line of its own, as its last section.
- It holds for every dispatched session, not only a gathering: a task from the queue may not change the rules either (`CLAUDE.md`, "A task from the queue").

## Does not show

- That a dispatched gathering now does no harm. The check holds one file above one heading. A gatherer can still write anything under "Commands" (text every session reads), in `SETUP.md` and `REHEARSAL.md`, and in the four shared files, which sessions read first.
- That the name says who started a session. The name is what the session was opened as: a person can open `jessica-11`, and the dispatcher's sessions could be told another name.
- Anything about a second laptop with older code: the check is in the command each laptop runs.

## Possible attacks

- **Under "Commands".** A line there can say a person-only command is fine from a session, or name a command that does not exist. The check lets it through. `proof/test_sheets.py` holds `SETUP.md` and `REHEARSAL.md` to commands that exist, not `CLAUDE.md`.
- **Round the command.** The check is in `ops/team_cli.py`, on the lander's laptop. A session that called `team_git.land` itself, or ran `land` from a checkout with older code, is not checked; the ledger has no such rule. The hook refuses a push and a commit in the main checkout, not a call into `ops/team_git.py`.
- **Another name.** A session that opens a task under a number below 11 is a person's session as far as this check knows. A dispatched session is told not to run `open`; nothing stops it.
- **The other files that steer sessions:** `.claude/` is owned; `skills/`, `ops/handover.py` (what every session is shown at its start) and the shared files are not held by this check.
- **Moving the heading's content.** A new `## ` section added below "Commands" is under the heading and lands. A session reading the file would take it as a section of rules. The test of the real file fails if one is there, so the proof stops it; the check alone would not.

## Still exposed

- **The check is on the lander's laptop and by name: it stops a gatherer that follows the command, not one that goes round it. The ledger (`ops/team.py`) has no rule for it.**
- **Everything under "Commands" is open to a dispatched session,** and so are the four shared files and the two sheets.
- An owner's yes: every dispatched session today is `jessica-N`, and `CLAUDE.md` is Jessica's, so no approval is asked. For another person's dispatcher the approval would stand in front as well.
- `CLAUDE.md`, "A gathering task", says a dispatched gathering changes "Commands" only; it does not yet say that `land` refuses otherwise (a line for a gathering, below).

## Decisions

Chosen by the session, for Jessica to confirm:

- **By the session's name (a number from 11 up),** not by the task's scope being the gathering's seven files. A name is on the marker `land` already reads; a scope can be anything. It also covers a queue task. The other way: only tasks whose scope is exactly the gathering's.
- **In `ops/team_cli.py`,** not in the ledger's rules (`ops/team.py`, `ops/team_git.py`), which know paths and not what a file holds. The other way: a ledger rule, with the model of `suite/team_count.py` changed.
- **The heading must be a line that is exactly `## Commands`, and the first such line is the cut.** A second one higher up moves the cut and is refused as a change above it.
- **Refused, not sent for approval.** The other way: publish it and wait for Jessica's yes, as an owned path does.
- **`DISPATCHED_FROM = 11` is written in `ops/team_cli.py`,** with a test in `proof/test_dispatch.py` that it equals `dispatch.FIRST_SLOT`: `ops/dispatch.py` imports `ops/team_cli.py`, so the other direction would be a circle.
- **A refusal here counts as a refused landing,** like any other: twice for the same reason and the watchdog calls a person.

## For the shared files

- **`PLAN.md`:** nothing to tick. "Where we are": since t209 `land` refuses a dispatched session's change to `CLAUDE.md` above "Commands"; by name and on the lander's laptop (`notes/jessica-3/t209-rules-held-from-dispatched-sessions.md`).
- **`EXPOSURES.md`:** the four parts, after "A gathering the dispatcher starts by itself (task 8.8, t197)"; the item there, "a dispatched gathering can change `CLAUDE.md` outside 'Commands' and nothing in code stops it", is now: the command refuses it, by name, on the lander's laptop.
- **`DESIGN.md`:** the decisions above, under "A gathering that starts by itself".
- **`CLAUDE.md`, "Commands":** the test counts (4 more: 987, and 875 without the team tests, since three of the new ones are team tests). And, to the `ops.team status` line: "`land` refuses a change to this file above \"Commands\" from a session whose number is 11 or above."
- **`FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`:** nothing.
- **A task that may be needed, not started:** hold `CLAUDE.md` "Commands" to commands that exist, as `proof/test_sheets.py` holds the two sheets (scope `proof/test_sheets.py notes/<session>/`).
