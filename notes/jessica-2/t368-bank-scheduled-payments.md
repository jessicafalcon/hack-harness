# t368: the bank app's scheduled payments page (B6): the list, a form to change each and a form to create one, all through the door; another client's payment is refused

## Built or measured

- **Task in `PLAN.md`:** B6 of phase 11, "The bank app".
- **Built:** `bank/pages/scheduled.py`, three pages.
  - `GET /scheduled` (menu "Scheduled payments"): the list from `door.scheduled(session)` (IBAN, amount, frequency, next due, status), each row with a form `POST /scheduled/{id}` (IBAN, amount, a weekly/monthly choice; button "Save changes"), and a form `POST /scheduled` (the same fields; button "Create scheduled payment"). "No scheduled payments yet." when there is none.
  - `POST /scheduled`: `door.schedule(session, iban, amount, frequency)`.
  - `POST /scheduled/{id}`: `door.scheduled_change(session, id, to_iban=, amount=, frequency=)`; an empty field is passed as None and stays as it is.
  - `Invalid` and `MasterError` (through `bank.web.SORRY`) are shown as a sentence above the list, status 400. `Denied` is left to the server (403).
- **Proof:** `proof/test_bank_scheduled.py`, 14 tests, against the stand-in master bank; no model, no network.
- **Reproduce:** `uv run pytest proof/test_bank_scheduled.py` (about 4 seconds).

## Result

- 14 tests pass. From the stand-in, by code:
  - creating a monthly payment of 12.50 EUR makes exactly one in the stand-in with the IBAN, amount and frequency given; the balance does not move; the page lists it with its status and next due date;
  - changing the amount alone changes it there and leaves the IBAN and frequency; changing the IBAN and the frequency works the same way;
  - the id of another client's payment, and an id that does not exist, answer 403 and change nothing; the other client's page does not show it;
  - a bad or missing frequency, a bad IBAN, a bad, zero or empty amount each give a sentence, status 400, and create nothing; the same three kinds in a change alter nothing;
  - a visitor is redirected to `/login`; the admin gets 403 on all three and has no menu link; a POST with a wrong form token is refused (403) and nothing is created or changed; each form on the page carries the token;
  - the advisor gets "Choose a client first." and a link to `/advisor` before choosing, and after choosing prem1 the payment is created on prem1's account;
  - what was typed is put back escaped.

## Does not show

- That the real master bank takes the fields as sent, or returns the ones shown (`bank/master.py` guesses the names; the allowed form of `next_due` is not in the kit).
- That a scheduled payment is ever executed, or what the master bank does when it is due: the stand-in only stores it.
- Pausing or cancelling a payment: the door takes a `status` but this page does not offer it (the task asked for IBAN, amount and frequency).

## Possible attacks

- **A scheduled payment is money that leaves later with no confirmation step.** The page (as the door's `schedule` and `scheduled_change`) acts in one POST: there is no "show, then confirm" as for a transfer. Another site cannot post here (origin check, form token), so the way in is the user's own session: a chatbot flow, or a person persuaded to fill the form.
- Changing the IBAN of an existing payment redirects every later payment in one step; the page shows the new IBAN in the list afterwards, not before.
- An amount over the role's per-transfer limit: the door's `schedule` does not check it (its `_proposal` does for a transfer), so what a scheduled payment may carry is whatever the master bank allows when it runs.
- The id in the path is checked by the door against the subject's own payments; a fault there would be the hole, the page adds no check of its own.

## Still exposed

- **Scheduled payments have no confirmation step and no per-transfer limit of ours** (both are in `bank/door.py`, not changed here): a monthly payment to any valid IBAN, of any amount up to 9,999,999.99, is created in one POST. For Jessica to decide whether rule 5 to 8 ("money leaves in one way only") should cover them.
- No button to pause or cancel a scheduled payment.
- `next_due` is always "tomorrow" as the door sets it; the page offers no date.
- The "next due" column shows the master bank's raw value.

## Decisions

- The change form is filled with the payment's current IBAN, amount and frequency, so "Save changes" with nothing touched sends the same values; emptying a field still means "leave as is": for Jessica to confirm. The other way was empty fields.
- After a create or a change the page shows the list again with a sentence ("Scheduled payment created: …", "Changes saved."), not a redirect: for Jessica to confirm.
- No pause or cancel button, since the task named three fields: for Jessica to confirm.
- An error answers 400 with the whole page; what was typed is put back in the create form only: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B6 (done 2026-12-12, t368). "The proof": 14 more tests (`proof/test_bank_scheduled.py`).
- `EXPOSURES.md`: under the bank app's section, "The scheduled payments page: `bank/pages/scheduled.py` (B6, t368)" with the four parts above; "Across everything" may want the first item of "Still exposed".
- `DESIGN.md`: the four decisions above, as marked.
- A task I think is needed: in `door.schedule` and `door.scheduled_change`, the role's per-transfer limit, and a decision on a confirmation step for creating a payment or changing its IBAN; scope `bank/door.py proof/test_bank_app_core.py bank/pages/scheduled.py proof/test_bank_scheduled.py`.
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
