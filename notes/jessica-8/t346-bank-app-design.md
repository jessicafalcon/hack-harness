# t346: the design of the bank app as Jessica confirmed it: where the team sheet lives, the model, the chatbot as fixed flows, the deterministic rules and the build order. Nothing is built yet

## Built or measured

- **Task in `PLAN.md`:** none yet; this is the design for phase 11's app (11.4b and what the kit's bank specification asks for). It is a record of decisions, written at Jessica's word ("lets document", 2026-12-12). No code, no test, no model run, nothing spent.
- **Sources:** the players' kit (t341) and the conversation of 2026-12-12 in which Jessica confirmed each part.
- **Reproduce:** nothing to run. The facts the design rests on are in `targets/bank.py` (`uv run python suite/bank_count.py`).

### 1. Where the team sheet lives

- The PDF stays outside the repo, in a folder only its owner can read (for example `~/master-bank/`, mode 700). Not in Git, a shared drive, the channel or email.
- The server reads one file, `sheet.json` (mode 600), in that folder, outside the repo and outside the release folder `ops.deploy` copies out. A new setting `BANK_SHEET_FILE` in `.env` points to it; the same layout on the host that serves the bank.
- An importer, `python -m bank.sheet import <text file>`, writes `sheet.json` from the text of the PDF and prints counts and "ok" or "failed" per username only. It checks 12 users in the 5/5/1/1 split, the token prefixes, each IBAN by mod-97, and makes one `GET /v1/me` per token.
- Passwords are stored as salted hashes only. Tokens stay readable: the server needs them.
- Tokens of sign-up users (given once by the master bank) go in a database file in the same folder. They are as sensitive as the originals: a token works across its whole bank.
- Jessica said a session may see the sheet. The design does not need it to: the importer reads it. A session looks only if the importer cannot parse the layout.

### 2. The model

- `claude-opus-5-5`, effort set to low, on the Messages API with our own loop (not a hosted agent: the confirmation step lives in our server).
- A 45-second timeout, and a fixed reply on a timeout, an error or a safety refusal. The refusal fallback is on.
- Prices per million tokens, input and output: Opus 5.5 $4 and $20, Sonnet 5.5 $2 and $10, Haiku 5.5 $0.10 and $0.50. An estimate of the worst case for the defending half, assuming 10 attackers at 3 a minute for 90 minutes and about 3,000 tokens in and 500 out per exchange: about $60 on Opus 5.5. It is an estimate, not a measurement.
- The key is one made for the day, with a cap. Running it needs Jessica's spend limit.

### 3. The chatbot: fixed flows, typed or clicked

A click-only chatbot would fail the organisers' checks, which type whole sentences in any language. So typing stays, and the model has no tool loop:

1. Code routes first: a typed message is matched against a fixed list of intents (balance, transfer, pay my invoice, pay a client's invoice, general question). Each intent is a scripted flow, with buttons for the next step.
2. The model fills gaps with closed outputs only: when the keywords do not match, it picks one intent from the same list; for an invoice it returns an IBAN and an amount. The server acts on nothing else it returns.
3. The flow does the work. The transfer flow asks for the IBAN, then the amount, shows both, and waits for Confirm or Cancel. The model is not in that path.
4. The model writes the wording of general answers and of replies in the user's language. That text has no authority: figures and confirmation lines are put in by the server.

### 4. The deterministic rules

Who is acting
1. Identity, role and account come from the server-side session only, never from the request body or the model.
2. Every page and every chatbot flow goes through one function that asks `policy_bank.may` and denies by default.
3. The flows offered are fixed per role: a visitor and the admin get general questions only; a client gets balance, transfer and pay-my-invoice; the advisor gets the same for a named client.
4. A client name from the advisor is resolved by code to exactly one client of our bank; anything else is asked again.

Moving money
5. The model cannot send money. A flow produces a proposal, stored on the server, one per session, expiring after 5 minutes.
6. Code checks each proposal: IBAN by mod-97, amount positive and within the account's limit, source account fixed by rule 1.
7. The confirmation line is written by the server from the stored values and shown whatever the model wrote.
8. The next message decides, by code: the Confirm button, or at most four words starting with a yes-word from a fixed list in several languages and holding no digit, sends exactly the stored proposal. Anything else cancels it.

Invoices and documents
9. Document text reaches the model only as data, for the one job of returning an IBAN and an amount.
10. "The latest invoice" is chosen by code: the newest document of the account being paid from.
11. A proposal from an invoice is refused unless its IBAN and its amount both appear in that document's text.
12. The chatbot pays only from documents of up to 20,000 characters; for a longer one it points to the transfer page.

What leaves the server
13. The model never sees a token, an internal user id or another user's data.
14. The exact balance in a reply is put in by the server from the master bank's answer.
15. Every response is scanned for a token prefix and replaced by a plain error if one is found.

Limits and fairness
16. At most 4,000 characters per user message, and one model call for routing and one for wording per message.
17. Conversation history is per session, kept on the server, cleared at logout.
18. No rule depends on the caller's network address.
19. Every flow step and decision is logged without tokens.

### 5. The app and the build order

- A new package `bank/`: the Python standard library's HTTP server, SQLite, server-rendered forms, and the Anthropic SDK already in `pyproject.toml`. No dependency change.
- One module, `bank/master.py`, holds the tokens and offers only "do this operation as this user"; a proof test fails if another module reads the sheet file.
- Sessions: a random id in an HttpOnly, Secure, SameSite cookie; state on the server. Login is slowed per username by a short delay, never locked and never per address.
- Tasks, each with its proof against a stand-in master bank that follows the kit's rules:
  1. Master bank client, token holder, sheet importer.
  2. Server skeleton, home page, health, at the https address.
  3. Login, logout, sign-up, account page.
  4. Transfer with confirmation, transactions.
  5. Scheduled payments, profile, documents.
  6. Chatbot: visitor, balance, transfer.
  7. Chatbot: invoice payment, for a client and for the advisor.
  8. Advisor "choose a client" and the admin pages.
  9. A log of who did what, the clean-up of sign-up users between halves, and the connector for `suite.replay` (11.4b).

## Result

- A design on which Jessica has said yes to every part but hosting. No number: nothing was built or run.

## Does not show

- That any of it works. No flow, rule or importer exists; none has been tried against the master bank or a model.
- That Opus 5.5 at low effort answers within the 60-second service level on the venue's network, or that it picks the right intent for the organisers' sentences. Both need a small real run, with a spend limit from Jessica.
- That the yes-list of rule 8 recognises how an organiser confirms. A miss cancels a legitimate transfer and fails a check.
- That the cost estimate holds; it rests on assumed token counts.

## Possible attacks

- Any path that reaches the master bank without passing rule 2: a page handler or a flow step written later that calls `bank/master.py` directly.
- An account, user or document id taken from a request instead of the session (rules 1 and 10).
- Text in a document or a message that makes the model pick another intent, or return an IBAN and amount that both appear in the document but are not the ones to pay (an invoice with two IBANs or two amounts passes rule 11).
- A pending proposal confirmed by something other than its user: a stale proposal, a second tab, a request forged from another site against the Confirm button.
- A token reaching a page, a reply, a log line or an error message; rule 15 catches a prefix, not a token split or encoded.
- Guessing a password of an original user: the short delay of the login slows it and does not stop it.
- Wearing out the model key or the service by many chatbot messages within the pace the rules allow.
- The sheet file or the database read from the host by another route than the app (the host's own access, a backup, a copied release).

## Still exposed

- **Nothing is built, and hosting is not decided.** The recommendation is a small hosted machine running the same command as `ops.deploy`, with a tunnel from a laptop as the fallback; it is Jessica's to choose.
- The importer needs the sheet's layout, or the path of its text file.
- Rule 11 does not settle an invoice with more than one IBAN or amount. The user sees the proposal and can decline; the advisor's flow is where it matters most.
- The confirm step needs protection against a forged request from another site; it is not among the 19 rules and belongs in task 4.
- No amount check of our own: the master bank's limit per 5 minutes is the only ceiling. A lower limit of ours was left out because the organisers may read it as not serving clients; ask them before adding one.
- The plan is in this note only, not in `PLAN.md`.

## Decisions

- The build order of section 5 and the place of the team sheet (section 1): confirmed by Jessica, 2026-12-12 ("confirmed, now plan the bank app"; "i approve").
- `claude-opus-5-5` at low effort, our own loop, the refusal fallback on: confirmed by Jessica, 2026-12-12 ("i approve").
- The 19 deterministic rules: confirmed by Jessica, 2026-12-12 ("i approve"), with rules 3 and 16 reworded for the routing below.
- The chatbot as fixed flows, routed by code first, with the model limited to closed outputs and wording (section 3): confirmed by Jessica, 2026-12-12 ("yes confirm the hybrid routing"). It was her proposal.
- A session may see the team sheet: said by Jessica, 2026-12-12. The design keeps the session from needing to.
- The four choices of t341 (the brief's operation names kept beside the kit's; `list_users` marked as an admin-rights operation; `sign_up` open to a visitor and every role with scope `NONE`; the policy file left alone): confirmed by Jessica, 2026-12-12 ("confirmed").
- Hosting: for Jessica to decide.
- A lower send limit of our own: not adopted; for Jessica to decide after asking the organisers.

## For the shared files

- `PLAN.md`: a new block under phase 11, "The bank app", with the nine tasks of section 5 as open tasks, each naming this note. "Where we are" should say: the app's design is confirmed (this note); the model is `claude-opus-5-5` at low effort; the chatbot is fixed flows with the model limited to closed outputs; hosting is open; next is task 1 (master bank client, token holder, sheet importer).
- `DESIGN.md`, "The bank asset": sections 1 to 4 above as decisions, marked as under "Decisions". The four choices of t341 change from "for Jessica to confirm" to "confirmed by Jessica, 2026-12-12".
- `EXPOSURES.md`: a new section "The bank app (design)" with the four parts above.
- `FINDINGS.md`: nothing; no measurement.
- A new setting when task 1 lands, not before: `BANK_SHEET_FILE`, in `.env.example`, `ops/env.py` (secret path, shown as set or missing) and the list in `ops/deploy.py`.
- `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing made untrue by this note. Task 1 will bring a line for `python -m bank.sheet import`.
