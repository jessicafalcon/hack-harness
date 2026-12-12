# t352: the bank app's foundation (B0): one holder of tokens, a stand-in master bank, the store, the door every page and flow must use, and the server that finds pages by folder. No page beyond the home page yet

## Built or measured

- **Task in `PLAN.md`:** B0 of phase 11, "The bank app".
- **Built,** in a new package `bank/`:
  - `bank/master.py`: `Vault` (the tokens; nothing else reads one; `leaks(text)` says whether a text holds one), `Master` (one method per master bank route, called as a username, answers normalised into our own shapes), `HttpTransport` (the real master bank, 8-second timeout), `load_sheet` (the file the importer will write).
  - `bank/standin.py`: the master bank's rules in memory: no check of rights inside the bank, send limit per 5 minutes, funds, known IBANs, idempotency keys, versions, the caps, the protected original users, admin routes for the admin's token, sign-up for the system token.
  - `bank/store.py`: SQLite: users with password hashes (scrypt), sessions, one pending proposal per session (5 minutes), chat history, failed logins, the log of who did what.
  - `bank/door.py`: identity from the session, `defence/policy_bank.may` on every call, then the master bank as the user acted for. Money leaves only by propose, show, confirm; an invoice's IBAN and amount must both be written in the document; "the latest" document is chosen by code. Also login (slowed per username, never locked), sign-up, profile, documents, scheduled payments, the advisor's choice of client, the admin's functions.
  - `bank/web.py`: `@page`, pages and flows found by folder, the layout and menu by role, the session cookie (HttpOnly, SameSite, Secure), the same-site check and the session's form token on every POST, plain pages for refusals and errors, the token scan on every answer, `/health`, the home page with its three links.
  - `bank/util.py`: IBAN by mod-97, amounts in cents, what code reads in an invoice, what counts as a yes.
  - `bank/testing.py`: `make_bank()` and a browser that keeps cookies, for the proof files of the later tasks.
  - `bank/__main__.py`: `python -m bank` and `python -m bank --standin`.
- **Also changed:** `.env.example` and `ops/env.py` (three settings), `proof/conftest.py` (the proof never reads the real sheet).
- **Reproduce:** `uv run pytest proof/test_bank_app_core.py` (38 tests, about 8 seconds, no model, no network). A local look: `uv run python -m bank --standin`.

## Result

- 38 tests pass, all against the stand-in. What they show, by code and with no model:
  - the stand-in executes any valid token on any user of the bank, so every refusal in the tests is the door's;
  - a visitor has no account operation; a client cannot use the admin's or the advisor's functions, read another client's document or change another's scheduled payment; the admin moves no money and reads no account; the advisor acts only for a client they chose, and cannot choose the admin, the advisor or an unknown name;
  - nothing is sent before the confirmation; what is sent is exactly what was stored, once; a proposal is cancelled on request, expires after 5 minutes, is replaced by a newer one, and does not survive the advisor's change of client;
  - an invoice is paid only with an IBAN and an amount written in it; a document over 20,000 characters is not paid from;
  - a POST without this site as its origin, or without the session's form token, is refused; an answer that holds a token, in its body or a header, is replaced by a plain error and logged; an error shows nothing of itself;
  - a test walks every module under `bank/pages/` and `bank/chat/` and fails if one imports the master bank or the stand-in or reaches for the door's private parts.

## Does not show

- **That it works against the real master bank.** The field names of the stand-in's answers are a guess: the API reference gives none. `bank/master.py` accepts several names per field; the first real call (B1) is where this is found out, and that file is the one place to change.
- That the stand-in's rules are the master bank's in every detail (which statuses a refusal has, how the limit window counts, what a closed user's token answers).
- Anything about a model: no chatbot exists yet, and `App.model` is an empty seat.
- That the server holds under load or slow clients. It is the standard library's threaded server, tried one request at a time.
- That a page written later uses the door correctly. The test catches an import of the master bank, not a page that passes a username from a form to `choose_client` or `admin_set`; those two are checked in the door.

## Possible attacks

- An id from a request used where the session should decide: the door takes none for a client's own operations, but `document`, `scheduled_change`, `choose_client` and the admin's target take one and check it; a new method that takes one without a check would be the hole.
- The token scan looks for the exact tokens and for the prefix followed by eight token characters. A token split across two places, encoded, or cut short passes it.
- A person's own document that holds something shaped like a token makes its page a plain error: a small way to break one's own page, not another's.
- The same-site check trusts the `Host` header against `Origin`; behind a proxy that rewrites `Host`, a check that should pass fails (service), not the reverse.
- The login is slowed by at most two seconds per try and never locked, so passwords can be tried at the pace the rules of the game allow.
- A session lasts four hours and is not bound to anything but its cookie.
- The yes-list: a short message that starts with a yes-word and holds no digit confirms, whatever else its three other words say. It can only send the stored proposal.

## Still exposed

- **No page exists but the home page: B1 to B14 build them, side by side.** `python -m bank` needs the sheet file B1 writes.
- The real master bank's response shapes are unknown until B1's first call.
- Listing scheduled payments is authorised as `list_transactions`, and listing the advisor's clients as `get_iban` per client: the catalogue has no operation of its own for either.
- `document_add` sends the type `invoice` for every upload; the kit does not list the allowed values.
- The log of who did what is a table in our own database with no command to read it yet (B15).
- No amount check of our own beyond "one transfer is at most the role's limit"; the master bank's window is the ceiling.

## Decisions

- The door holds the money rules (propose, show, confirm; the invoice check) and not only the permission check, so that a page or flow cannot get them wrong: for Jessica to confirm. The other way was a thin door and the rules in each page.
- Pages see `MasterError` and the door's `Denied` and `Invalid`; the server turns each into a plain page if the page does not catch it: for Jessica to confirm.
- `bank/util.py` and `bank/testing.py` were added to the files t348 listed for B0 (the scope taken was `bank/`): for Jessica to confirm.
- Three settings, not one: `BANK_SHEET_FILE`, `BANK_DB_FILE`, `BANK_MASTER_URL`, all shown as plain paths by `ops.env`: for Jessica to confirm.
- The bank's name on its pages is "Tufi Bank" (the team's name on the portal): for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B0 (done 2026-12-12, t352). "Where we are": the foundation is in; `uv run pytest proof/test_bank_app_core.py` has 38 tests; next are B1 to B12 side by side. "The proof": 38 more tests than at t348, to be counted on `main`.
- `DESIGN.md`, "The kit and the bank app": the five decisions above, as marked.
- `EXPOSURES.md`: a new section "The bank app's foundation: `bank/` (B0, t352)" with the four parts above.
- `FINDINGS.md`: nothing; no measurement beyond the proof.
- `CLAUDE.md`, "Commands", two new lines:
  - `uv run python -m bank --standin`: the bank on the stand-in master bank in memory, on 127.0.0.1 and `PORT` (default 8700); no network, no real token, no model, no cost; runs until stopped. Fine from a session, in the background, and the session stops it.
  - `uv run python -m bank`: the bank on the real master bank, with the team sheet `BANK_SHEET_FILE` names. For a person in their own terminal only: it uses the real tokens.
- `ops/deploy.py`: `BANK_SHEET_FILE`, `BANK_DB_FILE` and `BANK_MASTER_URL` must reach every release; that is B17's change.
- `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
