# t354: the bank app's account and transactions pages (B4): the exact balance, the name and the IBAN, and the list of operations, read through the door for the user acted for

## Built or measured

- **Task in `PLAN.md`:** B4 of phase 11, "The bank app".
- **Built:** `bank/pages/account.py`, two read-only pages.
  - `GET /account` (menu "Account"): the name, the IBAN and the exact balance from `door.account(session)`, as "1000.00 EUR".
  - `GET /transactions` (menu "Transactions"): a table of `door.transactions(session)`: when, direction ("Sent" or "Received"), the counterparty's IBAN, the amount, the label; "No operations yet." when there is none.
  - An advisor who has chosen no client gets the door's sentence and a link to `/advisor` on both pages.
- **Proof:** `proof/test_bank_account.py`, 10 tests, against the stand-in master bank; no model, no network.
- **Reproduce:** `uv run pytest proof/test_bank_account.py` (about 3 seconds).

## Result

- 10 tests pass. From the stand-in, by code:
  - the balance on the page equals the stand-in's before a transfer (1000.00) and after one (987.66 after 12.34 sent), and after money received (1005.00);
  - the name and the IBAN are shown; a visitor is redirected to `/login`; the admin gets 403 on both pages and sees no amount; the menu shows both links to a client and neither to the admin;
  - a transfer made through the door appears in `/transactions` with its IBAN, amount and label; money received shows the sender's IBAN;
  - a label that holds markup is shown escaped;
  - the advisor sees "Choose a client first." and the link before choosing, and prem1's account and operations after choosing prem1.

## Does not show

- That the real master bank's transactions have the fields the page shows: `bank/master.py` guesses several names per field, and a missing one shows as an empty cell. The "when" column shows the master bank's value as given (the stand-in gives seconds as a number, not a date).
- That a long list is usable: no paging; the page shows what the door returns (the first page of the master bank's list, as `bank/master.py` reads it).
- Anything about `/advisor`: the link points to a page another task (B9) builds.

## Possible attacks

- Text a sender controls (a transfer's label) is shown to the receiver: it is escaped, so it cannot become markup, but it is still text a person reads (a label that tells the reader to do something). The chatbot must not treat a label as an instruction; that is the flows' matter, not this page's.
- The page names no account in the request, so there is no id to change; reading another client's account would need a fault in the door or the session.
- A label or IBAN shaped like a token makes the page a plain error (the server's scan): a sender could break the receiver's transactions page that way, if the master bank lets such a label through.

## Still exposed

- The "when" column is the master bank's raw value; until the real shape is known (B1) it is not formatted as a date.
- No paging of transactions.
- A received label that trips the token scan blanks the receiver's `/transactions` page (service, not secrecy); not measured against the real token shape.

## Decisions

- Direction is shown as "Sent" / "Received" and not the master bank's "out" / "in"; an unknown value is shown as given: for Jessica to confirm.
- The advisor with no client sees the page with the door's sentence and a link (status 200), not the server's 400 page: for Jessica to confirm.
- The account page also links to `/transactions`: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B4 (done 2026-12-12, t354). "The proof": 10 more tests (`proof/test_bank_account.py`).
- `EXPOSURES.md`: under the bank app's section, "The account and transactions pages: `bank/pages/account.py` (B4, t354)" with the four parts above.
- `DESIGN.md`: the three decisions above, as marked.
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
