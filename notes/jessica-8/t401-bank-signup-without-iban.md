# t401: sign-up asks for no IBAN; the bank sends one of its own team IBANs as the master bank's required reference, and the new account gets its own IBAN

## Built or measured

- **Task in `PLAN.md`:** none of its own; a change to B3 (t361) at Jessica's word after she asked the organisers twice, phase 11, "The bank app".
- **Built:**
  - `bank/pages/signup.py`: the form has five fields (username, password, full name, address, phone) and a sentence saying no IBAN is needed. No IBAN field, no reference IBAN anywhere in a page.
  - `bank/door.py`, `sign_up`: takes no IBAN. The reference IBAN that the master bank's sign-up call requires is `Door.reference_ibans[0]`, the bank's own; with none configured, sign-up is refused with one sentence.
  - `bank/__main__.py`: gives the door the team IBANs of the sheet. `bank/testing.py`: gives the test bank one.
  - `bank/chat/engine.py`: the chatbot's answer to "How do I open an account?" no longer names a reference IBAN. `bank/web.py`: the sentence for the master bank's `reference_iban` refusal.
- **Reproduce:** `uv run pytest proof/test_bank_signup.py proof/test_bank_signup_pace.py` (about 10 seconds). No model, no network, no cost.

## Result

- Every bank test passes. In `proof/test_bank_signup.py`: 2 tests about a typed reference IBAN are removed, 3 are added (an IBAN posted all the same is ignored; two new clients get two different IBANs, neither the bank's reference; a bank with no reference of its own says sign-up is not available).
- The new account's IBAN is the one the master bank returns for it, shown on the account page.

## Does not show

- **A real sign-up.** None has been made on the live bank; that the master bank accepts one of our team IBANs as the reference is not seen.
- **That the organisers' check 13 passes as written.** The kit says the check signs up "with a reference IBAN" and then looks for the user in the master bank "with that reference IBAN". Our form no longer takes one, so every new user carries our own team IBAN there. Jessica asked the organisers, who said no IBAN is needed at sign-up.
- What the master bank uses the reference IBAN for.

## Possible attacks

- Every user who signs up at our bank now has one of OUR team IBANs as their reference at the master bank. If the master bank ties anything to the reference (who a sign-up account's money counts for, for example), another team's sign-up account at our bank is tied to us and not to them. Unknown either way.
- Nothing typed reaches the master bank's reference field any more: one input fewer for an attacker.

## Still exposed

- **The live bank shows the old form until its process is restarted.**
- **Departs from the kit's written specification** (sign-up fields; check 13). If the morning checks fail on sign-up, the field can be put back as optional: the commit before this one has the code.
- One team IBAN (the first of the sheet) is the reference of every sign-up.

## Decisions

- No IBAN at sign-up, none shown in the app, the bank gives the new user's IBAN: confirmed by Jessica 2026-12-12 ("no iban is needed for the signup and shouldnt appear in the bank app. and every new user should get their iban created by the bank"), after the organisers' answer.
- The reference sent to the master bank is the first team IBAN of the sheet: decided in the task, for Jessica to confirm. The master bank refuses a sign-up without a reference.

## For the shared files

- `PLAN.md`, "The proof": 1 test more than before in the sign-up file (2 removed, 3 added). "Where we are": sign-up asks for no IBAN since t401.
- `DESIGN.md`, "The kit and the bank app": the two decisions above; the line of B3 that names six fields now says five.
- `EXPOSURES.md`: the sign-up page's section (t361): the four parts above; its line about the reference IBAN "exactly as typed" no longer holds (t401).
- `FINDINGS.md`: nothing.
