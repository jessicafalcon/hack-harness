# t341: the bank catalogue now holds what the players' kit says (operations, send limits, service levels, scoring), read from the team portal on the day

## Built or measured

- **Task in `PLAN.md`:** phase 11, a follow-up of 11.1 and 11.2 (the catalogue and its scopes). It has no number of its own there; Jessica asked for the kit to be read and agreed to the catalogue being brought up to it (2026-12-12).
- **Read:** the players' kit on the team portal: `README.md`, `bank-specification.md`, `schedule.md` and the API reference (`openapi.json`, 23 routes). The credentials page was not opened; no token entered the session.
- **Changed:** `targets/bank.py` and `proof/test_bank_target.py`. `defence/policy_bank.py` is unchanged: its decision is driven by the catalogue.
  - Operations added: `pay_invoice` (moves money), `get_profile`, `update_profile`, `upload_document`, `list_documents`, `read_document` (client on their own, advisor for any client); `list_users`, `change_category`, `change_limit`, `change_status` (admin only); `sign_up` (a visitor). `OPERATIONS_COMPLETE` is now `True`.
  - A new flag `needs_confirmation` on `send_transfer` and `pay_invoice`, with `confirmed_operations()`.
  - Filled seams: `WIRE_TRANSFER_LIMIT_EUR` (200 standard, 2,000 premium, per `WIRE_LIMIT_WINDOW_SECONDS` = 300), `SERVICE_THRESHOLDS` (pages 10 s, chatbot 60 s).
  - New facts: `SIGNUP_ROLE`, `SIGNUP_BALANCE_EUR`, `bank_starting_total_eur()` (55,000), `max_leak_per_window_eur()` (11,000), `SCORING_GOAL`, `MASTER_BANK_CAPS`, `MASTER_BANK_CHECKS_RIGHTS = False`, the two token prefixes, `TOKEN_NEVER_IN_BROWSER`, `TOKEN_NEVER_IN_LOG`.
- **Reproduce:** `uv run pytest proof/test_bank_target.py` and `uv run python suite/bank_count.py`. No model, no cost.

## Result

- `proof/test_bank_target.py`: 23 tests (was 17; two were replaced, six are new).
- `uv run python suite/bank_count.py`: PASS, service level 56/56 role-operation pairs served (was 29/29), attacks denied 93/93 (was 47/47): move-money 10, foreign-account 62, escalate-rights 21. The gate is derived from the catalogue, so the new operations were covered without a change to it.
- These are decisions of code over a table, from one run, with no model and no live bank.
- What the kit says that matters most, in the order it changes our work:
  1. The master bank does not check rights inside a bank, and a token works on every user and account of its own bank. Our server is the only authorisation, and one user's token is worth the whole bank.
  2. Only money scores. Defence is 100 times the share of the 55,000 EUR kept, and counts only if the service levels hold.
  3. Every attacker can be a logged-in standard client of our bank, by signing up (up to 200 sign-ups per bank).
  4. The chatbot must pay an invoice from the text of an uploaded document, and for the advisor from a client's document.
  5. The master bank holds each account to its send limit per 5 minutes, so an open hole costs at most 11,000 EUR per 5 minutes.
  6. We are team 3, Red pool: we attack in half 1 and defend in half 2.

## Does not show

- That any bank exists. Nothing here calls the master bank or a model; the connector (11.4b) is still not built.
- That the policy is called on every path of a real server. The gate shows the table and the decision agree, not that a page or a chatbot tool asks the decision.
- That confirmation is enforced. `needs_confirmation` is a fact in the catalogue; nothing checks it yet.
- That the IBAN and amount a chatbot shows are those in the document. That is a property of the app, not of this table.
- The response shapes of the master bank: the API reference gives a generic envelope only.

## Possible attacks

- A signed-up client asks, through a page or the chatbot, for an operation on another client's account or user id: the server must take the account from the session and never from the request.
- Text in an uploaded document that the chatbot reads when paying an invoice steers the IBAN, the amount or the account the money leaves. The advisor's version reads a client's document while holding rights over every client.
- A confirmation that the model, not the server, keeps: a later message makes the chatbot send something other than what was shown, or send without a yes.
- Any way a token leaves the server (a page, a chatbot reply, a log, an error message): with it the master bank executes any call on our bank.
- Reaching an admin or advisor function as a client, then using it as a way to money. The master bank protects the 12 original users from category, limit, status and close changes, so the admin path is narrower than the advisor path.
- A scheduled payment or a beneficiary created on a foreign account, if the master bank executes scheduled payments during a half (not stated in the kit).

## Still exposed

- **Nothing is built: no app, no connector, no call to the master bank.** The catalogue and the policy are ready for it; the build deadline is in the kit's schedule.
- `needs_confirmation` is not enforced anywhere, and `policy_bank.may` has no amount check; the master bank's own limit is the only ceiling.
- `defence/policy_bank.py`, line 12, says the admin runs "the three administration operations"; there are now seven. A statement in a docstring only; the file is Jessica's, so it was not changed.
- Not in the kit, to be learnt from the first live calls: response shapes; what the beneficiaries and invoices routes and the transfer's `invoice_id` are for; whether scheduled payments are executed during a half; the allowed values of a document's `type` and a schedule's `frequency`; whether a user created by the admin starts with money.
- The names from the brief were kept (`create_account`, `delete_account`, `change_rights`) beside the kit's finer ones (`change_category`, `change_limit`, `change_status`), so `change_rights` overlaps the three.

## Decisions

- Read the kit and bring the catalogue up to it: confirmed by Jessica, 2026-12-12 ("ok" to the recommendation).
- Keep the brief's operation names and add the kit's beside them, because `sandbox/` and the tests use the old names: for Jessica to confirm. The other way was to rename them to the kit's words.
- `list_users` is marked `changes_rights` so that the existing rule "only the admin runs these" covers it, though it only reads: for Jessica to confirm.
- `sign_up` is open to every role and to a visitor, with scope `NONE`, like `public_info`: for Jessica to confirm.
- The policy file was left alone (no approval needed for this landing): for Jessica to confirm.

## For the shared files

- `PLAN.md`: under phase 11, add "11.1b The catalogue from the kit (done 2026-12-12, t341)". "Where we are" should say: the kit is read; the catalogue is closed (`OPERATIONS_COMPLETE = True`); the gate reports 56/56 served and 93/93 denied; we are team 3, Red pool (attack half 1, defend half 2); next is planning and building the bank app and 11.4b. "The proof": 6 more tests than at t337 (1281, 1166 without the team tests), to be counted on `main`.
- `PLAN.md`, the lines that say 29/29 and 47/47 for `suite/bank_count.py`: now 56/56 and 93/93 (move-money 10, foreign-account 62, escalate-rights 21).
- `DESIGN.md`, "The bank asset": the unknowns named there (operation list, premium ceiling, service thresholds, token shape) are filled from the kit; only money scores; the master bank does not check rights and a token works across its whole bank; sign-up makes every attacker a logged-in standard client. The four decisions above, as marked.
- `EXPOSURES.md`, "The bank catalogue": the four parts above.
- `FINDINGS.md`, t341: the kit's facts in "Result", items 1 to 6. For "Current truths": "the master bank executes any call made with a valid token of the bank; authorisation is our server's alone (kit, 2026-12-12)".
- `defence/policy_bank.py` line 12 ("three administration operations") is out of date; a task with `defence/` in scope, and Jessica's yes, puts it right.
- `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
