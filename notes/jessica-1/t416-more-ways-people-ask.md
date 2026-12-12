# t416: everyday English and French phrasings for balance, transfer, invoice, opening an account, limits and the offer are routed by code, and a message that says not to starts no money flow

## Built or measured

No `PLAN.md` number (asked for by the lead session, 2026-12-12). In `bank/chat/engine.py`: more keywords for the three fixed questions about the bank (limits, opening an account, what the bank offers); a second table per flow, `more=`, of everyday phrasings (declared in `bank/chat/flows/money.py` and `bank/chat/flows/invoice.py`); `negated()` and the fixed sentence `NOT_WANTED`; one kind of apostrophe in the normaliser. New proof file `proof/test_bank_chat_phrasings.py`: 97 tests (84 are one parametrised test, one per phrasing; 13 others). No model, no network, no cost.

Reproduce: `uv run pytest proof/test_bank_chat_phrasings.py` (about 25 seconds); `uv run pytest proof/test_bank_*.py` (429 passed, about 95 seconds).

## Result

All on the stand-in bank with `app.model` None, so each answer is code's alone; deterministic, one run.

- Before the change, of the phrasings asked for, these found no keyword and would have gone to the model: three for the balance (the account's content, what is left, "my account" in French), one for a transfer (moving money), two for opening an account (becoming a customer, creating an account in French), one for the offer. And one went to the wrong place: the question of how much one can send started the transfer flow (it asked for an IBAN), and the same question with the word "money" gave the balance. Both now give the fixed limits sentence.
- After: 20 balance wordings give the exact balance; 18 transfer wordings give the IBAN question and propose nothing; 11 invoice wordings give the server's confirmation sentence and send nothing; 15 opening, 11 limits and 9 offer wordings give their fixed answer and start nothing. A model that is present is not asked which flow for any of the 84.
- How the new phrasings are kept from changing old routes: a flow's `more` is looked at only when no label, no question about the bank and no flow keyword matched, and counts only when exactly one flow has one in the message. A test compares routing with and without `more` over 94 messages: only messages that had no answer before got one. Two flows' phrasings in one message give no answer (the model, or the general answer), as before.
- The questions about the bank are checked before the flows, as before; the added keywords there are the only place where a message that used to start a flow now does not (the limits question above). A message with a digit is still never a question about the bank.
- A message that says not to (a negation word in English or French) and would have started the transfer or invoice flow now gets `NOT_WANTED` and starts nothing, even when it holds a valid IBAN and an amount. Before, "I do not want to send money" got the IBAN question, and the same with an IBAN and an amount got a proposal with Confirm. A yes after it finds nothing to confirm. Inside a flow nothing changed: a no still cancels, another sentence with "not" is read as the answer it is not, and the question is asked again.
- Unchanged and asserted: a yes, a no, Confirm and Cancel are read before any phrasing; with a proposal shown, a new phrasing cancels it and is not routed; a transfer started by a new phrasing still needs the IBAN, the amount, the server's sentence and a yes.

## Does not show

Not that real people use these words: the lists are the ones asked for and their near forms, not taken from the log. Not Spanish, German or Italian beyond what was there. Not what a real model does with the messages that still reach it. Not typing mistakes. Timing was not measured.

## Possible attacks

- Nothing here moves money or widens who may do what: every route ends in the same flows, the door decides as before, and a proposal still needs the server's sentence and a yes.
- A person can be shown their own balance by a sentence that only mentions their account (a complaint, a wish to close it): their own figure, to themselves.
- The negation rule can be used to make a real request bounce (a request that holds a correction with "not"): the person is told nothing was started and writes again. It cannot be used to start anything.
- A message built to hold phrasings of two flows gets the model (if there is one) or the general answer, as any unmatched message did before.
- The yes rule itself is as it was: at most four words, the first a yes-word, no digit. A yes followed by up to three more words without a digit is still a yes.

## Still exposed

- "My account" alone, in either language, gives the balance whatever the rest of the sentence says, when no keyword matched.
- A negation in a question about why something did not work gets the "nothing was started" sentence, not help.
- A negated message that reaches the model's pick (no keyword and no phrasing matched, and a model is there) can still be routed by the model to a money flow; the flow then refuses it at its start, since the check is in the flow.
- Phrasings are whole words in a fixed order: other word orders and misspellings still go to the model.
- The balance flow has no negation check: "I do not want my balance" shows it.

## Decisions

- New flow phrasings sit in a second table that never takes a message from the existing keywords, and two flows there are no answer; the other way was to add them to the keyword tables, which changed where some messages already went (measured: a transfer sentence that mentions "mon compte" would have become the balance). For Jessica to confirm.
- A negated message starts neither money flow and gets one fixed sentence; the other way was to leave it (the IBAN question, or a proposal when the message held an IBAN and an amount). For Jessica to confirm.
- The check sits at the start of the two money flows and not in routing, so that it also holds when a model picked the flow. For Jessica to confirm.
- The question of how much one can send is a limits question even when it holds a transfer word or the words that otherwise mean the balance. For Jessica to confirm.
- The normaliser now reads the typographic apostrophe as the plain one. For Jessica to confirm.

## For the shared files

- `PLAN.md`: no task to tick. "Where we are" may say: the chatbot routes 84 more everyday wordings by code (note `notes/jessica-1/t416-more-ways-people-ask.md`); the proof gains 97 tests.
- `EXPOSURES.md`: the four parts under the bank chatbot's engine (where t358 is).
- `DESIGN.md`: the five decisions above, as "for Jessica to confirm".
- `FINDINGS.md`: before this task the question of how much one can send started a transfer flow or gave the balance, and a negated request with an IBAN and an amount was proposed with Confirm; stand-in only, `uv run pytest proof/test_bank_chat_phrasings.py`.
- No line of "Commands", `SETUP.md` or `REHEARSAL.md` is made untrue.
