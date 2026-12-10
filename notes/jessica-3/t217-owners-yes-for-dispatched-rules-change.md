# t217: a dispatched session's change to `CLAUDE.md` now waits for the yes of the file's owner even when the session is the owner's own, and the dispatcher keeps such a task open; since the test counts are in that file, most dispatched gatherings will wait for Jessica.

## Built or measured

No task of its own in `PLAN.md`: the reader before the landing, asked for by Jessica on 2026-12-10 after t213 showed that a plain sentence under "Commands" passes the proof and `land`. No model, nothing spent, no session started.

- **`ops/team.py` (the ledger's rules):** `approvers_needed` asks the owner of `CLAUDE.md` also when the landing session is that owner's own and its name is a dispatcher's slot (`dispatched`: a number from 11 up). `approve` accepts a person's yes to their own dispatched session's task; for any other session of theirs it refuses as before. `RULES`, `DISPATCHED_FROM` and `dispatched` moved here from `ops/team_cli.py`, which keeps the names.
- **`ops/team_cli.py`:** no new behaviour: `land` already proves, publishes the work as `review/<task>` and says which command the owner runs. The check of t209 stays in front: a change above "Commands" is refused and never published.
- **`ops/dispatch.py`:** a session that ended with its work published for an owner is not a failed try. Nothing is put aside, the task stays open, and the dispatcher says once which two commands a person runs: `approve`, then `land` in the session's folder. The slot is left alone while its name holds the task.
- **Proof:** one test in each of `proof/test_team.py`, `proof/test_team_cli.py` and `proof/test_dispatch.py`.

Reproduce: `uv run pytest proof/test_team.py proof/test_team_cli.py proof/test_dispatch.py` (about a minute), then `uv run pytest`; `uv run python -m ops.team_audit` for the real ledger.

## Result

- In the rules: as `jessica-11`, a change that holds `CLAUDE.md` waits for `jessica`; her yes to exactly that change lets it land; the work changed after the yes waits again. As `jessica-3` nothing is asked. A dispatched session that changes `defence/` and not `CLAUDE.md` is asked nothing, so a fix session lands its fix as decided (A11). A dispatched gathering that leaves `CLAUDE.md` alone lands by itself.
- In the command, in a throwaway repository with an owner: a line added under "Commands" by `jessica-11` was published and not landed; after `approve` by `jessica` the same `land` landed it.
- In the dispatcher: the session ended waiting; one line was said, with both commands; no try was counted, nothing was stashed or released; two more rounds said nothing; after the yes, `land` run in the folder landed it and the slot was free.
- The real ledger's whole history still follows the rules as changed (`ops.team_audit`: "Every step followed the rules"): no dispatched session has ever landed a change to `CLAUDE.md`.
- The model of every order of events (`proof/test_team.py`) passes unchanged; its sessions have no numbers from 11 up, so it does not exercise the new case. `suite/team_count.py` (4.5 minutes) was not run.

## Does not show

- That Jessica reads what she approves. `approve` shows the files and how to read the change, and records the word yes.
- That this is used: no dispatched gathering has run.
- Anything for the other files a dispatched gathering changes. The four shared files, `SETUP.md` and `REHEARSAL.md` still land with nobody reading first.
- That the name says who started a session, as in t209.

## Possible attacks

- **Approval by habit.** The test counts in the first lines of "Commands" change with almost every task, so almost every gathering changes `CLAUDE.md` and asks. A yes given many times to a two-number change is a yes that stops being read, and the plain sentence of t213 rides in on one.
- **Leaving the file alone on purpose.** A steered gatherer that wants no reader does not touch `CLAUDE.md` and writes into `PLAN.md` "Where we are" or "Current truths" instead, which every session is shown at its start.
- **Another name:** a task opened under a number below 11 is asked nothing.
- **Holding the shared files:** a gathering that waits keeps seven files claimed until a person answers. Notes pile up meanwhile, and no other gathering can start. An opponent cannot cause that; a busy day can.
- **The person lands.** After the yes, `land` is run by a person in the session's folder. What lands is what was approved (the ledger checks the fingerprint), so a file changed in the folder afterwards is refused, not landed.
- **Round the rule:** it is in `ops/team.py`, which every laptop runs for itself; a laptop with older code does not ask. The audit, run by anyone with the new code, reports such a landing afterwards.

## Still exposed

- **Most dispatched gatherings will now wait for Jessica, because the test counts live in `CLAUDE.md`.** The gathering "by itself" needs her twice at a terminal (`approve`, then `land` in the folder) whenever it touches that file. If the counts moved out of `CLAUDE.md`, or the gatherer were told to leave them, only a real change to the command list would ask.
- **The shared files are not covered:** a dispatched gathering writes "Where we are", "Current truths" and "Across everything" with no reader before it lands.
- While a gathering waits, its slot and seven files are held; the watchdog's alert for a landing that waits for an owner (A7) is what calls her, if it is on.
- `CLAUDE.md`, "A task from the queue", says that when `land` waits for approval "the dispatcher puts your work aside and gives the paths back". That is no longer so (see "For the shared files").
- The dispatcher never runs `land`: after her yes nothing lands until a person runs it. The session that did the work is gone.

## Decisions

- **Confirmed by Jessica 2026-12-10 ("build the approval step"):** a dispatched session's change to `CLAUDE.md` goes to her for a yes. The choice of t209 stands beside it: above "Commands" is refused outright; what is left to approve is the command list.
- Chosen by the session, for Jessica to confirm:
  - **In the ledger's rules (`ops/team.py`),** not in the command only, so that the audit sees it and the approval is the same record as any other. t209 chose the command for its check; this one could use what the ledger already has. The other way: a second check in `ops/team_cli.py`.
  - **`CLAUDE.md` only, by name in the code,** not every owned path: a dispatched fix session still lands in `defence/` without a yes, as A11 decided. The other way: every owned path, which would make every fix wait.
  - **The owner approves their own dispatched session's task.** Before, "an approval comes from someone else" had no exception.
  - **The dispatcher keeps the task open and counts no try,** and tells the person both commands. The other way: put the work aside as for any session that did not land, which would make the approval useless, since the task would be released.
  - **A person runs `land` after the yes;** the dispatcher still never lands. The other way: the dispatcher lands approved work, against "what the dispatcher never does".
  - **The test counts were left in `CLAUDE.md`.** Moving them is a change to that file and to what a gatherer does, so it is hers.

## For the shared files

- **`PLAN.md`:** nothing to tick. "Where we are": since t217 a dispatched session's change to `CLAUDE.md` waits for Jessica's yes and the dispatcher keeps the task open; most dispatched gatherings will wait, because the test counts are in that file (`notes/jessica-3/t217-owners-yes-for-dispatched-rules-change.md`).
- **`CLAUDE.md`, "A task from the queue"** (a rule, so Jessica's yes to the wording): the sentence "the dispatcher puts your work aside and gives the paths back, and a person reads your line" is untrue for one case. Proposed, added after it: "When `land` says it is waiting for approval, the task stays open and the work stays published: a person approves it and runs `land` in your folder."
- **`CLAUDE.md`, "A gathering task"**, the line "A gathering the dispatcher started … changes `CLAUDE.md` under 'Commands' only": proposed to add "and that change waits for Jessica's yes."
- **`CLAUDE.md`, "Commands":** the test counts (3 more: 993, and 880 without the team tests *(corrected 2026-12-10, t221: this said 879; two of the three new tests are not team tests, and `main` counts 880)*); to the `ops.dispatch` line: "A session that ended waiting for an owner's yes keeps its task; the dispatcher says which two commands a person runs."
- **`DESIGN.md`:** the decisions above, under "A gathering that starts by itself"; "Working together" says a person's own sessions need no approval for their own paths: one exception now.
- **`EXPOSURES.md`:** the four parts after "The command list held to what exists (t213)"; its "Still exposed" item on plain words is now: read by Jessica before it lands, when it comes from a dispatched session.
- **`SETUP.md`:** section 4 says "A landing waits for Jessica's yes only when it changes…" for other people's sessions; her own dispatched sessions and `CLAUDE.md` are one more case. **`FINDINGS.md`, `REHEARSAL.md`:** nothing.
- **A choice for Jessica, not a task yet:** move the test counts out of `CLAUDE.md` (into `PLAN.md` "Where we are", say), so that a gathering asks her only when the command list really changes.
