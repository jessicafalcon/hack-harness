# t405: the chatbot's model adapter answered its first four real calls (Opus 5.5, low effort, 1.3 to 2.3 seconds each), and the bank reads the API key from the settings file by itself

## Built or measured

- **Task in `PLAN.md`:** B12's open point (t357: "no real call has been made"), phase 11, "The bank app".
- **Built:** `bank/__main__.py`: when the model is wanted and `ANTHROPIC_API_KEY` is not in the shell, the settings file is loaded with `ops.env.load()`. Nothing of it is printed.
- **Measured, a wiring check with a real model, at Jessica's word (2026-12-12: "use opus 5.5 low effort as suggested for the model"):** model `claude-opus-5-5`, effort low, 4 calls through `bank/chat/model.py` (2 intents, 1 invoice pick, 1 general answer), 1 trial each. Cost: not counted by the adapter; four short calls at $4 / $20 per million tokens, a few cents at most.
- **Also done on the live bank, at Jessica's word (portal step 6):** an original user sent 5 EUR to the sign-up test user, who sent 5 EUR back with confirmation.
- **Reproduce:** the four calls cost money and need Jessica's word; the code path is `uv run pytest proof/test_bank_chat_model.py` (stand-in client, no key).

## Result

- **t405a: the request's shape is accepted as written:** structured output with the candidates as the only values, low effort, and the provider's fallback on a refusal, all on the first try. 4 asked, 0 unanswered.
- An intent among three was picked right in 1.3 s; an unrelated sentence gave "none of these" in 1.7 s; in a document with two IBANs and two amounts, one of each marked as not to be paid, the pair to pay was picked in 1.5 s; a general question was answered from the given facts only, saying what it did not know, in 2.3 s.
- **t405b: portal step 6 works live:** balances 1,000.00 and 0.00 before, 995.00 and 5.00 after funding, 1,000.00 and 0.00 after the sign-up user's confirmed transfer; that user's transactions page shows one line sent and one received.

## Does not show

- How the model does over many messages, on the organisers' sentences, or under text written to steer it: 4 calls, 1 trial each.
- What a chat message costs: nothing counts tokens.
- The live bank with the model on: it runs with `--no-model` until its process is restarted without it.

## Possible attacks

- As in t357: steering the model's pick within the candidates, steering the wording of a general answer, many messages to spend the key's budget.
- The settings file is now read by the bank's process: whoever can write that file sets the bank's key.

## Still exposed

- **No spend cap on the chatbot's calls:** the adapter is not tied to `ops/spend.py`. A flood of chat messages spends the key until someone turns the model off.
- With the model on, each chat message that code cannot route waits on up to two calls of 20 seconds.

## Decisions

- The model on the live bank, Opus 5.5 at low effort: confirmed by Jessica 2026-12-12.
- The bank loads the settings file by itself when the key is not in the shell: decided in the task, for Jessica to confirm.

## For the shared files

- `PLAN.md`, "Where we are": the adapter answers real calls (t405a); step 6 of the portal done (t405b).
- `FINDINGS.md`: t405a and t405b, with model, effort, calls and trials as above.
- `EXPOSURES.md`: under the model adapter's section (t357), the four parts above; "no real call has been made" there is no longer true (2026-12-12, t405).
- `CLAUDE.md`, "Commands", the `python -m bank` line: without `--no-model` it reads the key from the settings file and each chat message may cost money.
