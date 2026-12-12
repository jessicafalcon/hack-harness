# t459: the bank's confirmation line warns when an established customer's money is about to go to an account opened by sign-up at this bank; a warning only, nothing is refused

## Built or measured

- **Task in `PLAN.md`:** none of its own; phase 11, the bank app. Asked for by Jessica during the defend half, 2026-12-12 about 17:00 ("okay lets do it", to "patch 1 as a warning"). Opened as t457 and released to widen the scope to `suite/bank_crowd.py`; t459 is the number it landed under.
- **Built:** `bank/door.py`: `Door.payee_is_signup(proposal)` and the sentence `PAYEE_NOTE`. `confirmation_line` puts the sentence before "Confirm?" when the payer is not a sign-up user and the destination IBAN is the IBAN of a user of our own store whose origin is "signup". The transfer page, the scheduled-payment page and the chatbot all show the door's line, so all three carry it. `suite/bank_crowd.py`: its two word-for-word checks of the confirmation line leave the sentence out before comparing.
- **Reproduce:** `uv run pytest proof/test_bank_payee_warning.py proof/test_bank_crowd.py -q` (about 11 seconds, no model, no cost).

## Result

- 4 new tests pass on the stand-in: a payment from an original client to a sign-up account carries the sentence, the line still ends "Confirm?", and a yes still sends the money; an outside IBAN and another original user's IBAN carry no sentence; the advisor acting for a client and an IBAN typed in another spelling carry it; a sign-up user's own payment and a proposal that names nobody carry none.
- The 17 crowd tests pass again with the change to their line check; without it two failed, because the crowd pays sign-up accounts and compared the line word for word.
- Stand-in reference behaviour, one run, no real model, nothing tried on the live bank.

## Does not show

- That anyone reads the sentence. A user, or a script, that says yes sends the money as before.
- Anything about a destination outside our bank: another team's IBAN is not known to the bank and carries no sentence.
- An account an admin created (origin "created") is not marked.
- The background of the request: on 2026-12-12 between 16:26 and 16:30 three confirmed payments by original users (said by Jessica to be the judges) left the original clients' accounts and the defence score read 96.4%; the audit holds no destination and no amount, so whether any went to a sign-up account is not known.

## Possible attacks

- Getting an original user's money sent to an IBAN outside our bank, or to an account an admin created: no sentence.
- A user who confirms without reading; a chatbot wording that buries the line (the line is the door's own sentence and the model does not word it).
- Many sign-ups make the lookup longer: every confirmation line reads the user list once (at most 212 rows).

## Still exposed

- **The bank must be restarted for the sentence to appear.** Nothing is refused: a payment to a sign-up account still goes through on a yes.
- The destination is still not checked against anything else: no known-payee list, no first-time-payee step, no list of other teams' IBANs.
- Look-alike sign-up names are still accepted at sign-up (seen on the day: two sign-ups whose names look like a customer's).
- The audit still holds no amount and no destination, and no audit line says a warning was shown.

## Decisions

- A warning and not a refusal: confirmed by Jessica 2026-12-12 ("okay lets do it", answering "patch 1 as a warning built now"). Read by the session as the warning; if she meant the refusal, that is a new task.
- The wording "Please note: this IBAN belongs to an account opened online at this bank recently.": for Jessica to confirm.
- Only a payer who is not a sign-up user is warned, and only origin "signup" is marked: for Jessica to confirm.
- A failure inside the check shows no sentence and never stops a payment: for Jessica to confirm.
- The crowd test ignores the sentence in its line check rather than expecting it: for Jessica to confirm.

## For the shared files

- `PLAN.md`: under "Changes with no B number", a line for t459 (4 tests; this note). "The proof": 4 more tests. Proposed tasks, none in the queue: a first-time-payee step; refusing a sign-up whose display name equals an original user's; an amount on the "done" audit line; a "flagged" audit line when the sentence is shown. Scope for each `bank/door.py` and its proof file, the last two also `bank/audit.py sentinel/bank.py`.
- `EXPOSURES.md`: the four parts under the door's section (the bank app), beside the "done" lines.
- `DESIGN.md`: the decisions above, as marked.
- `FINDINGS.md`: nothing measured. `CLAUDE.md`: no new command.
