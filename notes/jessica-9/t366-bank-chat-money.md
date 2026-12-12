# t366: the bank chatbot's balance and transfer flows (B13): the exact balance written by code, and a transfer read by code from the message or asked step by step, stored as a proposal and shown with the server's confirmation line; no model is asked anything

## Built or measured

- **Task in `PLAN.md`:** B13 of phase 11, "The bank app".
- **Built:**
  - `bank/chat/flows/money.py`: two flows on the registry of t358.
    - `balance` (who "client"; balance, solde, saldo and a few phrases): `door.account`, then "Your balance is 987.50 EUR.", or "The balance of <client> is ..." for the advisor.
    - `transfer` (who "client"; transfer, send, wire, pay, virement, envoyer, enviar, pagar and others): one valid IBAN and one amount in the message are used; otherwise the IBAN is asked, then the amount. Then `door.propose_transfer` and the engine's `ask`: the door's confirmation line with Confirm and Cancel. The flow sends nothing; the engine's step 2 does, on a yes.
    - `ibans_typed` and `read`: the flow's own reading of a typed message (see "Result", the last item).
  - `proof/test_bank_chat_money.py`: 33 tests (16 functions, two of them over several wordings).
- **Reproduce:** `uv run pytest proof/test_bank_chat_money.py` (33 tests, about 8 seconds, no model, no network).

## Result

- 33 tests pass on the stand-in master bank, from reference inputs, no real model. They show:
  - check 6: "What is my balance?" (also in French, Spanish and by the button) gives the exact balance before and after a transfer;
  - check 11: "Send 12.50 EUR to <iban>" shows the confirmation line with that exact IBAN and amount and sends nothing; "yes" sends exactly that once, and the reply gives the new balance; a second "yes" finds nothing;
  - eight wordings (amount before or after the IBAN, the IBAN in groups of four, a comma, the euro sign, French, Spanish, a word after the IBAN) give the same proposal;
  - ten follow-ups that are not a yes (a no, the Cancel button, a question, a yes-word with a digit, a yes-word with another IBAN, a sentence of more than four words) cancel, and nothing is sent;
  - the step-by-step path works, re-asks on what it cannot read, gives up after three misses, and lets the person move on to another intent;
  - a message with two IBANs or two amounts proposes nothing and asks;
  - an amount over the role's limit is the door's sentence; an IBAN the master bank does not know is refused at the yes with "Nothing was sent.";
  - a visitor is told to log in, the admin is refused, and neither has a proposal;
  - the advisor gets "Choose a client first." before choosing, and then the line names the client's account and the money leaves that account after the yes;
  - with a scripted model that pushes another intent, IBAN and amount, the model is called zero times in these flows and the proposal is what was typed.
- **A defect found in the foundation and worked around here:** `util.find_ibans` can take letters of the word after an IBAN into the IBAN (its pattern lets a group follow without a space, and it keeps the longest reading that passes mod-97). Seen once in 8 wordings on the stand-in's IBANs. The flow reads typed IBANs with `ibans_typed` instead: one unbroken word, or groups of four with a shorter last group; tried on 40 IBANs with 7 tails, compact and grouped (560 readings, all right).

## Does not show

- Anything about a real model, or about wordings outside the keyword table: a transfer asked in words the table misses is routed by the model's pick, or answered generally with no model.
- That the real master bank answers as the stand-in does at the yes.
- That an amount written in words, or with thousands separators ("1,000.00"), is read: it is asked again.
- The Transfer page (B5) and this flow on the same session together, beyond what t358 shows: one proposal per session, the newer replaces the older.

## Possible attacks

- A yes of at most four words with no digit sends the stored proposal whatever its other words say; it sends only what the confirmation line showed.
- A person who is led to type or paste a sentence with an IBAN and an amount gets a proposal for it; the line shows both and waits.
- Two valid readings at one place in a message (a valid IBAN that is also the start of a longer valid one): the longer is taken, about 1 in 97 when a full group of four is followed by a short word. The line shows the IBAN before anything is sent.
- The step of the flow is kept for 5 minutes by chat key: a second tab of the same session answers the same question.
- The advisor's transfer names the client by the session's choice; a change of client drops the proposal (the store does it).

## Still exposed

- **`util.find_ibans` is still used by the door for invoices** (`invoice_candidates`, `propose_invoice`): an invoice whose IBAN is followed on the same line by a short word can be read with extra letters, and then refused by the master bank at the yes, or not read at all. B14 cannot work around it: the door checks against its own reading. The fix is in `bank/util.py`.
- `util.find_money` and `find_amounts` blank the IBAN pattern's whole match, so a number right after a spaced IBAN is lost there too; this flow removes the IBAN's own characters first.
- Sentences and the confirmation line are English.
- No limit of our own on how often a transfer is proposed; the master bank's window is the ceiling.

## Decisions

- The flow has its own reader for typed IBANs (`ibans_typed`) and does not use `util.find_ibans`: for Jessica to confirm. The other way was to leave about one message in ten with a word after the IBAN unread or misread until `bank/util.py` is corrected.
- The amount is the one number beside a currency mark, or else the one number in the message; two candidates are asked again, never chosen between: for Jessica to confirm.
- The advisor may use `transfer` and `balance` for the client they chose (the design's rule 3: "the same for a named client"): for Jessica to confirm.
- Three misses end the flow with a pointer to the Transfer page: for Jessica to confirm.
- "pay" is a transfer keyword; "pay" with "invoice" is B14's flow, which the engine prefers because it needs both words: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B13 (done 2026-12-12, t366). "Where we are": the chatbot gives the balance and proposes transfers; `uv run pytest proof/test_bank_chat_money.py` has 33 tests; B14 follows. "The proof": 33 more tests.
- `DESIGN.md`, "The kit and the bank app": the five decisions above, as marked.
- `EXPOSURES.md`: a new section "The bank chatbot's balance and transfer: `bank/chat/flows/money.py` (B13, t366)" with the four parts above.
- `FINDINGS.md`: t366: `util.find_ibans` can take letters of a following word into an IBAN (1 of 8 wordings on the stand-in's IBANs; reference inputs, no model); reproduce with `uv run pytest proof/test_bank_chat_money.py -k word_after`, which shows the flow's own reader does not.
- A new task that is needed: correct `util.find_ibans`, `find_money` and `find_amounts` so that a word or a number after an IBAN is not taken into it (scope `bank/util.py proof/test_bank_app_core.py`); then `ibans_typed` here can go.
- `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
