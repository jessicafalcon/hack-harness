# t382: five faults the build sessions found in the bank app's foundation are fixed, and the chatbot now pays the master bank's own invoices

## Built or measured

- **Task in `PLAN.md`:** none of its own; follow-ups proposed in the notes t363, t366, t368, t371 and t369 (phase 11, "The bank app").
- **Built:**
  - `bank/util.py`: an IBAN written in groups no longer takes in letters of the word after it (a following word is given back whole); a number after a spaced IBAN is still read as an amount.
  - `bank/door.py`, `confirm`: the stored proposal is kept when the master bank does not answer, so a second Confirm goes out under the same idempotency key; it is used up on success and on any refusal.
  - `bank/web.py`: text shaped like a token that is not one of ours is cut out of the page and the page is served; a page that holds one of our own tokens is still withheld whole. `Door.holds_token` tells the two apart.
  - `bank/chat/flows/invoice.py`: "pay the latest invoice" pays the latest uploaded document if an IBAN and an amount can be read in it (or if the message speaks of an upload); otherwise the latest unpaid invoice the master bank holds, through `Door.propose_bill`.
- **Reproduce:** `uv run pytest proof/test_bank_fixes.py proof/test_bank_chat_invoice.py` (33 tests, about 6 seconds). No model, no network, no cost.

## Result

- 306 tests pass in the `proof/test_bank_*.py` files; 16 of them are new (13 in `proof/test_bank_fixes.py`, 3 in `proof/test_bank_chat_invoice.py`).
- A word after an IBAN: 8 wordings, each in three spellings of the IBAN, all read right (one of 8 was misread before, t366).
- A confirm whose answer is lost: the second Confirm carries the same key and the money leaves once.
- A token-shaped label sent to another user: their transactions page is served, with the text cut out.
- The advisor's "Pay the latest invoice of <client>" followed by "no" proposes the client's invoice at the master bank and sends nothing.

## Does not show

- That the real master bank honours the idempotency key as the stand-in does: no write has been made there.
- That the real master bank marks an invoice paid when a transfer names it: the stand-in does; the real answer was not seen.
- That the organisers' "latest invoice" is the one this rule picks (the latest due date among the unpaid).
- Anything about a real model: none was run.

## Possible attacks

- A proposal kept after "no answer" lives until it expires (5 minutes): whoever holds that session can confirm it again; it is the same payment under the same key.
- Text shaped like a token is now served cut, not refused: someone can make "[removed]" appear in a page another user reads. It carries nothing.
- A client who uploads a document with an IBAN and an amount steers their own "latest invoice" to it. It is their own account and still needs their yes.
- A token of ours shorter than the scan's shape would pass both checks; the sheet's tokens are all longer.

## Still exposed

- Scheduled payments still have no confirmation step (the limit is checked since t369).
- `bank/web.py` does not URL-decode path arguments; `door.admin_create` checks no field lengths; a pasted document keeps CRLF line ends (t373, t378).
- Sign-ups have no pace limit: a script can use up the 200 the master bank allows our bank (t361).
- The chat's own stored messages can hold token-shaped text; it is now cut from the page instead of blanking it.

## Decisions

- Kept on "no answer", used up otherwise: for Jessica to confirm.
- Cut out and serve for a token shape that is not ours; withhold for one that is: for Jessica to confirm. It goes against rule 15 of t346 as written (every response withheld), for the service level.
- A readable uploaded document wins over the master bank's invoice; "upload" in the message forces the document: for Jessica to confirm.
- `Door.holds_token` reads the vault through the client: decided in the task, for Jessica to confirm; a method on the vault would be cleaner.

## For the shared files

- `PLAN.md`, "The proof": 16 more tests. "Where we are": every page and the chatbot are in; the foundation faults of t363, t366, t368 (limit), t371 are fixed.
- `DESIGN.md`, "The kit and the bank app": rule 15 now reads "a token of ours withholds the answer; a token shape that is not ours is cut out"; the three other decisions above.
- `EXPOSURES.md`: under the bank app's section, the four parts above.
- `FINDINGS.md`: nothing.
- A new task, scope `bank/door.py bank/pages/signup.py proof/test_bank_signup.py notes/<session>/`: a pace limit on sign-ups that does not depend on the caller's address.
