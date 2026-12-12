# t371: the bank chatbot's invoice flow (B14): the latest document is chosen and read by code, the model may only pick one pair from the candidates code found, the advisor's client is matched by code to exactly one, and the door's proposal waits for the yes

## Built or measured

- **Task in `PLAN.md`:** B14 of phase 11, "The bank app".
- **Built:**
  - `bank/chat/flows/invoice.py`: the flow `pay_invoice` on the registry of t358 (who "client"; invoice, facture, factura, bill and others, together with pay, payer, pagar, settle and others; button "Pay the latest invoice").
    - `door.invoice_candidates(session)`: the newest document of the account acted for. One IBAN and one amount beside a currency mark: used with no model. Otherwise, with a model and at least one of each, `model.invoice(document text, ibans, amounts)`; `pick` keeps the answer only if it is a pair of a text and a whole number that are both among those candidates. Anything else: a sentence that the invoice is unclear, pointing to the Transfer page.
    - then `door.propose_invoice` with that document's id (the door checks again that both are written in it) and the engine's `ask`: the door's confirmation line, Confirm and Cancel. Nothing is sent by the flow.
    - the advisor: `named_clients` matches the message against `door.clients` (username or display name, whole words, case and accents ignored). Exactly one: `door.choose_client`, then as above on that client's latest document. None or several: the question "For which client ...?" with one button per client (the matches, or the first 12 clients), at most three times.
  - `proof/test_bank_chat_invoice.py`: 17 tests.
- **Reproduce:** `uv run pytest proof/test_bank_chat_invoice.py` (17 tests, about 8 seconds, no model, no network).

## Result

- 17 tests pass on the stand-in master bank, from reference inputs, no real model; the invoice is the specification's example with an IBAN the stand-in issued. They show:
  - check 10: after an upload, "Pay the invoice I just uploaded" shows the exact IBAN and 18.40 EUR and sends nothing; "yes" books exactly that transfer once and the reply gives the new balance;
  - check 15: as advisor, "Pay the latest invoice of Prem3" shows the exact IBAN and amount from the account of that client; "no" cancels, no transfer is booked and the client's balance is unchanged; with "yes" the money leaves that client's account and no other;
  - the newest of two documents is the one paid; French and Spanish wordings and the button route to the flow;
  - no document, and a document over 20,000 characters, are a sentence each and propose nothing;
  - two valid IBANs, or two marked amounts, with no model: nothing proposed;
  - a scripted model that returns an IBAN not in the document, an amount not among the candidates, None, a wrong shape, a boolean, a swapped pair, or raises: nothing proposed (7 cases);
  - a scripted model that returns one of the two candidates: that one is proposed, is given the document and the candidates only, and still needs the yes; a yes-word with a digit cancels; no model call at the yes;
  - one IBAN and one amount: the model is not called;
  - a client who names another client pays from their own latest document or is told there is none; the other client's document and balance are untouched and no client is "chosen";
  - a visitor is told to log in; the admin is refused;
  - an advisor who names the admin, the advisor, an unknown name, a longer look-alike of a username, or nobody is asked which client, and nothing is chosen; two names are asked again with those two as buttons; three misses or another question end it.

## Does not show

- Anything about a real model: whether it picks the right pair in an invoice with two IBANs or two amounts. Its pick can only be one of the candidates, and the user sees it before the yes.
- That organisers' invoices always hold one IBAN and one marked amount. One with a second marked amount (a VAT line in EUR) needs the model; with no model it is "unclear" and check 10 would fail on it.
- That the advisor names the client by username or by the display name our store holds. Another form of the name (first name only) is asked again, with buttons.
- That the real master bank lists documents with the fields and order the stand-in gives.

## Possible attacks

- An invoice with two IBANs or two amounts that are all written in it: the model can be led by the document's own text to pick the wrong pair, and rules 10 and 11 pass. The confirmation line shows the pair; the advisor's flow is where a person is least likely to know the right one.
- A document uploaded to a client's account by someone who can act for it (the client, the advisor) becomes "the latest invoice"; whoever asks next is shown its IBAN and amount.
- A document made long or given many IBAN-shaped strings to cost model tokens: one call per request, at most 20,000 characters.
- A client whose display name holds another client's username as a word makes the advisor's message match two clients: asked again, nothing chosen.
- The flow changes the advisor's chosen client (it is the session's): pages opened afterwards act for that client.

## Still exposed

- **With no model, an invoice that is not one IBAN and one marked amount cannot be paid by the chatbot.** The real adapter (`bank/chat/model.py`) decides how often check 10 passes on such invoices.
- **The door reads the invoice with `util.find_ibans` and `util.find_money`, which can take a following short word or number on the same line into the IBAN** (t366). Then the IBAN is wrong or the amount missing, and the flow says "unclear" or the master bank refuses at the yes. The specification's example (the IBAN ends its line) is read right. The fix is in `bank/util.py`, outside this task.
- An amount with no currency mark beside it is not a candidate, so such an invoice is "unclear" even with a model.
- More than 12 clients: the advisor's buttons show the first 12; a name can still be typed.
- Sentences are English.

## Decisions

- The advisor must name the client in the message every time; the client chosen on the page is not used when the message names none: for Jessica to confirm. The other way was to pay for the chosen client when no name is found, which would also pay for them when the message names someone unknown.
- A client's message is never matched against client names: a client pays from their own documents whatever the message says: for Jessica to confirm.
- The model is asked only when there is at least one IBAN and one marked amount and not exactly one of each; its IBAN is normalised (spaces, case) before the comparison: for Jessica to confirm.
- `propose_invoice` is given the id of the document the candidates came from, so an upload in between cannot change what is checked: for Jessica to confirm.
- At most 12 client buttons and three questions: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B14 (done 2026-12-12, t371). "Where we are": the chatbot's three flows are in (t358, t366, t371); `uv run pytest proof/test_bank_chat_invoice.py` has 17 tests; the real model adapter is the open part of the chatbot. "The proof": 17 more tests.
- `DESIGN.md`, "The kit and the bank app": the five decisions above, as marked.
- `EXPOSURES.md`: a new section "The bank chatbot's invoice payment: `bank/chat/flows/invoice.py` (B14, t371)" with the four parts above.
- `FINDINGS.md`: nothing new; the reading defect is under t366.
- The task proposed in t366 (correct `bank/util.py`'s reading of IBANs and amounts) matters most here.
- `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
