# t69: two tasks were open together from two clones for the first time, and a landing waited for an owner's approve and landed after it

## Built or measured

Task 8.2 in `PLAN.md`, third part; the first two are t67 (the owners table handed over) and t70 (the change made as `sofia-1`). Nothing was built here. What was done, on 2026-12-10, on Jessica's laptop, with no model and no spend:

1. t67 landed the hand-over (position 30).
2. A second clone was made from GitHub beside the repo, `hack-harness-sofia`. One session ran the commands in both clones: as `jessica-1` in the first and as `sofia-1` in the second.
3. `jessica-1` opened t69 with scope `notes/jessica-1/`. From the second clone, `sofia-1` asked for a path under `notes/jessica-1/` and was refused, with t69 named as the holder.
4. `sofia-1` opened t70 with scope `CLAUDE.md notes/sofia-1/`. `status` in each clone showed both tasks open, at ledger version 70.
5. `sofia-1` changed one sentence of `CLAUDE.md` (Jessica's) and wrote its note. `land` built the environment in the task folder, passed the proof, published the work as `review/t70` and refused: waiting for `approve t70 --by jessica`.
6. Jessica ran `approve` in her own terminal. After her first message that it was approved, the ledger was still at version 70 with no approval, and `land` was refused as before. She ran it again. After her second message, a `status` still read version 70 with no approval and `land` was refused once more; a `status` a few seconds later showed "(approved by jessica)" at version 71, and the next `land` landed t70 as position 31.
7. `uv run python -m ops.team_audit` in the first clone: every step followed the rules, one approval counted. The branch `review/t70` was gone from GitHub after the landing.
8. This task then landed, replayed over t70's landing, since the line had moved while it was open.

To see the record: `uv run python -m ops.team_audit`, and `git log --format='%h %an %s' -4`.

## Result

Two tasks were open at once (t69 and t70, about as long as the approval took), which was not possible before 8.1d when both would have claimed the shared files. An overlapping claim was refused across clones. A landing on another person's path waited, was approved by the owner at a terminal, and landed with the same work. The audit accepts the real ledger with its first approval in it. One sitting, one run of each step.

## Does not show

- Two people, two laptops or two GitHub logins. Both clones were on one laptop with Jessica's login, and one session typed for both names.
- Two sessions working at the same moment: the commands ran one after another.
- Two landings racing for the line. Only the replay of a task that was open while another landed was seen (step 8), once.
- Why the approval was not on the ledger after Jessica's first message, nor why it appeared seconds after a refused landing following her second. Her terminal's output was not seen by the session. It may be that the first run did not finish with a yes and the second was still being sent when the session looked; that is a guess.
- An approval by Sofia or Carlos, or a change to the work after an approval (which should need a new yes).
- What the first proof costs a teammate in time: the second clone built its environment during the first `land`, and the time was not measured.

## Possible attacks

- A session can open a task under any person's name: `sofia-1` here was not Sofia's. The name decides whose paths land without waiting, so a session that calls itself `jessica-2` lands on Jessica's paths with no approval. Nothing ties a session name to a person or a login.
- `--by` on `approve` is a record and not a lock (already in `EXPOSURES.md`); the trial did not change that.
- The person who approves is shown the change by the command. An owner who types yes on a message from a session, without reading what is shown, approves whatever is on the review branch.
- A session told "approved" by its person finds no approval on the ledger and is under pressure to get the work in another way. Here it stopped and asked twice; that is the session following `CLAUDE.md`, not a check. The command itself did refuse every time.

## Still exposed

Since the hand-over, a `jessica-1` change under `ops/` (but for the team files), `targets/`, `recorder/`, `sentinel/`, `attacks/` or `fanout/` waits for Sofia's or Carlos's approve; `ops/handover.py`, `ops/notes.py` and `ops/freeze.py` are among them. The second clone `/Users/jessicafalcon/dev/hack-harness-sofia` and its task folder beside it are still on the laptop, for Jessica to keep or delete. What happened to the first `approve` is not known. Three notes wait to be gathered: t67, t69, t70.

## Decisions

- Confirmed by Jessica 2026-12-10: she approved t70 as shown by `approve` (the sentence in `CLAUDE.md` naming who owns which folders, and the note of `sofia-1`).
- For Jessica to confirm, chosen in this task: the overlapping claim tried on purpose as part of the trial; the audit run after the first real approval; the second clone left in place and not deleted by the session; no change proposed to the command for the approval that was not found, until it is known what happened.

## For the shared files

- `PLAN.md`: tick 8.2 (t67, t70, t69). "Where we are": two tasks have been open together from two clones and `approve` has run once for real (2026-12-10); the sentences "`approve` has only run in tests" and the offer of "a two-clone dry run on her laptop" no longer hold. Next task: Jessica's to name; 8.3 is next in the phase.
- `FINDINGS.md`: a finding `t69`, from "Built or measured" and "Result" above, with what it does not show. An item for "Current truths": two tasks open at once and one approval have each been seen once, on one laptop with one login.
- `EXPOSURES.md`: the four parts above under "The team rules: several agents on one repo". For "Across everything", if Jessica wants it there: a session name is not tied to a person, and the name decides which landings wait.
- `SETUP.md`: nothing more than the t67 note asks. `REHEARSAL.md`: where it lists two sessions at once or `approve` as never done, they have now been done once on one laptop.
- `CLAUDE.md`: nothing; t70 changed it.
