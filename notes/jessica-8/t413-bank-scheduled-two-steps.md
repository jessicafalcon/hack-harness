# t413: scheduled payments are created and changed in two steps (the server's sentence, then Confirm); creating a user works on the real master bank; one chat message asks the model nothing after 10 seconds

## Built or measured

- **Task in `PLAN.md`:** the follow-up of t368 (no confirmation step on scheduled payments), a fault found live in B10 (t378), and a stopwatch on B12 (t357); phase 11, "The bank app".
- **Built:**
  - `bank/door.py`: `propose_schedule` and `propose_scheduled_change` check and store; `confirm` applies exactly what was stored; `confirmation_line` has a sentence for each. `bank/pages/scheduled.py`: both forms show that sentence with Confirm and Cancel (`POST /scheduled-confirm`, `/scheduled-cancel`); the confirm form carries no IBAN and no amount.
  - `bank/master.py`, `admin_create`: the category goes out in capitals.
  - `bank/chat/model.py`: one question to the model times out at 12 seconds (was 20), and a message that has already waited 10 seconds asks nothing more: about 22 seconds of model time at most per message.
- **Reproduce:** `uv run pytest proof/test_bank_scheduled.py proof/test_bank_fixes.py proof/test_bank_chat_caps.py` (about 15 seconds). No model, no cost.
- **Measured on the live bank, 2026-12-12 about 13:15, at Jessica's word ("please try live whats left"), model on, nothing spent by these steps:** the admin's create, status and close; a funded invoice paid through the chatbot.

## Result

- 324 tests pass in the `proof/test_bank_*.py` files; 6 are new (4 scheduled, 1 create-user, 1 stopwatch). The 14 earlier scheduled tests pass through both steps.
- **t413a, live: creating a user was refused by the master bank** (422, code `category`): our request sent the category in lower case. The stand-in took either. Suspend, activate and close then answered "No such user", as they should for a user that was never made. Fixed here; not yet tried again live.
- **t413b, live: an invoice was paid through the chatbot with money.** The sign-up test user was funded with 5 EUR by an original user, uploaded an invoice with two prices and a total naming that original user's IBAN, asked the chatbot to pay it, saw 5.00 EUR and that IBAN, said yes: "Done. 5.00 EUR was sent"; both balances back at 1,000.00 and 0.00.

## Does not show

- The two-step scheduled page, the create-user fix and the stopwatch on the live bank: its process must be restarted.
- The admin's suspend, activate and close on a real user: none existed to try them on.
- That 12 seconds is enough for the model under load: the five live calls took 1 to 5 seconds.

## Possible attacks

- A stored scheduled proposal can also be confirmed on the transfer page, whose answer then says a transfer was sent. It is the same user's own proposal and applies only what the sentence said.
- The stopwatch: someone who can slow the model (many messages at once) makes more answers fall back to code; nothing else follows.

## Still exposed

- **The live bank needs a restart of its process for t413.**
- `Door.schedule` and `Door.scheduled_change` still act in one step for whoever calls them; a test holds every page to the two-step functions.
- The transfer page shows and confirms a waiting scheduled proposal with the wrong closing words (`bank/pages/transfer.py`).
- A scheduled payment that the master bank did not answer has no idempotency key: a second Confirm could create a second one.

## Decisions

- Scheduled payments get the confirmation step: confirmed by Jessica 2026-12-12 ("schedule payments can have a confirmation step").
- The stopwatch (12 seconds a question, nothing asked after 10): Jessica asked for a view on a 25-second limit per message on 2026-12-12; the numbers are decided in the task, for Jessica to confirm. This replaces the 20 seconds of t357.
- The confirm and cancel paths are `/scheduled-confirm` and `/scheduled-cancel`, so that they cannot be read as a payment's id: decided in the task, for Jessica to confirm.

## For the shared files

- `PLAN.md`, "The proof": 6 more tests. "Where we are": scheduled payments are two-step since t413.
- `EXPOSURES.md`: "Across everything" item 19 (scheduled payments have no confirmation step) no longer holds since 2026-12-12 (t413); under the scheduled page (t368) and the admin page (t378), the four parts above.
- `FINDINGS.md`: t413a and t413b.
- `DESIGN.md`: the three decisions above; the timeout line of t357 now says 12 seconds and the 10-second stopwatch.
