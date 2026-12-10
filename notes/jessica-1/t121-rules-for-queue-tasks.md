# t121: CLAUDE.md now has the rules for a session the dispatcher started: it does not stop to ask, makes and marks a choice that can be undone, and has a fixed list of what is never its own and of when it stops

## Built or measured

Task 8.5c in `PLAN.md`. Jessica said yes on 2026-12-10 ("Do I go on with 8.5c and look up the headless command for you?" "yes"). A1 and A2 are confirmed by her the same day.

- **`CLAUDE.md`, a new section "A task from the queue",** between "How to work" and "A gathering task". It holds only for a session the dispatcher started. It says: the task is already open; steps 1 to 5 hold; do not stop to ask (A1); a choice that can be undone is made and marked "decided by the session, Jessica may reverse" (A2); what is never the session's; when it stops and ends with one line; a new task is proposed in the note, not put on the queue; everything else in the file holds.
- **Two sentences elsewhere in `CLAUDE.md`:** step 6 points to the new section; the "Decisions" heading of a note names the third marking.
- **Also measured, no file changed:** the options of the installed Claude Code (2.1.341) for a headless session, read from `claude --help`. `-p` runs one prompt and exits; `--permission-mode` takes `acceptEdits`, `auto`, `bypassPermissions`, `manual`, `dontAsk` or `plan`; `--max-budget-usd` caps one session's spend (with `-p` only); `--model` picks the model; `--allowedTools` takes several values, so it must not be the last option before the brief or it takes the brief as a tool name; `--bare` skips hooks and must not be used, since the hook is what holds a session to its scope and to a halt.

To reproduce: read the section; `claude --help`. No model, nothing spent.

## Result

The brief the dispatcher gives (`ops/dispatch.py`) and the rules now say the same thing. The proof passes (798 tests; 689 without the team tests). No dispatched session has read the section yet.

## Does not show

- That a session follows it. No dispatched session has run.
- That the list of when to stop is complete; it is what could be foreseen without a run.
- That any one headless command works: none was run, since a run costs tokens and the choice of permissions is Jessica's.

## Possible attacks

- **A session a person started could claim the section for itself** to skip the stop at step 6. The section says who it holds for (a brief from the dispatcher, a name of `-11` or above); nothing in code checks it.
- **"A choice that can be undone" is judged by the session.** A session that calls a large choice small makes it and only marks it; the note is where a person finds it, after it has landed.
- **Text a session reads could tell it the task needs something on the "never yours" list.** The section says that is a reason to stop, not to do it; the hook and the person-only commands are what refuse in code, and they do not cover running a real model from a script.

## Still exposed

- **The rules for a dispatched session have never met a session: the first `run` is the trial.**
- Nothing in code stops a dispatched session from running a script that calls a real model, other than the spend cap of `ops/spend.py` if set and `--max-budget-usd` on the session command if Jessica puts it there.
- Decisions a session makes are seen only when someone reads its note; a gathering is where they reach `DESIGN.md`.

## Decisions

- A1 and A2: confirmed by Jessica 2026-12-10.
- Chosen in the task, for Jessica to confirm:
  - The section holds only for a session the dispatcher started; her own sessions keep step 6.
  - The list of what is never the session's adds, to hers: running a real model, the queue file, the shared files, and every command the file gives to a person.
  - A dispatched session that hits a wait for approval stops, as for any other reason, and does not wait.
  - A dispatched session does not release and reopen with a wider scope; it stops.
  - "Choose the smaller thing when two would do."

## For the shared files

- **`PLAN.md`:** tick 8.5c (t121). "Where we are": `CLAUDE.md` has the rules for a task from the queue; the brief and the rules agree; no dispatched session has run.
- **`DESIGN.md`:** under "Loops run by agents", that A1 and A2 are now in `CLAUDE.md` ("A task from the queue"), and the choices above as for Jessica to confirm. Under "Infrastructure" or the dispatcher's part: what was read of the headless options (the third point of "Built or measured").
- **`EXPOSURES.md`:** the four parts under the dispatcher's section.
- **`FINDINGS.md`:** nothing measured.
- **`CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`:** nothing more; the change to `CLAUDE.md` is this task.
