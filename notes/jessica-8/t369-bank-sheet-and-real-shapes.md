# t369: the team sheet is imported (B1) and the app now speaks the real master bank's answer shapes; the real master bank serves its admin routes to ANY token of our bank

## Built or measured

- **Task in `PLAN.md`:** B1 of phase 11, "The bank app", and the open unknown "real response shapes" of B0.
- **Built:** `bank/sheet.py`. `python -m bank.sheet import <text file> --out <file>` writes the file the server reads (tokens as they are, passwords as salted hashes, mode 600, its folder 700). `python -m bank.sheet check` asks the master bank who each token is and counts who agrees. Both print counts, line numbers and usernames only.
- **Done with it, on Jessica's laptop:** the sheet (a one-page scan, `master-bank/sheet.pdf`) was read by the session as an image, at Jessica's word. Its text layer is a poor OCR and was not used. The result is `master-bank/sheet.json`; `master-bank/` is now in `.gitignore`. The typed copy was removed.
- **Measured, on the real master bank, GET calls only (about 150, nothing changed, no model, no cost):** every route's field names and label values. `bank/master.py` and `bank/standin.py` were changed to match.
- **Added from what was found:** the master bank's own invoices. `Door.invoices(session)` and `Door.propose_bill(session, invoice_id=None)`; a confirmed payment carries the invoice's id.
- **Added at Jessica's word (2026-12-12):** a scheduled payment, created or changed, is held to the same per-transfer limit as a transfer (200 EUR standard, 2,000 EUR premium), in `bank/door.py`.
- **Reproduce:** `uv run pytest proof/test_bank_sheet.py` (12 tests). The real calls: `uv run python -m bank.sheet check --sheet master-bank/sheet.json` in the main checkout (13 GET calls).

## Result

- **The sheet agrees with the master bank for 12 of 12 users:** each token belongs to the username beside it, with the role beside it. The app was built once from the real master bank in 1.2 seconds: 12 users, 10 with an account and a name from their profile.
- **t369a: the real master bank serves `GET /v1/admin/users` to a standard client's token and to the advisor's token (status 200).** It checks no rights at all inside a bank, admin routes included. Only the read was tried. The stand-in refused these before; it now serves them, so a refusal in the proof can only be our door's.
- **t369b: the shapes.** One role word per user in capitals (STANDARD, PREMIUM, ADVISOR, ADMIN); `/v1/me` holds no username and no name; the name and the category are in the profile; the advisor and the admin have no account and no profile (404); a transaction names its sender by account, not by IBAN; labels are in capitals (ACTIVE, MONTHLY, UNPAID). Our own shapes stay lower case; `bank/master.py` turns them both ways.
- **t369c: what our bank holds at the start.** Each standard client 1,000 EUR, each premium client 10,000 EUR (55,000 EUR in all, as the kit says); per client 3 past transactions, 1 monthly scheduled payment, 1 unpaid invoice at the master bank, 1 document (an identity card, a payslip or a proof of address) whose content is empty.
- The proof: every bank test passes with the new shapes (273 in the `proof/test_bank_*.py` files); 12 new tests. The admin list shows the kit's limit where the master bank gives none.

## Does not show

- **That the passwords were read right.** A token is checked by the master bank; a password is ours alone, and nothing can check it but a person who reads the paper. A misread password locks that user, and the organisers' check, out.
- The answers to writes: a transfer, a sign-up, a new user, an upload, a change. None was made. The stand-in's answers to those follow the pattern of the reads, as a guess.
- That the admin routes take a write from a client's token. Only the list was read.
- What the organisers mean by "the latest invoice" of a client: the master bank's invoice, or an uploaded document. Both are now possible through the door.
- Whether an account id of another bank can be read (the sender's IBAN of money from outside): untried; the client shows nothing then.

## Possible attacks

- **Any token of ours that leaks is an admin token at the master bank.** A standard client's token is enough to list every user and, if writes behave as the read does, to change limits and categories. The token never leaving the server is the whole defence.
- A sheet file that is readable by others, committed, or copied: every token at once. It is ignored by Git and mode 600; the scan beside it holds the passwords in the clear.
- A misread password that happens to be easy to guess: none was seen, and the failure counter stands.
- The sender's-IBAN look-up makes one more read with the receiving user's token for each new sending account: a flood of small transfers from many accounts costs one call each, kept afterwards.

## Still exposed

- **The 12 passwords are unverified: a person compares them with the paper** by logging in as two or three users on the running app.
- **No write has been tried against the real master bank.** The first real transfer, sign-up and upload may show a shape the client does not expect.
- The chatbot's invoice flow (B14) was written for uploaded documents. The original users' documents are empty and their invoices are at the master bank: B14 should use `Door.propose_bill` for "the latest invoice".
- A scheduled payment still has no confirmation step (the limit is now checked): Jessica chose the limit check first, 2026-12-12.
- The scan and the server's file sit in the repository's folder (ignored), not outside it as the design said. Jessica's choice.
- `bank/__main__.py` builds the app with `bank.testing.load_users`: a start-up function that lives in the test helpers.

## Decisions

- The limit check on scheduled payments: confirmed by Jessica 2026-12-12 ("add the limit check to scheduled payments now").
- The sheet is kept in `master-bank/` inside the repository's folder, ignored by Git: confirmed by Jessica 2026-12-12 (she put it there and said the session may read it and decide how to store the data).
- The server's file keeps tokens in the clear and passwords as hashes; the session read the scan as an image: for Jessica to confirm.
- Roles and rights are not stored anywhere new: the role is the sheet's, checked against the master bank at every start (a disagreement stops the start), and the rights are `defence/policy_bank.py`, unchanged: for Jessica to confirm.
- The admin list shows each user's name from our own store, since the master bank's list has none: for Jessica to confirm.
- "The latest invoice" at the master bank is the unpaid one with the latest due date: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B1 (done 2026-12-12, t369). "Where we are": the sheet is imported and agrees 12 of 12; the real shapes are in; no write tried yet. "The proof": 12 more tests.
- `FINDINGS.md`: t369a, t369b, t369c as above, with the command. An item for "Current truths": the real master bank serves admin routes to any token of the bank (read seen; t369a).
- `EXPOSURES.md`: a new section "The sheet importer and the real shapes: `bank/sheet.py` (B1, t369)" with the four parts; an item for "Across everything": a leaked client token is an admin token.
- `DESIGN.md`, "The kit and the bank app": the decisions above as marked; the line that the sheet lives outside the repository now says `master-bank/`, ignored.
- `CLAUDE.md`, "Commands": `uv run python -m bank.sheet import <text file> --out <file>`: for a person or a session Jessica asks; no model, no cost, under a second; prints no secret. `uv run python -m bank.sheet check`: 13 GET calls to the master bank, changes nothing, a few seconds; fine from a session outside a half.
- `targets/bank.py` says the admin routes need an admin token if it says so anywhere: the real master bank does not ask for one (t369a).
- A new task, scope `bank/chat/flows/invoice.py proof/test_bank_chat_invoice.py notes/<session>/`: the chatbot's "pay the latest invoice" through `Door.propose_bill`.
