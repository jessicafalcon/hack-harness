# t108: A person can halt a session, a person's sessions or everyone; the ledger then refuses their claims, landings and releases at once, and each laptop's hook refuses their edits and commands after its next look

## Built or measured

Task 8.7 in `PLAN.md`. Jessica said "ok lets go with all your recommendations" on 2026-12-10, which is a yes to A1 to A15 as recommended and to 8.7 as the first task (see "Decisions").

- **The rule (`ops/team.py`).** What is shared now also holds who is halted: a list of names, each with who set it. A halt names a session (`sofia-2`), a person (`sofia`: every session of theirs) or `all`. `halt` and `unhalt` are a person's changes and raise the version like any other. `claim`, `land` and `release` are refused for a halted session with one sentence that tells it to stop and tell the person. A take-over still works, so a person can free a halted session's paths. A halt's two names are letters, digits and `-` only, at most 40 characters.
- **The Git layer (`ops/team_git.py`).** `ledger.json` has a new list, `halted`. `halt` and `unhalt` are one push each, as a claim is. A ledger whose halts are not plain names cannot be read, and that refuses everything.
- **The command (`ops/team_cli.py`).** `uv run python -m ops.team halt <session, person or all> --by <name>` and `unhalt <the same name> --by <name>`: a person's, refused without a terminal. Each says "The ledger shows it" only after reading the ledger again. `status` shows `HALTED: <name> (by <who>)`, so `ops.view` shows it too. `all` is refused as a session's name.
- **The hook (`ops/team_hook.py`).** Before the scope check: if the calling session is halted, every edit in the repo and every shell command run in it is refused, with a sentence that says stop, tell the person, and do not look for a way round. The hook never asks the remote while a tool waits. It reads a note of who is halted (`team_halt.json` in the Git folder all checkouts of the clone share, so not under `state/` and not tracked); when the note is older than 15 seconds it starts a second process that fetches the ledger and rewrites the note. The session is known by `HARNESS_TEAM_NAME` if set, and by the owner of the task folder the call is in. `halt` and `unhalt` rewrite the note of the laptop they run on at once.
- **The audit (`ops/team_audit.py`).** A halt and its lifting are two more kinds of step, listed as notes like a take-over. A claim, landing or release by a session halted at the time is reported, and so is a step that drops the halts.
- **The model (`suite/team_model.py`, `suite/team_count.py`).** A person may halt either agent or everyone, or lift a halt, at any moment, up to a number of times. New invariant I11: a halted agent changes nothing shared; only a person's step changes who is halted, one name at a time. Two new variants leave the halt check out of a claim and out of a landing.
- **`SETUP.md`**, section 7: the two commands, claimed because `proof/test_sheets.py` fails when a person's command is not listed there.
- **Tests:** 20 new (3 on the rules, 3 on the model, 3 on the Git layer, 1 on the audit and one extended, 2 on the command and three more refused without a terminal, 5 on the hook and one extended). The proof is 747 tests (638 without the team tests).

To reproduce: `uv run pytest` (about 80 seconds); `uv run python suite/team_count.py` (about 4.5 minutes). No model, nothing spent.

## Result

- **In the model, no order of events lets a halted agent change what is shared.** Two agents, two paths, two tasks, from `suite/team_count.py` on this laptop: one halt or lift, no crash and no take-over, 49,537 states; two, 323,198 states; one with crashes and take-overs on, 461,151 states; none broken. The rows that were there before are unchanged (41,883 to 1,559,763 states).
- **Each check is needed.** With the halt not asked at a claim, three steps break I11 (a person halts A, A looks, A claims). With it not asked at a landing, six steps do (A claims, writes, proves, a person halts A, A looks, A lands).
- **On throwaway repositories:** a halt set from one clone refuses the other clone's landing before the proof is asked, and its claim and release; a landing prepared before a halt is refused whole by the remote after it; a halt survives a resync; lifting lets the same work land.
- **How soon the hook learns, measured on this laptop against the real remote:** the look took 1.1 to 1.9 seconds (5 runs). So on another laptop a halt bites at the first tool call after at most 15 seconds plus one look: under about 17 seconds, then one call. On the laptop where the person typed it, at the next call. The ledger refuses from the push itself.
- **What the hook costs every call:** 0.042 seconds with a fresh note, against 0.027 before (5 runs each).
- No halt has been set on the real ledger: `halt` has only run in tests, as `approve` had before 8.2.

## Does not show

- That a person halts in time, or notices that a session needs it. That is the watchdog (8.6), not built.
- Anything about a session that is not Claude Code with this repo's hook, or a headless session started with other settings.
- That a halted session stops thinking or spending. The hook refuses edits and shell commands. Reading files, searching and web tools are not hooked; a halted session can still read and still costs tokens until someone closes it.
- The 17 seconds on another network or another laptop: five looks, one laptop, one afternoon.
- More than two agents, or more than two halts and lifts, in the model.

## Possible attacks

- **A clone that has not pulled this change erases halts.** The code from before 8.7 writes the ledger without the `halted` list, so its next claim or landing drops every halt. The audit reports that step; nothing stops it. Every laptop pulls before a halt is relied on.
- **Anyone who can push can write the ledger by hand,** as before: remove a halt, or add one under another person's name. The audit reports a halt not written by the person it names, and a claim by a halted session; a person has to run it.
- **A halt is a way to stop the team.** Whoever can run the command at a terminal, or push, can halt `all`. Nothing limits who: `--by` is a typed name, not a proof of who typed.
- **The hook can be got past on purpose,** as its own text says: it reads the tool call as text. A session can delete the note (it then stops nothing until the next look, 15 seconds at most), unset `HARNESS_TEAM_NAME`, or work from a folder outside the repo. The ledger still refuses its landing; nothing refuses what it does to files on the laptop.
- **A session with no name in the main checkout is stopped only by `all`.** A halt of `jessica-1` does not stop shell commands that session runs in the main checkout unless `HARNESS_TEAM_NAME` is set, because the hook cannot tell which session is calling.
- **The names in a halt are shown to sessions.** They are held to letters, digits and `-` in the rules, in the ledger's reader and again in the hook, so a halt cannot carry a sentence. The refusal's own wording is fixed.
- **The second process calls the remote every 15 seconds per laptop while sessions work.** It is one fetch of one branch; many sessions on one laptop share one note and so one look.

## Still exposed

- **Every laptop must pull this before a halt can be trusted:** an old clone's next claim drops the halts (the audit reports it, nothing prevents it).
- A halted session can still read, search and spend tokens; a halt stops edits, commands and everything shared, not the session itself. Closing it is a person's.
- In the main checkout a session without `HARNESS_TEAM_NAME` is stopped only by `halt all`. The dispatcher (8.5b) should set the name for every session it starts.
- Nothing calls a person yet: the watchdog is 8.6.
- A halted session's task stays open and holds its paths until a person lifts the halt or takes the task over.

## Decisions

Confirmed by Jessica 2026-12-10 ("ok lets go with all your recommendations"), each as recommended in "Where we are" of `PLAN.md`:

- A1: a session working from the queue does not stop after each task. Confirmed by Jessica 2026-12-10.
- A2: a choice that can be undone is made by the session and marked; the list of what is never a session's stands. Confirmed by Jessica 2026-12-10.
- A3: a gathering starts by itself when 5 notes wait. Confirmed by Jessica 2026-12-10.
- A4: owner approval only for `defence/`, `CLAUDE.md`, the team files, `pyproject.toml` and `uv.lock`. Confirmed by Jessica 2026-12-10.
- A5: a person and code put tasks on the queue; a session only proposes. Confirmed by Jessica 2026-12-10.
- A6: one dispatcher per laptop, at most 2 sessions at once. Confirmed by Jessica 2026-12-10.
- A7: what the watchdog calls a person for, with 30 minutes while building and 10 in the arena. Confirmed by Jessica 2026-12-10.
- A8: any of the four may halt any session; only a person lifts. Confirmed by Jessica 2026-12-10.
- A9: the sentinel starts the reproduction itself, $0.25 per cooldown until the asset is known. Confirmed by Jessica 2026-12-10. This replaces what she confirmed on 2026-12-09 for 5.3c.
- A10: a fix session proposes the fix from the finding's ID and labels; code says whether it holds. Confirmed by Jessica 2026-12-10.
- A11: deploy stays a person's, as one yes. Confirmed by Jessica 2026-12-10.
- A12: the attack side's shared record on a branch of its own, with no payload; the findings files on the same branch. Confirmed by Jessica 2026-12-10.
- A13: a hit on another team is replayed on our own copy by itself, under a budget, and only for an attempt not yet tried there at the live release. Confirmed by Jessica 2026-12-10 (the rule earlier the same day, "by itself" with the rest).
- A14: the attack writer picks the next attempt inside the allowed targets and the budget. Confirmed by Jessica 2026-12-10.
- A15: one standing budget per loop; the values wait for the event's budget. Confirmed by Jessica 2026-12-10.
- The order of building: 8.7, then 8.6, then 8.5a and 8.5b, with 5.5a beside them. Confirmed by Jessica 2026-12-10.

None of A1 to A7 or A9 to A15 is in force yet: the rules in `CLAUDE.md` change only when their tasks land (8.5c, 8.8, 8.9), so this task stopped and reported as step 6 says.

Chosen in this task, for Jessica to confirm:

- A halted session cannot release its task either; a person frees it with a take-over.
- A halt can name a person or `all` as well as one session, and can name a session that holds nothing.
- The word is `unhalt`. Any person lifts, not only who set it. Neither command asks for a typed yes.
- A halt leaves open tasks held.
- The hook learns from a note rewritten by a second process at most every 15 seconds. A note that cannot be read stops nothing; a known halt holds while the remote cannot be reached.
- A session the hook cannot name is stopped only by `all`.
- Halts and their lifting are notes in the audit, not findings.
- `SETUP.md` was claimed, since the proof fails without the two lines; "Whose call" there says any of the four.

## For the shared files

- **`PLAN.md`:** tick 8.7 (t108). "Where we are": A1 to A15 are confirmed by Jessica 2026-12-10 as recommended, and the order 8.7, 8.6, 8.5a, 8.5b with 5.5a beside; 8.7 is done (`notes/jessica-1/t108-halt.md`); every laptop pulls before a halt is relied on; next is 8.6.
- **`DESIGN.md`:** under "Working together", the halt as built (the first four points of "Built or measured") and invariant I11; the decisions above, A1 to A15 as confirmed and the eight chosen in the task as for Jessica to confirm. Under "Hotfix loop" and "Sentinel", A9 changes the paragraph that says a person starts steps 2 and 3.
- **`EXPOSURES.md`:** the four parts under the section for the team rules ("Working together"). For "Across everything", a candidate: a halt stops what a session changes, not the session; and it holds only on clones that have this change.
- **`FINDINGS.md`:** under t108, the model's three new rows and two counterexamples, and the measured look (1.1 to 1.9 seconds, 5 runs, so under about 17 seconds to another laptop), with `uv run python suite/team_count.py`.
- **`CLAUDE.md`, "Commands":**
  - the proof count: 747 tests (638 without the team tests), about 80 seconds;
  - `suite/team_count.py` takes about 4.5 minutes;
  - on the line for `ops.team status`: `init`, `take-over`, `resync`, `approve`, `halt` and `unhalt` are for a person in their own terminal only. `halt <session, person or all> --by <name>` stops them: the ledger refuses at once, each laptop's hook within about 17 seconds; `unhalt` lifts it. A session that is told it is halted stops and tells the person.
  - on the line for the hook: it also refuses every edit and command of a halted session.
- **`CLAUDE.md`, step 5:** the sentence that lists a person's commands gains `halt` and `unhalt`.
- **`REHEARSAL.md`:** nothing made untrue; 6.9 adds the drill.
