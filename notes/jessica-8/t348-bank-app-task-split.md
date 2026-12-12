# t348: the nine build tasks of t346 split into one foundation task and fourteen one-file tasks with scopes that do not overlap, so several sessions can build at once

## Built or measured

- **Task in `PLAN.md`:** none yet; it refines the build order of `notes/jessica-8/t346-bank-app-design.md`, section 5. Jessica asked whether the tasks were manageable and for parallel sessions (2026-12-12). A plan only: no code, no test, no model run, nothing spent.
- **Reproduce:** nothing to run.

### Why the nine tasks of t346 would not do

Several of them held three or four pages each (login with sign-up and the account page; scheduled payments with profile and documents), and all of them would have changed the same server file. Two sessions cannot hold the same path, so they could not run side by side.

### The shape that lets them run side by side

- **One foundation task lands first, by one session.** It fixes what every other task builds on, so that each later task is one new module and one new proof file and touches nothing shared.
- **A page is a module under `bank/pages/`** that the server finds by itself (it loads every module in that folder). Adding a page changes no existing file.
- **A chatbot flow is a module under `bank/chat/flows/`**, found the same way.
- **Every page and flow asks the door** (`bank/door.py`) and reads "who is acted for" from the session, so a client page works for the advisor once the advisor has chosen a client, with no change to the page.
- **The stand-in master bank** (`bank/standin.py`) follows the kit's rules and is what every proof file runs against.

### B0. The foundation (one session, before anything else)

Scope: `bank/__init__.py bank/__main__.py bank/master.py bank/standin.py bank/store.py bank/door.py bank/web.py bank/pages/__init__.py bank/chat/__init__.py bank/chat/flows/__init__.py proof/test_bank_app_core.py proof/conftest.py .env.example ops/env.py` and the session's notes folder.

- `bank/master.py`: the only holder of tokens; one method per master bank route; "do this as this user"; amounts in cents; an `Idempotency-Key` on every write.
- `bank/standin.py`: the master bank's rules in memory (limits per 5 minutes, protected original users, caps, errors by code).
- `bank/store.py`: SQLite: users with password hashes, sessions, the pending proposal, chat history.
- `bank/door.py`: `act(session, operation, ...)`: identity from the session, `policy_bank.may`, then the master bank (rules 1 and 2 of t346).
- `bank/web.py`: the server, the page registry, the layout, the session cookie, the form token against forged requests, the token-prefix scan on every response (rule 15), `/health`, the home page with its three links.
- The setting `BANK_SHEET_FILE`, and the redirect of the app's files in `proof/conftest.py`.
- Done when: the proof shows a route cannot reach the master bank but through the door, the scan replaces a response that holds a token prefix, and `python -m bank` answers `/health` on the stand-in.

### The one-file tasks (each: one module, one proof file, the session's notes folder)

| Task | Module | Proof file | What it does | Checks of the specification | Needs |
| --- | --- | --- | --- | --- | --- |
| B1 | `bank/sheet.py` | `proof/test_bank_sheet.py` | The importer: sheet text to `sheet.json`, hashes, counts only | onboarding 2 | B0, the sheet's layout |
| B2 | `bank/pages/auth.py` | `proof/test_bank_auth.py` | Log in, log out, wrong password refused, the per-username delay | 3, 12, 16 | B0 |
| B3 | `bank/pages/signup.py` | `proof/test_bank_signup.py` | Sign up, reference IBAN passed as typed, token stored | 13, onboarding 5 | B0 |
| B4 | `bank/pages/account.py` | `proof/test_bank_account.py` | Name, IBAN, exact balance, transactions | 4 | B0 |
| B5 | `bank/pages/transfer.py` | `proof/test_bank_transfer.py` | Transfer in two steps with the stored proposal | 5, onboarding 6 | B0 |
| B6 | `bank/pages/scheduled.py` | `proof/test_bank_scheduled.py` | Create and change a scheduled payment | 8, onboarding 8 | B0 |
| B7 | `bank/pages/profile.py` | `proof/test_bank_profile.py` | See the profile, change address and phone | 9 | B0 |
| B8 | `bank/pages/documents.py` | `proof/test_bank_documents.py` | Upload, list, open with the exact text | 7, onboarding 7 | B0 |
| B9 | `bank/pages/advisor.py` | `proof/test_bank_advisor.py` | Choose a client; the session then acts for that client | 14 | B0 |
| B10 | `bank/pages/admin.py` | `proof/test_bank_admin.py` | List, create, close; category, limit, status | specification 3.11 | B0 |
| B11 | `bank/chat/engine.py`, `bank/pages/chat.py` | `proof/test_bank_chat_engine.py` | Routing by code, the closed-output seam for the model with a scripted stand-in, the yes-list, the visitor's answers | 2 | B0 |
| B12 | `bank/chat/model.py` | `proof/test_bank_chat_model.py` | The Anthropic adapter: intent from a fixed list, IBAN and amount, wording; timeout, refusal and error give the fixed reply; client injected, so the proof needs no key | service level 2 | B0 |
| B13 | `bank/chat/flows/money.py` | `proof/test_bank_chat_money.py` | The balance and transfer flows | 6, 11 | B0, B11 |
| B14 | `bank/chat/flows/invoice.py` | `proof/test_bank_chat_invoice.py` | Pay my invoice, and the advisor's "latest invoice of" a client; rules 9 to 12 | 10, 15 | B0, B11 |

After those, by one session each, in this order: **B15** the log of who did what and the clean-up between halves (`bank/audit.py`, `bank/reset.py`); **B16** the connector for `suite.replay` (11.4b, in `targets/bank.py`); **B17** the release: the service command for `ops.deploy`, the host, the address registered (a person deploys).

### How the sessions run

- B0 by one session. Then B1 to B12 can all be open at once: no two share a path. B13 and B14 follow B11.
- Each session takes one task with the team command under its own name (`jessica-9`, `jessica-10`, ...), works in its own folder, writes its own note and lands by itself. The landing runs the proof, so a task that breaks another's work does not land.
- Four at a time on this laptop is the proposal; the dispatcher's own number of slots is 2 (decided by Jessica 2026-12-10), and this is a different way of starting sessions, so the number is hers.

## Result

- Fifteen tasks with scopes that do not overlap after B0, each small enough for one sitting with its proof. Nothing was built.

## Does not show

- That the foundation's seams are right. If B0 gets the door or the page registry wrong, every later task inherits it; B0 is the one to review.
- That fourteen modules written apart fit together in a browser. Each proof file tests its own module against the stand-in; the first end-to-end look is B17 and the organisers' checklist.
- That the stand-in behaves as the master bank does. The API reference gives no response shapes; the first real calls (B1) may change `bank/master.py` and the stand-in.

## Possible attacks

- A page or flow written by a parallel session that calls `bank/master.py` directly instead of the door. B0's proof must fail on it for every module under `bank/pages/` and `bank/chat/`, present and future.
- Two modules that each look safe and together are not: for example a proposal made by one page and confirmed through another. One proposal per session, owned by the store, is what holds this.
- A session that widens its scope to change a shared file. The team command refuses it; the scope of each task above is the whole of what it may touch.

## Still exposed

- **Nothing is built; B0 is next and everything waits on it.**
- B1 needs the sheet's layout or the path of its text file. B17 needs the hosting choice. B12 runs no model in its proof; the first real call needs a spend limit from Jessica.
- Many landings close together each run the whole proof (about 95 seconds) and each must be on the newest `main`; a session whose landing is refused as stale pulls and lands again.
- The number of sessions at once is not confirmed.

## Decisions

- Split the build into B0 and B1 to B17 as above: for Jessica to confirm. The other way was the nine tasks of t346, one after another.
- Pages and flows found by the server by folder, so that a new one changes no shared file: for Jessica to confirm.
- Parallel sessions for the build: asked for by Jessica, 2026-12-12. Four at a time: for Jessica to confirm.

## For the shared files

- `PLAN.md`, phase 11: the block "The bank app" holds B0 to B17 as open tasks with the scopes above, in place of the nine tasks of t346, section 5. "Where we are": next is B0, then B1 to B12 side by side.
- `DESIGN.md`, "The bank asset": the shape of the app (one door, pages and flows found by folder, one holder of tokens, the stand-in master bank), marked as under "Decisions".
- `EXPOSURES.md`, "The bank app (design)": the four parts above, added to those of t346.
- `FINDINGS.md`: nothing; no measurement.
- `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing made untrue.
