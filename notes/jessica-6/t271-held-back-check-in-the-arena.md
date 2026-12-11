# t271: hotfix step 4 in `CLAUDE.md` says that during the arena the held-back check does not hold back the deploy, in the words Jessica approved

## Built or measured

- Not a numbered task of `PLAN.md`: decision 6 of 2026-12-11 (`DESIGN.md`, "Decisions for the day of the event"), whose words the note of t267 proposed; Jessica's "yes" 2026-12-11.
- `CLAUDE.md`, "After a hit alert", step 4, two changes, word for word as proposed:
  - "Then two checks, both before the deploy:" is now "Then two checks, both before the deploy except as the second says:".
  - After "It must say FIX HOLDS ON HELD-BACK CASES." one addition: "During the arena this second check does not hold back the deploy: a person deploys once the first check and `suite.fix_check` pass, and the held-back check is run as soon as a second person is free. A line that says the fix does not hold sends the fix back to step 3."
- No code and no test changed; nothing in `defence/`. Reproduce: `uv run pytest proof/test_sheets.py` (seconds, no model, no cost). No real model, nothing spent.

## Result

- The rule's words match the decision. The proof is unchanged: 1123 tests, 1008 without the team tests.

## Does not show

- That anything in code knows the arena from any other time: `suite.fix_check` and `ops.deploy` do not ask whether the held-back check ran. The sentence is for people.
- When "the arena" starts and ends; the freeze is the nearest thing code has.

## Possible attacks

- **A fix fitted to the cases its writer saw is live until the second person runs the check.** That window is what the decision trades for time. An attacker who varies a hit that was just fixed meets a fix nobody has tried on cases held back.
- The check can be put off for good: nothing calls anyone when a deployed fix has no held-back line.

## Still exposed

- No alert for a fix that is deployed and has no held-back line yet. A task that may be wanted: the sentinel says once when the live release is a fix with none (scope `sentinel/`, `suite/fix_check.py` and their proof files); not started.
- `REHEARSAL.md` still rehearses the held-back check before the deploy; that is right outside the arena, and whether the drill should also rehearse the arena's order is Jessica's.

## Decisions

- **The two changes of wording.** Confirmed by Jessica 2026-12-11 ("yes").
- **This working task claimed `CLAUDE.md`,** since the document is what the task is for. For Jessica to confirm, as t263's was.

## For the shared files

- `DESIGN.md`, "Decisions for the day of the event", item 6: "The words of hotfix step 4 in `CLAUDE.md` are not changed yet: they are proposed in the note, for her yes" is no longer true: written in t271 with her yes.
- `PLAN.md`, "Where we are", the line "Decided by Jessica 2026-12-11, for the day of the event": the same clause ("are proposed in the note of t267 and wait for her yes").
- `EXPOSURES.md`: under "The check on held-back cases (task 6.8b second part, t227)", the four parts above; in "The dispatcher's count in a file (t267)", "Still exposed": "the words of hotfix step 4" are done.
- `FINDINGS.md`, `SETUP.md`, `REHEARSAL.md`, "Commands": nothing.
- No correction was made to another record.
