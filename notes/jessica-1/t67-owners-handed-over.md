# t67: the owners table is handed over: Sofia owns targets/, recorder/, sentinel/ and ops/ but for the team files; Carlos owns attacks/ and fanout/

## Built or measured

The first part of task 8.2 in `PLAN.md`, split in three: this hand-over (t67), a landing from a second clone as `sofia-1` that waits for an approval, and the account of the trial in a note of `jessica-1`.

- `ops/team_owners.json`: `owners` is replaced with what was kept as `from_thursday`. `from_thursday` stays in the file, equal to `owners`, because `proof/test_team_git.py` reads both. The `note` field says what was done.

To reproduce: `uv run pytest proof/test_team_git.py -k owners`. No model, no spend.

## Result

From this landing a change under `targets/`, `recorder/`, `sentinel/` or `ops/` (but for `ops/team.py`, `ops/team_cli.py`, `ops/team_git.py`, `ops/team_hook.py` and `ops/team_owners.json`) by a session that is not Sofia's waits for `approve --by sofia`; a change under `attacks/` or `fanout/` by a session that is not Carlos's waits for `approve --by carlos`. Jessica keeps `defence/`, `suite/`, `skills/`, `.claude/`, `CLAUDE.md`, `AGENTS.md`, `proof/conftest.py`, `pyproject.toml`, `uv.lock` and the team files. This landing itself did not wait: the owners file was Jessica's before and after.

## Does not show

- That Sofia or Carlos can run `approve` on their own laptops; neither has run anything yet.
- That the split suits the work. It is the one written on 2026-12-07.

## Possible attacks

- `--by` takes any name: it is a record, not a lock. Anyone at a terminal can type `--by sofia`. What stands between a session and an approval is only that `approve` refuses without a terminal.
- `ops/handover.py`, `ops/notes.py` and `ops/freeze.py` are under `ops/` and so are now Sofia's, though they hold rules Jessica set (what reaches every session start; what a note is; what a freeze allows). A change to them now needs Sofia's yes and not Jessica's.

## Still exposed

From now a `jessica-1` task that changes `ops/` (but for the team files), `targets/`, `recorder/`, `sentinel/`, `attacks/` or `fanout/` waits for Sofia's or Carlos's `approve`, whether or not their laptop is set up. If one of them is not there, the work waits or Jessica types their name. Gabe owns nothing.

## Decisions

- Confirmed by Jessica 2026-12-10: "ok to the 8.1d choices". The eleven choices listed in `DESIGN.md`, "As built in 8.1d", are confirmed as built.
- Confirmed by Jessica 2026-12-10: do 8.2 next. Its text in `PLAN.md` has the owners table handed over first.
- For Jessica to confirm, chosen in this task: 8.2 done as three tasks; `from_thursday` kept in the file and not removed, so that no test changes; `ops/handover.py`, `ops/notes.py` and `ops/freeze.py` left to go to Sofia with the rest of `ops/` and not added to the table as Jessica's.

## For the shared files

- `PLAN.md`, "Where we are": the owners table is handed over (2026-12-10, t67); the sentence "Until the teammates are set up, the `owners` table names Jessica for every entry, so her sessions land everywhere without waiting" no longer holds; "handing the folders over on Thursday" comes off the list of what waits on Jessica. 8.2 is ticked by the note that gives the account of the trial, not by this one.
- `DESIGN.md`, "As built in 8.1d": "for Jessica to confirm" becomes "confirmed by Jessica 2026-12-10". Where the owners are described: handed over on 2026-12-10.
- `EXPOSURES.md`: the four parts above, under "The team rules: several agents on one repo".
- `SETUP.md`, section 4: the line "Until Jessica hands the folders over (`ops/team_owners.json`), every owned folder is hers and a landing of yours there waits for her yes", with her blank after it, is no longer true: the folders are handed over.
- `FINDINGS.md`: nothing here; the trial's account has it.
