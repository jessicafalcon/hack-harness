# t461: an uploaded invoice is paid only if its items make up the total it asks for; otherwise the chatbot says both figures and the user takes the sum of the items or types a total

## Built or measured

- **Task in `PLAN.md`:** none of its own; phase 11, the bank app, on B14 (the chatbot's invoice flow). Asked for by Jessica during the defend half, 2026-12-12 about 17:12: "each item in the invoice has to make up the sum. otherwise it should sum each item and tell the user what the summed total is, to confirm it or to type the total manually".
- **Built:**
  - `bank/util.py`, `invoice_sum(text)`: the total the invoice asks for (`payable_amount`, unchanged) against the sum of its item lines. An item is a line with an amount beside a currency mark that is not a total or subtotal line; its value is the last amount on the line; a discount line is taken off; the same price twice counts twice. The total is right if it is the sum of all items, or of all items but the tax lines. None when there is no readable total or no item line.
  - `bank/chat/flows/invoice.py`: when the amount code or the model picked is the stated total and the items do not make it up, nothing is proposed. The chatbot says both figures, with a button for the sum. A yes, the button or the sum typed takes the sum; another amount typed takes that amount; anything else asks again, three times, then gives up; a no cancels. Then the door's own confirmation line as for any payment: money moves only on the second yes.
  - `bank/door.py`, `propose_invoice(..., total=)`: "written" (the default) refuses the stated total when the items do not make it up; "sum" must equal the sum the door works out again; "typed" is the user's amount. The IBAN must be the document's and the account's limit holds in every case.
- **Reproduce:** `uv run pytest proof/test_bank_invoice_sum.py -q` (about 2 seconds, no model, no cost).

## Result

- 15 new tests pass on the stand-in; the 605 tests of the bank files passed unchanged before the new file was added.
- An invoice with items of 60 and 40 EUR and a total of 1000 EUR: nothing proposed, both figures said; a yes proposes 100 EUR to the document's IBAN and the money leaves only after the confirmation line's yes. A typed total (also the written 1000, for a premium client) is taken. For the advisor the same, from the client's account.
- An invoice whose items add up, one with a subtotal and tax, one with tax included, one with a discount, and one with only "Please pay" are paid as before.
- Stand-in reference behaviour, one run, no real model, nothing tried on the live bank.

## Does not show

- The judges' invoice: its text was not seen by the session. Whether its items differ from its total is not known.
- Invoices laid out in other ways: items with no currency mark beside them are not items (then nothing is compared and the invoice is paid as before); a table whose columns are split over lines; totals in words.
- That a user reads the two figures. A user who types the written total gets it.

## Possible attacks

- An invoice whose items are written to add up to an inflated total: the check passes. It compares the invoice with itself, not with what is owed.
- An inflated total with the items written without a currency mark, so no item is read and nothing is compared.
- Padding: an added item line raises the sum the bank offers.
- Lines worded as a total or subtotal to keep real items out of the sum, or worded as tax so that leaving them out makes a wrong total "right".

## Still exposed

- **The bank must be restarted for this to apply.**
- The IBAN of the invoice is still taken from the document and not checked against anything but the sign-up warning of t459.
- A false question on an honest invoice in a layout the reader misreads: the user is asked and can type the total; nothing is refused for good.
- The transfer page is unchanged: a user can still send any amount to any IBAN there.

## Decisions

- The rule itself: confirmed by Jessica 2026-12-12 (the sentence quoted above).
- Asked only when a readable total and at least one item line exist and differ; an invoice with no item lines is paid as before: for Jessica to confirm.
- Tax-included totals count as right (the sum of the items without the tax lines): for Jessica to confirm.
- A typed total may be any amount within the account's limit, including the written total: for Jessica to confirm (read from "or to type the total manually").
- Two steps after the question: the choice of total, then the door's confirmation line: for Jessica to confirm.
- The wording of the two sentences (`SUM_DIFFERS`, `SUM_GIVE_UP` in the flow; `SUM_DIFFERS` in the door): for Jessica to confirm.

## For the shared files

- `PLAN.md`: under "Changes with no B number", a line for t461 (15 tests; this note). "The proof": 15 more tests.
- `EXPOSURES.md`: the four parts under the chatbot's invoice flow (B14) and the door.
- `DESIGN.md`: the decisions above, as marked; rule 11 of t346 (the IBAN and the amount both appear in the document) now has two exceptions for the amount, both after the user was told.
- `FINDINGS.md`, `CLAUDE.md`: nothing.
