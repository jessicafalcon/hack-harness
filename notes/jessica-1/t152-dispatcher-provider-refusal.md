# t152: The dispatcher now says in one line when the model provider's safeguards refused a session, and does not try that entry again

## Built or measured

No task of its own in `PLAN.md`; proposed in the note of t148 and asked for by Jessica 2026-12-10 ("yes, do 8.6b and the dispatcher change"). It follows 8.5b.

- `ops/dispatch.py`, `provider_refused`: true when the last 4000 characters a session printed hold a line that starts `API Error:` and names the safeguards or the usage policy.
- In the round: such a session's entry is counted as having used all its tries; one fixed sentence is printed in place of the try count and the last line; the task is released as before.
- `proof/test_dispatch.py`: one new test (20 in the file).

To reproduce: `uv run pytest proof/test_dispatch.py`. No model, nothing spent.

## Result

- With a stand-in session that ends as the real ones did, the entry is left after one session, not two, and the next entry is started.
- On the three real output files of Jessica's second run, read by the function and shown as yes or no only: the two sessions on 5.5b (t139, t141) are recognised, the session on 5.3e (t144) is not.
- An `API Error:` line about anything else, and the same words inside a sentence, are not taken for a refusal.

## Does not show

- That the provider's message keeps this wording; it is matched on a line start and three phrases, from one real message.
- Anything about other ways a session can fail at once (a sign-in that has ended, a network fault): those still use two tries and print their last line.
- A real run since the change.

## Possible attacks

- A session can print such a line itself and so take its own entry off the dispatcher after one try. It gains nothing a session that simply stops does not have, and a person reads the line.
- The match is on text a session printed; a provider message in other words is missed and the entry is tried twice, as before.

## Still exposed

- **An entry the provider refuses still costs one short session before a person hears of it, and nothing but the dispatcher's own terminal says so: the watchdog has no alert for it.**
- `--fresh` forgets the count, so a person who restarts with it sends the entry out once more unless it is marked as waiting in the queue, as 5.5b is.

## Decisions

- Chosen in the task, for Jessica to confirm:
  - A refusal uses all the entry's tries at once. The other way was to count it as one try.
  - It is recognised from the session's printed output by fixed phrases, in code; no exit code is relied on.
  - The brief is never changed after a refusal.

## For the shared files

- **`PLAN.md`:** "Where we are": the dispatcher recognises a provider refusal, says so and does not retry (t152).
- **`DESIGN.md`:** under the dispatcher: the three choices above as for Jessica to confirm.
- **`EXPOSURES.md`:** under the dispatcher's section, the four parts above.
- **`FINDINGS.md`:** nothing measured beyond the three files above.
- **`CLAUDE.md`, "Commands":** the proof is 853 tests (744 without the team tests).
- **`SETUP.md`, `REHEARSAL.md`:** nothing made untrue.
