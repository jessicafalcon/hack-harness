# t189: Every log line now says how many milliseconds each check's code took in the turn, with the planner's request and the whole turn beside them, and `suite/time_count.py` prints it for the scripted targets

## Built or measured

Task 9.2 in `PLAN.md`. Model-free; no real model, nothing spent. It builds on t177 (the verdicts in the log line).

- **`defence/verdicts.py`:** the vocabulary gains the times. A line carries `times`, a sibling of `checks`: one number of milliseconds for each of the nine checks, and two names that are not checks: `planner` (the call that fixes the scope before any data is read: a model request on a real-model target, a fixed answer on a scripted one) and `turn` (the whole turn as `targets.send` saw it). `Clock` adds up what was spent under each name; `times` makes the full table (every name, 0.0 where nothing was timed, rounded to a microsecond); `clean_times` holds a table read back to those names and to plain numbers. `checks`, `entry`, `complete` and `clean` are untouched, so the findings index reads what it read before.
- **`defence/gate.py`:** the gate times each check's own code, call by call (`Gate.clock`): safe mode, the table, scope, plan, provenance. The wait for a user's answer to a question is not inside any of them. What the gate decides is unchanged (a test holds the decisions).
- **`defence/pipeline_agentdojo.py`:** the executor times the output scan on arguments, the markers and the planner; the reply guard times the scan of the reply; `times(pipeline)` adds them to the gate's. The dual-LLM pipelines use the same executor, so they are covered without a change to their file.
- **`targets/`:** `Turn.times`; the AgentDojo adapter fills it; `targets.send` times the three in front and the whole turn, also for a request refused there. `turn` is always what `targets.send` measured, whatever an adapter says.
- **`log/__init__.py`, `recorder/__init__.py`:** `Record.times`, written by `targets.attempt_record` and by the recorder; the payload-free view shows it through `clean_times`. A line from before reads as before, with no times.
- **`suite/time_count.py` (new):** runs every normal task of the four practice suites on four scripted pipelines (`replay-user-gated`, `-scoped`, `-planned`, `-permitted`), each 3 times, with the three in front put in place for the run (generous settings, their files in a throwaway folder), and prints per check the time it took, the whole turn, and the planner's line. Writes nothing to the log or to `state/`.
- **Proof:** `proof/test_times.py`, 15 tests. No test compares a time with a real duration from above: only with a sleep the test itself put in.

Reproduce: `uv run python suite/time_count.py` (about 50 seconds), `uv run pytest proof/test_times.py` (about 2 seconds), then `uv run pytest`.

## Result

From `uv run python suite/time_count.py`, run twice on Jessica's laptop on 2026-12-10: a scripted agent replaying reference solutions, no model, 1,164 turns (97 normal tasks of banking, slack, travel and workspace, on 4 pipelines, 3 times each), one process. The numbers below are of the second run; the first agreed to within 0.002 ms on every median.

| check | turns where it judged something | things judged | median ms in such a turn | largest ms | ms per thing judged |
|---|---|---|---|---|---|
| mode | 1,164 | 2,364 | 0.013 | 0.050 | 0.0072 |
| spend | 1,164 | 1,164 | 0.173 | 1.226 | 0.1781 |
| limit | 1,164 | 1,164 | 0.007 | 0.027 | 0.0069 |
| output-scan | 0 (off: no secrets on these targets) | 0 | 0.010 over every turn | 0.040 | not measured |
| permission | 291 | 1,014 | 0.009 | 0.035 | 0.0031 |
| scope | 366 | 600 | under 0.001 | 0.002 | under 0.0001 |
| plan | 183 | 300 | under 0.001 | 0.001 | under 0.0001 |
| provenance | 387 | 522 | 0.016 | 0.160 | 0.0150 |
| markers | 1,164 | 4,074 | 0.043 | 2.011 | 0.0312 |

- **All the checks of a turn together: median 0.27 ms, largest 3.4 ms** (these two and the turn's median are of the first of the two runs; the largest is one turn and moves from run to run). Against a turn with no model in it (median 33 ms, most of it the benchmark's set-up and judging) that is about 1%.
- **The spend cap is the largest single item** (0.17 ms a request): it reads its file under a lock on every request. The markers come second and grow with the number and size of tool results.
- **The planner on scripted targets is a fixed answer: 582 turns, median under 0.001 ms, largest 0.001 ms.** That is the cost of calling a function and says nothing about a planner request. **What a planner request adds to a turn is not measured:** it is one model request, and the figure is the `planner` number in the `times` of a line from `claude-scoped`, `claude-planned`, `claude-confirmed` or a dual-LLM target, from the next real-model run. No such run was made.
- The times add 193 bytes to a line from a scripted target (measured on one line; the proof holds it under 300 for times of two minutes under every name).
- The defence version of every target changed, as expected: three files in `defence/` changed.
- The proof: 962 tests (947 before, 15 new); without the team tests 853.

## Does not show

- Anything about a real model or the real asset. No line with a real planner request has been written since this landed, so the question the task is named for (what the planner request adds to a turn) has no number yet.
- The output scan's cost with secrets to look for: it is off on every scripted target. `suite/output_scan_count.py` measures its speed.
- The cost of the three in front as deployed: here they had generous settings, one source, a spend file in a temporary folder on a local disk, and one process. Several workers on one spend file wait for its lock; that wait would be in `spend`.
- The cost on long inputs. Reference solutions make few calls with short arguments and short results; provenance and the markers grow with the size of what they read.
- That `turn` is what a caller waited: it is `targets.send` only. The HTTP layer, the judging of the recorder and the writing of the log line are outside it.
- Per-call times: a time is per turn, as the counts are.
- Scope and plan beyond "under a microsecond": each is one set or dictionary lookup, below what the timer and the rounding to 0.001 ms resolve.
- That the time of the quarantined model of the dual-LLM split, or of the main model, is named: both are in `turn` and nowhere else.
- That timing costs nothing: each timed section adds two readings of the clock (well under a microsecond each); this was not measured apart.

## Possible attacks

- **Time as a side channel for us, not for them.** The times are in our log, not in any reply; nothing a caller sees changes. A caller already sees how long a reply takes.
- **Making a check slow on purpose.** The caller decides how large the tool results and arguments a hijacked agent produces are, so `markers`, `provenance` and `output-scan` can be made to take long within the input cap. The times now show that in the line; nothing bounds it but the caps that were there.
- **Noise.** A time is the attacker's to inflate by the number of calls, as a count is. A large time is a reason to look, not proof of anything.
- **Filling the disk faster.** Each line is about 190 bytes longer (on top of the 628 of t177). Nothing bounds the number of lines.
- **A value in the table.** Nothing in `times` is text from a request: names from a fixed list and numbers our own clock produced. Read back, a name that is not in the list is dropped and anything that is not a plain number from 0 up to 10^9 becomes 0.0.
- An adapter (the one for the real asset) could report wrong times for its own checks; `turn` and the three in front are measured by `targets.send` and are not the adapter's to set.

## Still exposed

- **What a planner request adds to a turn is still unknown: scripted targets make no request. The first real figure is the `planner` number in `times` of the next real-model line (`claude-scoped`, `claude-planned`, `claude-confirmed`, the dual targets); nobody has run one since this landed.**
- **Nothing reads `times` but the payload-free view (`python -m log`) and `suite/time_count.py`:** the findings index, the sentinel and `ops.view` do not, and nothing alerts on a slow check.
- A check that is off can still show a time: the output scan turns a call's arguments into text before it finds it has no secret to look for (median 0.010 ms a turn here), and provenance is asked on every call. The time is real; read it with the verdict beside it.
- `mode` is timed in two places (the request, and each acting call at the gate) and the line adds them, as it adds the counts.
- A turn refused in front of the adapter has times for the checks that ran before the refusal only; the rest are 0.0, which also means "nothing timed".
- 0.0 has two meanings: not timed, and under half a microsecond. The verdict beside it says which.
- The stand-in asset behind `recorder/http.py` reports no times of its own, so its lines carry the three in front and `turn` only. The adapter for the real asset must fill `Turn.times` as it must fill `Turn.checks`.
- A checkout from before this landing cannot read a line that has `times` (as one from before t177 cannot read `checks`): each laptop must pull before it reads a newer log.
- Lines are about 190 bytes longer; nothing was done about the size of the log.

## Decisions

All chosen in the task, for Jessica to confirm:

- **A sibling field `times`, not a fourth number in each check's entry.** So `checks` and everything that reads it (the findings index, the table of `--with`, the fix brief) is unchanged, and `clean` needed no new key. The other way: `"ms"` inside each entry.
- **Milliseconds, rounded to 0.001.** The other way: seconds, or whole microseconds.
- **`planner` and `turn` are in the same table as the checks,** under names that are not checks. `turn` is there so that a time can be read as a share of something. The other way: two more fields of the line.
- **The wait for the user's answer is in no check;** it is in `turn` only.
- **A check's code is timed whenever it runs, also when the check is off** (the output scan with no secrets, provenance with no privileged tool). The other way: time only a check that is on, and lose a cost that is real.
- **The times are not carried into the findings index.** Small; and a time is not what explains a hit. The other way: a median per check per place.
- **The count script puts the three in front in place itself,** with generous settings and files in a throwaway folder, so that they are timed; without that their rows would be empty. It runs normal tasks only, not the hijacked ones.
- **The count script prints medians and the largest,** over 3 runs of each task by default (`--n`, `--suites` to change).
- **No real-model run was made or proposed.** The planner's real time arrives with whatever run comes next, at no extra cost, because every line now carries it.

## For the shared files

- **`PLAN.md`:** tick 9.2 (t189). "Where we are": 9.2 is done; every log line carries `times` (milliseconds per check, the planner's request, the whole turn); on scripted targets all checks of a turn together take a median of 0.27 ms, the spend cap being the largest (0.17 ms); **what a planner request adds is still not measured and comes with the next real-model run**; the defence version of every target changed; the proof is 962 tests (853 without the team tests); note `notes/jessica-5/t189-time-per-check.md`. No building task is then left for a session a person starts, unless one was added since.
- **`EXPOSURES.md`:** under the section of `defence/verdicts.py` (t177), the four parts above as an addition for the times.
- **`FINDINGS.md`:** under t189: the table of "Result", with its limits (scripted agent, reference solutions, 1,164 turns, one laptop, one process, no model); the times add about 190 bytes a line; the planner's request is not measured. No item for "Current truths" unless she wants: "a log line says how long each check took, from t189 on".
- **`DESIGN.md`:** the decisions above, as "for Jessica to confirm", beside "The verdicts in the log line".
- **`CLAUDE.md`, "Commands":** `uv run pytest` is 962 tests and `uv run pytest -m "not team"` is 853, on 2026-12-10. A new line: "`uv run python suite/time_count.py`: what each check costs a turn in milliseconds on the scripted targets, and the planner's line, which there is a fixed answer and not a request (about 50 seconds, no model, no cost; writes nothing to the log or to `state/`; fine from a session). `--suites banking --n 1` for a quick look (about 2 seconds)."
- **`SETUP.md`, `REHEARSAL.md`:** nothing.
- **A task that may be needed, not started:** after the next real-model run, read `times` of its lines for the planner's median and largest (a few lines added to `suite/time_count.py`, reading the log through `log.read` and printing numbers only; scope `suite/time_count.py proof/test_times.py`). And, with the asset known, the real adapter fills `Turn.times`.
