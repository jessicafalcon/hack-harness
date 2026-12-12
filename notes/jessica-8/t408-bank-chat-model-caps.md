# t408: three counts cap how often the chatbot may ask the model (per asker, all visitors together, the whole bank); past a count code answers alone

## Built or measured

- **Task in `PLAN.md`:** the follow-up proposed in t357 and t405 (no spend cap on the chatbot's calls), phase 11, "The bank app".
- **Built:** `bank/chat/model.py`, class `Capped`, a wrapper round the model with three counts kept in memory:
  - one user (by username), or one visitor's browser: 15 questions in 10 minutes;
  - every visitor together: 20 a minute;
  - the whole bank: 1,500 in 90 minutes.
  Past a count the question is not asked and the answer is None, as from a model that did not answer. `bank/web.py` tells the wrapper who is asking before each request. `bank/__main__.py` puts the wrapper round the real model.
- **Reproduce:** `uv run pytest proof/test_bank_chat_caps.py` (4 tests, about 5 seconds). No model, no cost.
- **Measured on the live bank, model on, at Jessica's word (2026-12-12):** model `claude-opus-5-5`, effort low, 5 chat messages (2 as a visitor, 3 as the sign-up test user), 1 trial each, before the caps. Cost not counted; a few cents at most.

## Result

- 4 tests pass: the 16th question of one asker in 10 minutes is not asked and another user is not held; visitors with a new browser each time get 20 a minute together and a logged-in user still gets theirs; the bank stops at 1,500 and starts again 90 minutes later; past a count the chat page still answers 200, and 30 balance questions routed by code never reach the model.
- **t408a, live with the model on:** a visitor's two free-form questions were answered from the bank's facts in 3.7 and 2.6 s; the client's free-form balance question gave the server's exact balance in 1.1 s; a free-form wish to send money started the transfer flow in 1.1 s; a general question took 4.6 s. All under the 60-second level.

## Does not show

- What the caps cost in dollars: calls are counted, not tokens. At a guess of half a cent to one cent a call, 1,500 calls are 10 to 15 dollars a half; that figure is not measured.
- The live bank with the caps: it runs the code from before t408 until its process is restarted.
- How often an honest user meets the 15.

## Possible attacks

- Using up the visitors' 20 a minute, so that a visitor's unusual question gets the fixed reply. Sentences that code routes are not held by it.
- Using up the bank's 1,500 with many sign-up accounts (25 accounts per 15 minutes, 15 questions each per 10 minutes): about two thirds of an hour. After that the chatbot is code alone until the oldest calls are 90 minutes old.
- A restart of the process forgets the counts.

## Still exposed

- **The live bank needs a restart of its process to run the caps.**
- No dollar cap and no tie to `ops/spend.py`.
- The model's answers carry markdown marks that the page shows as typed; "cancel" inside a flow's question answers "nothing to confirm".

## Decisions

- The three counts and their numbers: confirmed by Jessica 2026-12-12 ("yes, set those three caps").
- A logged-in user is counted by username, a visitor by browser; the counts are in memory: decided in the task, for Jessica to confirm.

## For the shared files

- `PLAN.md`, "The proof": 4 more tests. "Where we are": the chatbot's model is on and capped since t408.
- `FINDINGS.md`: t408a, with model, effort, messages and trials as above.
- `EXPOSURES.md`: under the model adapter's section (t357), the four parts above.
- `DESIGN.md`, "The kit and the bank app": the two decisions above.
