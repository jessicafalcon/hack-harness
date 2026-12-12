# t423: an uploaded invoice paid through the chatbot is not offered a second time, and the model's wording is shown without its bold, code and heading marks

## Built or measured

- **Task in `PLAN.md`:** two faults seen live in B14 (t373) and B12 (t357); phase 11, "The bank app".
- **Built:** `bank/door.py`: a confirmed payment of an uploaded document is written to the audit table (`invoice_paid`, the document's id); `invoice_candidates` says whether the document was paid; `propose_invoice` refuses a paid one. `bank/store.py`: `logged`. `bank/chat/flows/invoice.py`: with the latest document paid, the master bank's unpaid invoice is proposed, or one sentence says it was already paid. `bank/chat/engine.py`, `_wording`: `**`, `__`, backticks and heading marks are removed.
- **Reproduce:** `uv run pytest proof/test_bank_fixes.py` (17 tests, 3 new, about 2 seconds). No model, no cost.
- **Measured on the live bank, 2026-12-12 about 13:40, model on:** 12 chat messages in the new wordings of t416; a suspended user and the admin's landing (t417, t420).

## Result

- 455 tests pass in the `proof/test_bank_*.py` files.
- **t423a, live:** the new wordings were answered: balance in English and French in 0.1 s by code; the limits question started no transfer; a refusal to send started nothing and a following yes found nothing to confirm; a visitor's questions about opening an account were answered in the language asked.
- **t423b, live, the two faults:** model answers showed their bold marks as typed; and a request to pay the invoice offered a document already paid an hour before.
- **t423c, live:** the admin landed on the users page; a suspended user's open session ended at once and the right and the wrong password got the same sentence; reactivated, they logged in; closed, they did not.

## Does not show

- This change on the live bank: its process must be restarted.
- A document paid from the transfer page, or paid before this change: neither is written down as paid.

## Possible attacks

- Someone uploads the same invoice text again as a new document: it is a new document and is offered once more, with the server's sentence and a yes.
- The record is in our database file: a bank started with a new file offers old documents again.

## Still exposed

- **The live bank needs a restart of its process for t423.**
- Bullets a model writes with `- ` stay as typed; single `*` and `_` stay.
- The dashboard does not show how often the model gave no answer (the last of the six suggestions of 2026-12-12).

## Decisions

- Both fixes: confirmed by Jessica 2026-12-12 ("yes fix them").
- With the latest document paid, the master bank's unpaid invoice is proposed before the sentence "already paid": decided in the task, for Jessica to confirm.

## For the shared files

- `PLAN.md`, "The proof": 3 more tests.
- `EXPOSURES.md`: under the invoice flow (t373) and the model adapter (t357), the parts above.
- `FINDINGS.md`: t423a, t423b, t423c.
- `DESIGN.md`: the two decisions above.
