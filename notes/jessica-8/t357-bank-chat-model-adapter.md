# t357: the chatbot's model adapter (B12): `claude-opus-5-5` at low effort behind three closed questions, None on any timeout, error or refusal. No real call was made

## Built or measured

- **Task in `PLAN.md`:** B12 of phase 11, "The bank app".
- **Built:** `bank/chat/model.py`, class `AnthropicModel`, with the three methods the chat engine's seam names:
  - `intent(text, choices)`: answered through a JSON schema whose only values are the choices and "none of these".
  - `invoice(text, ibans, amounts)`: answered through a schema whose only values are the IBANs and amounts that code found in the document.
  - `answer(question, facts, history)`: wording for a general question, from fixed facts, cut to 2,000 characters.
- Each answer is checked again in the adapter. Each method returns None on a timeout (20 seconds a question, no retry), an error, a refusal by the provider's safeguards, a cut-off answer or an answer that does not fit.
- What a person typed and a document's text go in the user turn inside a marked block, with a typed closing tag defused; instructions are in the system prompt only. No tools are given to the model.
- The provider's fallback on a refusal is asked for (`fallbacks="default"`); if a request shows this SDK or account does not take it, the adapter drops it once and asks plainly from then on.
- `bank/__main__.py`: the chatbot asks the model when `ANTHROPIC_API_KEY` is set, by default with the real master bank and with `--standin` only if `--model` is given; `--no-model` turns it off.
- **Reproduce:** `uv run pytest proof/test_bank_chat_model.py` (14 tests, under a second). The client is a stand-in: no key, no network, **no real model was called and nothing was spent**.

## Result

- 14 tests pass. They show, with a stand-in client: the model and effort sent are the ones confirmed; no tools, no forced tool choice, no sampling setting; the schema's allowed values are exactly the candidates; an answer outside them, of the wrong type or not JSON gives None; a timeout, an error, a refusal, a cut-off or an empty answer gives None and prints nothing of the error's words; typed text never reaches the system prompt; a document is cut to 20,000 characters; the fallback is asked for and dropped once if refused.

## Does not show

- **That a real request is accepted.** The shape of the request (structured output on the beta endpoint together with the fallback, the effort setting) comes from the SDK's reference, not from a call. The first real call may be refused for its shape; the adapter then retries once without the fallback, and after that every question returns None and the chatbot carries on by code alone, silently.
- How long Opus 5.5 at low effort takes, how well it sorts the organisers' sentences, or how well it reads a varied invoice. All three need a small real run, with a spend limit from Jessica.
- What it costs. Nothing here counts tokens or dollars.
- That the wording of `answer` is always right or harmless: it is free text from a model.

## Possible attacks

- Text in a message or a document that steers the model's pick. The pick can only be one of the candidates code found, so the worst case is the wrong intent from the fixed list, or the wrong one of two IBANs or amounts that are both written in the document; the door and the user's confirmation follow.
- Text that steers the wording of `answer`: the model can be made to say something false or unwanted to the person who typed it. It has no account data to give away and its words move nothing; the server's token scan covers the reply.
- Many messages, to spend the key's budget or to hold the service at its timeout: each message costs at most two questions of 20 seconds.
- Input written to trip the provider's safeguards, so that the model refuses: the answer is None and code carries on.

## Still exposed

- **No real call has been made; the request's shape is unproven.** A wiring check of a few calls needs Jessica's spend limit.
- The adapter does not count spend and is not tied to `ops/spend.py`: the cap on the day's key is the only limit.
- When the model stops answering, nothing alerts: `asked` and `unanswered` are counters on the object with no reader yet (B15).
- The history given to `answer` is the last six lines, each cut to 500 characters, and is text other turns typed.

## Decisions

- 20 seconds a question and no retry, so that routing and wording together stay under the 60-second service level (the design said a 45-second timeout for the whole reply): for Jessica to confirm.
- Structured output with the candidates as the only allowed values, and no tools at all, in place of strict tools: for Jessica to confirm. It is the tighter of the two for a closed pick.
- With `--standin` the model is off unless `--model` is given, so a local look never spends: for Jessica to confirm.
- The model, the effort and the fallback are as confirmed by Jessica on 2026-12-12 (t346).

## For the shared files

- `PLAN.md`: tick B12 (done 2026-12-12, t357). "The proof": 14 more tests.
- `DESIGN.md`, "The kit and the bank app": the three decisions above, as marked.
- `EXPOSURES.md`: a new section "The chatbot's model adapter: `bank/chat/model.py` (B12, t357)" with the four parts above.
- `FINDINGS.md`: nothing; no real-model run.
- `CLAUDE.md`, "Commands": the line for `uv run python -m bank` proposed in t352 should add: with `ANTHROPIC_API_KEY` set the chatbot asks the model, which costs money per message; `--no-model` turns that off; `--standin --model` is a real-model run and needs a spend limit from Jessica.
- A new task worth having, scope `bank/chat/model.py proof/test_bank_chat_model.py notes/<session>/`: count the model's spend into `ops/spend.py` and refuse to ask when the cap is reached.
