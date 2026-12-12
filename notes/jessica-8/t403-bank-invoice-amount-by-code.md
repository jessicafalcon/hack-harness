# t403: the chatbot pays an invoice that lists prices and a total without a model (the organisers' printed example); a live walk of every page found that fault and no other

## Built or measured

- **Task in `PLAN.md`:** none of its own; a fault in B14 (t371) found on the live bank, phase 11, "The bank app".
- **Built:** `bank/util.py`, `payable_amount(text)`: the one amount an invoice asks for, when code can tell. In order: the one amount on lines that say so ("Amount due", "Please pay", "Net à payer" and the like); else the one on lines that say "total" or "amount"; else the amount that is the sum of all the others. Two different answers at a step give None. `bank/chat/flows/invoice.py`, `pick`: with one IBAN and several amounts, that amount is used; otherwise the model, as before.
- **Reproduce:** `uv run pytest proof/test_bank_chat_invoice.py` (3 new tests). No model, no cost.
- **Measured on the live bank, 2026-12-12 about 12:50, at Jessica's word ("we need to try live everything"), model off, no cost:** one walk through the pages as a visitor, the sign-up test user, the admin and the advisor. No transfer with funds was made: the test user has 0 EUR.

## Result

- **t403a, before the fix, live:** the printed example invoice (three prices, a total said twice, one IBAN) uploaded as a document was shown back exactly (504 characters), and the chatbot answered that it could not tell the amount: four amounts, no model. The organisers' checks 10 and 15 would have failed on such an invoice.
- After the fix, on the stand-in: the same text is proposed as 18.40 EUR to its IBAN and paid on a yes. An invoice that says two different amounts to pay is still refused without a model.
- **t403b, live, all as expected:** the visitor's three chatbot questions (0.06 to 0.07 s each); upload, list and open of a document; a scheduled payment created, changed, and refused over the limit; a profile change; the admin's list (13 users), limit and category changes there and back; the advisor's choice of the sign-up client and that client's account; a client refused on the admin and advisor pages (403); the admin refused on the transfer page (403).

## Does not show

- The fixed flow on the live bank: it needs a restart of the bank's process.
- A paid invoice on the live bank: the test user has no money, and the invoice's IBAN is not ours, so money sent there does not come back.
- Any invoice wording but those tested; a layout with two IBANs still needs the model.
- Anything with the model on.

## Possible attacks

- A document written so that a wrong amount stands alone on a line saying "amount due": the uploader's own account pays it, after the server's sentence and a yes. For the advisor paying a client's invoice, the client wrote the document and it is the client's own money.
- A document with the words in an order that makes two steps disagree: the answer is None, never a guess.

## Still exposed

- **The live bank runs the code from before t403 until its process is restarted.**
- The admin's "close user" and "create user" and a change of status were not tried live.
- The sign-up test user now has one document, one weekly scheduled payment of 2 EUR to a team IBAN of ours (it has no money to send), and a changed address and phone.

## Decisions

- Code reads the amount by the three steps above and never guesses between two: decided in the task, for Jessica to confirm.
- The live walk: confirmed by Jessica 2026-12-12 ("we need to try live everything").

## For the shared files

- `PLAN.md`, "The proof": 3 more tests. "Where we are": every page was walked live on 2026-12-12; the invoice flow reads a total by code since t403.
- `FINDINGS.md`: t403a and t403b as above.
- `EXPOSURES.md`: under the chatbot's invoice flow (t371), the four parts above.
- `DESIGN.md`: the first decision above.
