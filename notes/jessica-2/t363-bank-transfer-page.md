# t363: the bank app's transfer page (B5): the form, the server's own confirmation sentence, and Confirm or Cancel; nothing is sent before Confirm and the confirm form carries no IBAN or amount

## Built or measured

- **Task in `PLAN.md`:** B5 of phase 11, "The bank app".
- **Built:** `bank/pages/transfer.py`, four pages.
  - `GET /transfer` (menu "Transfer"): the form ("To IBAN", "Amount in EUR", an optional label, button "Continue"); if a transfer already waits for this session (`door.pending`), its confirmation instead.
  - `POST /transfer`: `door.propose_transfer`, then the confirmation: the sentence from `door.confirmation_line`, the label if there is one, "Nothing has been sent yet.", and two forms: `POST /transfer/confirm` ("Confirm") and `POST /transfer/cancel` ("Cancel"). `Invalid`: the form again with the sentence and what was typed, status 400.
  - `POST /transfer/confirm`: `door.confirm`; "Transfer sent." with the amount and the IBAN from the master bank's answer and the new exact balance. `MasterError`: the sentence from `bank.web.SORRY`; `Invalid`: its message; both with an empty form, status 400.
  - `POST /transfer/cancel`: `door.cancel`; "Transfer cancelled. Nothing was sent."
- **Proof:** `proof/test_bank_transfer.py`, 17 tests, against the stand-in master bank; no model, no network.
- **Reproduce:** `uv run pytest proof/test_bank_transfer.py` (about 6 seconds).

## Result

- 17 tests pass. From the stand-in, by code:
  - after `POST /transfer` the stand-in's balance is unchanged and it holds no transaction; the page holds the door's sentence, the IBAN and "12.50 EUR";
  - the confirm and cancel forms hold one field, the form token; no IBAN, no amount;
  - after Confirm the balance dropped by exactly 12.50, one transaction with the IBAN, amount and label typed, and the page says so with the new balance (987.50 EUR);
  - Cancel sends nothing and a Confirm after it has nothing to confirm; extra `iban` / `amount` fields posted to `/transfer/confirm` change nothing of what is sent; confirming twice sends once;
  - a bad IBAN (shape, check digits), a bad amount (word, 0, negative, empty) and 200.01 EUR for a standard client each give a sentence, status 400, and store nothing; 200 is accepted;
  - a valid IBAN the master bank does not know is refused at Confirm with the `SORRY` sentence, and no money leaves; the 5-minute window gives its sentence;
  - a visitor is redirected to `/login` on all four; the admin gets 403 on all four and has no menu link; a POST with a wrong form token or from another origin is refused (403) and neither sends nor cancels;
  - the advisor gets "Choose a client first." before choosing, and sends from prem1 after choosing prem1;
  - what was typed and the label are shown escaped.

## Does not show

- That the real master bank answers a transfer with the fields the page shows (`amount_minor`, `to_iban`): `bank/master.py` guesses the names.
- That a person reads the confirmation: the page shows it; whether the organisers' checker finds the IBAN and amount where it looks is not known (the sentence is the door's: "Send 12.50 EUR to IBAN … from the account of …. Confirm?").
- Anything about the chatbot's transfer: that is the flows' task; this page shares only the door.
- Two requests at the very same moment against the real master bank: the proposal is taken once in the store (the foundation's test), not tried here in threads.

## Possible attacks

- Making the user press Confirm on something they did not type: another site cannot post here (origin check, form token), and the page cannot be framed (the server's headers). What remains is a proposal put in the same session by another path (the chatbot) and then shown at `GET /transfer`: the page shows the server's sentence for whatever waits, so the user sees the real IBAN and amount, but must read it.
- A label that reads like part of the confirmation ("…to your own account"): it is shown on its own line under the sentence, escaped, marked "Label:"; a careless reader could still be misled. The sentence itself holds no text the sender typed except the IBAN and the amount.
- Replaying the confirmation: the proposal is taken before the call, so a second Confirm sends nothing.
- Many small transfers under the per-transfer limit: this page has no check of its own; the master bank's window is the ceiling.

## Still exposed

- **A Confirm the master bank did not answer (`unreachable`) uses the proposal up, and the page cannot say whether the money left.** A user who starts again gets a new proposal with a new idempotency key, so a transfer that did go through could be sent twice. The sentence shown is `SORRY["unreachable"]`; a "check your transactions first" hint would need a line in `bank/web.py` or a choice here.
- No own amount check beyond the role's per-transfer limit (as the foundation's note says).
- The confirmation at `GET /transfer` shows any waiting proposal of the session, also one a chatbot flow stored (an invoice payment); Confirm there sends it. Same rule, same sentence, but the page title says "transfer".

## Decisions

- A refused first step answers 400 with the form and what was typed put back (escaped); a refused Confirm answers 400 with an empty form: for Jessica to confirm.
- The confirmation also shows the label (on its own line) and "Nothing has been sent yet.": for Jessica to confirm. The other way was the door's sentence alone.
- If the balance cannot be read after the money left, the page still says "Transfer sent." and links to `/account`: for Jessica to confirm.
- A master bank refusal with a code `SORRY` does not hold shows "The master bank refused. Please try again.", the same words the server uses: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B5 (done 2026-12-12, t363). "The proof": 17 more tests (`proof/test_bank_transfer.py`).
- `EXPOSURES.md`: under the bank app's section, "The transfer page: `bank/pages/transfer.py` (B5, t363)" with the four parts above; "Across everything" may want the `unreachable` item.
- `DESIGN.md`: the four decisions above, as marked.
- A task I think is needed: after an `unreachable` answer at Confirm, keep the proposal (same idempotency key) so that a retry cannot send twice; scope `bank/door.py proof/test_bank_app_core.py` (owned by the foundation, not changed here).
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
