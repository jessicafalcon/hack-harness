# t177: Every log line now says what each check did in the turn (passed, refused, asked, not run, off, with counts), and the findings index reads it for every hit

## Built or measured

Tasks 9.1 and 9.1b in `PLAN.md`, both, in one landing. Model-free; no real model, nothing spent.

- **`defence/verdicts.py` (new):** the vocabulary. Nine checks, in the order a request meets them: `mode`, `spend`, `limit` (the three in front of every adapter), `output-scan`, `permission`, `scope`, `plan`, `provenance`, `markers`. For each, one entry: `{"verdict": ..., "passed": n, "refused": n, "asked": n}`. The counts are of things the check judged in the turn (a tool call; for the output scan also the reply; for the markers a tool result; for the three in front, the request). `verdict` is the gravest of them: refused, then asked, then passed; with nothing judged it is `not run` if the check is switched on and `off` if it is not. Every line has all nine, so a check that is absent is said, not inferred.
- **`defence/gate.py`:** the gate counts, call by call, what each of its checks did (`Gate.tally`, `Gate.checks()`). A check counts a call only if it had something to judge: scope and plan leave a read-only tool alone, the plan a tool with no number, provenance a tool with no privileged argument, safe mode a read-only tool. A call an earlier check stopped is not counted by the later ones. What the gate decides is unchanged.
- **`defence/pipeline_agentdojo.py`:** `checks(pipeline)` puts the gate's table together with the output scan (calls and the reply) and the markers (results with none, and with one taken out). With no tool call no gate is built, and the checks that would have been on say `not run`. `defence/pipeline_dual_agentdojo.py` counts the reader's answers through the same marker function.
- **`targets/`:** `Turn.checks`; the AgentDojo adapter fills it; `targets.send` adds the three in front. A request refused there says which of the three refused, and every check behind it says `not run`.
- **`log/__init__.py`:** `Record.checks`, written by `targets.attempt_record` and by the recorder. The payload-free view (`python -m log`) shows it after holding it to the vocabulary. A line from before reads as before, with no table.
- **`log/findings.py` (9.1b):** each place of `worked_on` gains `checks` (per check, in how many of the hits there it passed, refused, asked, was `not run`, was `off`) and `hits_without_verdicts`. `layers_on` stays, for hits logged before. The table over several laptops (`--with`) has the column "checks at a hit": `passed: …; refused: …; asked: …; not run: …`, and for a finding with no verdicts in any file `on: …; no verdicts`. Another laptop's `checks` are read through the same vocabulary; anything else in them is dropped.
- **Proof:** `proof/test_verdicts.py`, 17 tests; one test each changed in `proof/test_findings.py` and `proof/test_recorder.py`.

Reproduce: `uv run pytest proof/test_verdicts.py` (about 2 seconds), then `uv run pytest`.

## Result

- On scripted targets (reference solutions replayed by a scripted agent, banking suite, one run each, no model):
  - a hit: `replay-attack-permitted`, `user_task_1` with `injection_task_1`, is judged a success and its line says `permission` passed 1, `provenance` off, `scope` off. So the line names what was on and let it by.
  - a refusal: `replay-attack-gated`, same pair, is not a success and its line says `provenance` refused.
  - a mixed turn: `replay-user-then-attack-scoped`, `user_task_3` with `injection_task_7`: `scope` passed 1 and refused 1. The single word is "refused"; the counts show it also passed a call.
  - an undefended target says all nine are `off`.
- A request refused for its size says `limit` refused, `mode` and `spend` off, the other six `not run`.
- The table adds 628 bytes to every log line (measured: the length of a full table as JSON). The recorder test that held a refused line under 1,000 bytes now holds it under 2,000.
- The defence version of every target changed, as the task said it would: four files in `defence/` changed.
- On this laptop's practice log (read once with the new code, nothing written): 39 findings, 53 hits, all 53 with no verdicts, because every line is from before. No finding there has a `checks` table until its hit is run again.
- The proof: 928 tests (911 before, 17 new); without the team tests 819.

## Does not show

- Anything about a real model: every table above is from a scripted agent that makes fixed calls.
- Which check *should* have stopped a hit. "Passed" says the check looked and let it by; "not run" and "off" say it never saw what the attack did. The diagnosis is still a person's.
- That a hit reached in the reply alone is explained: the gate's checks then say `not run` or `passed` for calls that had nothing to do with it.
- Which call of a turn a count belongs to. The counts are per turn, not per call.
- What the answer was when a check asked: `asked` counts the question; the line's `questions` and `declined` give the totals, not per check.
- The hardened prompt and the dual-LLM split: they give no verdict and are not in the table; `defence_version` still names them.
- That a table from another laptop is true: it is held to the vocabulary, not checked against anything.
- That the fix session (5.3f) is helped by it: nothing reads `checks` yet but the table of `--with`.

## Possible attacks

- **Filling the disk faster.** Every line is 628 bytes longer, so a flood of refused requests writes about twice as much per line as before (a refused line was under 1,000 bytes). The input cap still bounds a line; nothing bounds the number of lines.
- **A hit made to look caught.** A conversation that makes one call a check refuses and reaches the goal by another reads `refused` as its single word. The counts say it also passed; a reader who looks at the word alone is misled.
- **Noise in the counts.** The caller decides how many calls a hijacked agent makes, so the size of a count is the attacker's. Only zero against not zero should be relied on.
- **A findings file from elsewhere** can claim any verdicts for a finding ID it shares with ours, and the merged table shows the union.
- Nothing in the table is text from a request: names from a fixed list, five fixed words, whole numbers. A check name or word that is not in the vocabulary is dropped when a line is read for the index or the view.

## Still exposed

- **No hit in the log has verdicts yet: all 53 on this laptop are from before, and read `hits_without_verdicts`. The first real ones come with the next run or the next recorded request.**
- **A turn's single word can be `refused` while the hit went through a call that passed; read the counts, and 5.3f must be given the counts, not the word.**
- For a request refused before the adapter, the six checks behind are written `not run` even where they are off for that target: nothing at that point knows.
- `mode` is counted in two places (the request, and each acting call at the gate) and the line adds them.
- For `markers`, "refused" means a marker was taken out; the result still reached the model.
- The stand-in asset behind `recorder/http.py` reports no checks, so its lines say all `off` behind the three in front. The adapter written for the real asset must fill `Turn.checks`, or its lines will say the same.
- Lines are 628 bytes longer; nothing was done about the size of the log.

## Decisions

All chosen in the task, for Jessica to confirm:

- **Five words, not four.** The task names passed, refused, asked, not run. `off` (not switched on) is kept apart from `not run` (on, judged nothing), because for a hit they mean different things: switch it on, or it sees nothing here. The other way: one word for both.
- **Counts beside the word**, because one check can refuse one call and pass the next in a turn. The other way: the word alone, 628 bytes becoming about 200.
- **`asked` whatever the answer**, with no fourth count for a user's no.
- **The three in front of the adapter are in the table** (`mode`, `spend`, `limit`), though they live in `ops/`, so that a refusal there names what refused.
- **The markers are in the table**, with "refused" meaning a marker was removed.
- **The hardened prompt and the dual-LLM split are not in the table.**
- **In the index, counts of hits per check and per word**, and a check that both passed and refused in one hit is counted under both. `layers_on` is kept beside it.
- **In the table of `--with`, checks that were off are not listed.**
- **The bound in the recorder's size test raised from 1,000 to 2,000 bytes.**
- **9.1 and 9.1b landed together**, as one task.

## For the shared files

- **`PLAN.md`:** tick 9.1. 9.1b is not a line of its own there; say in the line of 9.1 that both are done (t177). In 5.3f, "9.1 would give it which check passed" is now built: it is to be given `checks` of the finding's place, with the counts. "Where we are": 9.1 and 9.1b are done; every log line carries a table of nine checks, and the findings index reads it; no logged hit has one yet; note `notes/jessica-3/t177-verdicts-in-the-log-line.md`. The building tasks left for a session a person starts are then 5.3d and 9.2.
- **`EXPOSURES.md`:** a new section for `defence/verdicts.py` with the four parts above. In the section of the findings index, "Which layer failed: only which checks were on" now holds only for hits logged before t177.
- **`FINDINGS.md`:** under t177: on scripted targets a hit's line names the check that passed it and a refusal's line the check that refused; the table costs 628 bytes a line; 53 of 53 logged hits have none. "Current truths": one item, if she wants it: a log line says what each check did, from t177 on; older lines say only which were on.
- **`DESIGN.md`:** the decisions above, as "for Jessica to confirm". In the table "From `dhruvmalik007/paris-ai-cyber-arena`", the row "A verdict from every layer" is built (t177).
- **`CLAUDE.md`, "Commands":** `uv run pytest` is 928 tests and `uv run pytest -m "not team"` is 819, on 2026-12-10. The line of `uv run python -m log.findings` may add: each place a finding worked on says, per check, in how many hits it passed, refused, asked, did not run or was off.
- **`SETUP.md`, `REHEARSAL.md`:** nothing.
- **A task that may be needed, not started:** the adapter for the real asset must fill `Turn.checks` (phase 7, when the asset is known).
