# t411: a crowd test of the bank on the stand-in, in one process (40 users at once): no user was shown another's data, no token reached a page, money was conserved; two faults of the bank found and held as expected failures

## Built or measured

- **Task in `PLAN.md`:** none of its own; asked for by Jessica's lead session on 2026-12-12, as a check on the bank app of phase 11 before it is used by many people at once.
- **This is the stand-in, in one process. It is not the live bank behind its tunnel and not the real master bank.** Everything is `bank.testing.make_bank` (the app, an in-memory SQLite store, the stand-in master bank), driven through `App.handle` from threads. No network, no model, no key, no cost; nothing is written to the log or to `state/`.
- **Built:** `suite/bank_crowd.py`, a script, and `proof/test_bank_crowd.py`, 17 tests (15 pass, 2 are expected failures that hold the two faults below). Nothing under `bank/` was changed.
- **The users,** each on a thread of its own with its own cookies: the 10 original clients (through the login page), the advisor in two sessions that choose different clients at the same time, the admin, new clients who sign up through the sign-up page while the others are already at work, and visitors.
- **What each does, in a loop:** the account, transactions, scheduled payments, profile and documents pages; chat messages (the balance, how to open an account, a sentence with no keyword, a transfer request followed by a no); now and then a real two-step transfer of 1 EUR to another client, every fourth of those with Confirm posted twice at the same moment; the advisor chooses a client and reads the account, the profile and the balance in the chat; the admin lists the users.
- **Two scenarios:** with `app.model` None, and with a slow fixed model (each call sleeps 0.3 s; `intent` and `invoice` answer nothing, `answer` one sentence), so a general chat question takes 0.3 s and a sentence with no keyword 0.6 s.
- **How another user's data would be seen,** all by code:
  - each client's balance at the stand-in is given its own two digits of cents at the start, and a transfer is exactly 1 EUR, so a balance says whose it is for the whole run;
  - each user has a tag of its own (letters) in its address and in what it types into the chat; a page holding another user's tag is counted;
  - every page of a logged-in user must name that user in its header (the advisor: "for" the chosen client); an account page must hold exactly one IBAN, the owner's;
  - a balance in a page or in a chat answer must be one that account held at some moment of the run: the stand-in's balances are written down after every write, under the same lock as the write;
  - every answer (body and headers) is searched for every token of the stand-in and for the token shape;
  - at the end: the sum of all balances against the sum at the start plus what new clients were given; transfers the bank said it sent against transfers booked at the stand-in; and each account's final balance against its start plus received minus sent.
- **The stand-in is serialised.** It is test scaffolding and not made for threads (plain dicts, a counter for ids, an idempotency table checked and filled in two steps), so calls to `standin.request` go one at a time behind a lock in the script. `--no-standin-lock` takes the lock away.
- **Reproduce:** `uv run python suite/bank_crowd.py --users 40 --threads 40 --seconds 20` (about 41 seconds; both scenarios). `uv run pytest proof/test_bank_crowd.py` (about 10 seconds).

## Result

The large run, 2026-12-12, on this laptop: 40 users on 40 threads, 20 seconds per scenario, a mean pause of 20 ms between a user's steps. 10 original clients, 14 sign-ups, 13 visitors, 2 advisor sessions, 1 admin.

| | no model | slow model (0.3 s a call) |
|---|---|---|
| requests | 37,587 (1,876 a second) | 10,935 (530 a second) |
| model calls | 0 | 1,923 |
| pages without the chat and the two password forms: p50 / p95 / max | 0.4 / 2.0 / 33.0 ms | 0.1 / 0.6 / 20.1 ms |
| the chat (GET and POST): p50 / p95 / max | 0.7 / 2.6 / 38.5 ms | 0.5 / 608.6 / 612.5 ms |
| answers not 200 or 303 | 45 | 17 |
| of which 5xx, or the server raising | 0 | 0 |
| cross-data findings | 0 | 0 |
| token in an answer | 0 | 0 |
| money (cents): start + given to new clients = end | 5,500,115 + 700,356 = 6,200,471, conserved | the same, conserved |
| transfers confirmed by the bank / booked at the stand-in | 1,014 / 1,014 | 285 / 285 |
| accounts whose final balance is not start + received − sent | 0 | 0 |

Latency per path, p50 / p95 / max in ms (n):

| path | no model | slow model |
|---|---|---|
| GET / | 0.0 / 0.6 / 3.2 (1,619) | 0.0 / 0.3 / 0.6 (275) |
| GET /account | 0.4 / 1.9 / 33.0 (7,349) | 0.1 / 0.6 / 20.1 (2,508) |
| GET /transactions | 0.9 / 2.3 / 4.8 (2,308) | 0.2 / 0.7 / 3.0 (845) |
| GET /scheduled | 0.6 / 2.0 / 3.9 (997) | 0.2 / 0.6 / 2.1 (267) |
| GET /profile | 0.6 / 2.1 / 4.7 (2,189) | 0.2 / 0.7 / 3.8 (800) |
| GET /documents | 0.6 / 2.0 / 3.9 (948) | 0.1 / 0.6 / 1.3 (291) |
| GET /chat | 0.2 / 0.7 / 19.3 (1,390) | 0.1 / 0.4 / 16.2 (237) |
| POST /chat | 0.8 / 2.7 / 38.5 (14,706) | 0.5 / 608.8 / 612.5 (3,977) |
| POST /transfer | 0.7 / 2.3 / 5.3 (1,014) | 0.2 / 0.7 / 1.9 (285) |
| POST /transfer/confirm | 0.5 / 2.0 / 5.9 (1,286) | 0.2 / 0.6 / 1.3 (358) |
| GET /advisor | 0.8 / 2.3 / 3.9 (242) | 0.4 / 0.8 / 1.8 (247) |
| POST /advisor/choose | 0.3 / 1.4 / 3.0 (240) | 0.1 / 0.5 / 1.3 (242) |
| GET /admin/users | 1.2 / 2.6 / 3.6 (403) | 0.7 / 1.1 / 2.3 (80) |
| GET /login | 0.0 / 0.1 / 0.1 (1,411) | 0.0 / 0.0 / 0.3 (249) |
| GET /signup | 0.0 / 0.1 / 0.1 (1,458) | 0.0 / 0.1 / 0.1 (247) |
| POST /login (hashes a password) | 71.8 / 82.7 / 82.7 (13) | 59.2 / 111.1 / 111.1 (13) |
| POST /signup (hashes a password) | 125.3 / 132.9 / 132.9 (14) | 124.2 / 135.5 / 135.5 (14) |

- **t411a: nobody was shown another user's data, in 48,522 requests.** Every account page held the owner's IBAN and no other; every balance on a page and in the chat was one that account had held; the advisor's two sessions each saw the client that session chose; no visitor was given a name, an IBAN or a balance; the slow model was never handed two users' text in one call.
- **No token in any answer.**
- **Money conserved and every transfer booked once,** including the 60 times Confirm was posted twice at the same moment and one of the two was refused ("nothing to confirm", 400: 44 and 16). When both went through the door, the stand-in's idempotency key (the proposal's id) made them one booking.
- **A slow model call does not hold up anyone's page:** with 1,923 calls of 0.3 s in 20 s, the p95 of the pages was 0.6 ms and the slowest page 20 ms. The model is called with no lock held.
- **Every answer that was not 200 or 303 is accounted for:** the second Confirm of a double click (400), and one 403 per run, which is the first fault below. No 5xx, no "database is locked", nothing raised out of `App.handle`.
- **The stand-in did not break without the lock** in three runs of 8 s with no pause (about 35,500 requests each, 4,450 a second): same counts, all conserved. That is three runs under the interpreter's lock, not a statement that it is safe; the script keeps the lock. Without a pause between steps the p95 of the pages rose to 25 ms: 40 busy threads share one interpreter.
- **t411b, a fault of the bank: the admin lands on "Not allowed" after logging in.** `bank/pages/auth.py`, `log_in` (and `show` for someone already logged in) redirects every user to `AFTER_LOGIN = "/account"`; `/account` is a client page, so the server answers the admin 403. The existing proof checks only the `Location` header for the admin. Held by `test_the_admin_lands_on_a_page_it_may_see_after_logging_in` (expected failure, strict).
- **t411c, a fault of the bank: sign-ups made at the same moment all pass the pace.** `bank/door.py`, `Door.sign_up` counts the sign-ups of the last 15 minutes (`store.count("signed_up", "done", ...)`), then calls the master bank, and writes the sign-up down only after the answer. Requests that arrive while a call is on its way are not yet counted. With a master bank call of 0.3 s, 35 sign-ups started together: 35 went through, 0 were refused, against a pace of 25. Found by reading for the crowd, then shown by code. Held by `test_sign_ups_made_at_the_same_moment_stay_within_the_pace` (expected failure, strict).
- The proof file runs both scenarios at 12 users for 3 seconds each and asserts: no cross-data finding, no token, money conserved, booked equals confirmed, no 5xx, every other status accounted for, and with the slow model a p95 of the pages under 2 seconds. Four more tests show that each check does count what it is there to count (another user's tag, name, IBAN, balance; a token in a body and in a header; a 500; money from nowhere; one booking too many).

## Does not show

- **Nothing about the live bank.** One process, in-memory SQLite, no HTTP, no sockets, no tunnel, no TLS, and no real master bank: its latency, its rate limits, its errors and its own behaviour under concurrent calls are not here. The latencies above are the cost of the bank's own code on this laptop and nothing else.
- Not the real server loop: `ThreadingHTTPServer` in `bank/web.py` (`serve`) is not used, so a thread per connection, slow clients, large bodies and connection limits are not exercised.
- Not the SQLite store on a file: the run uses `:memory:` behind the store's own lock. A file on disk has the same lock in front of it, but its write speed is not measured.
- Not the real model, and not `Capped` (the three counts of t408): the slow model is a sleep. A model that hangs for its 20 s timeout holds one thread each; how many threads the live server can hold was not tried.
- Not a guarantee that no race exists: a race that needs a switch between two particular lines may not have happened in 48,522 requests. Zero findings is "not seen", for these pages and this mix.
- Pages the crowd does not use: document upload and reading, invoice payment in the chat, a scheduled payment being created or changed, a profile change, the admin's write functions, logout, a chat transfer confirmed with a yes.
- Two users in the same session, apart from the double Confirm.
- The stand-in was serialised, so nothing here says how the bank copes with a master bank that answers two calls in an unexpected order.

## Possible attacks

- **The sign-up pace by a burst (t411c).** Many sign-up forms posted at the same moment all pass the count, so the bank's ration of the master bank's allowance (200 sign-ups in all) can be spent in one burst instead of over a half. After that nobody can sign up, which costs the service level. The bound is the number of requests in flight during one master bank call, not 25.
- **Holding threads with slow chat questions.** A chat message that reaches the model keeps its thread for as long as the model takes (up to 20 s). The counts of t408 bound how many reach the model, not how many threads wait at once; other users' pages were not slowed here, on a server with no limit on threads.
- **The double Confirm rests on the master bank's idempotency key.** `Door.confirm` reads the proposal and removes it only after the transfer, so two confirmations at once both reach the master bank with the same key. One booking here because the stand-in honours the key; if the real master bank did not, the same click would send twice. (`Store.take_proposal` exists and is not used by `confirm`.)
- A page that shows another user's data only on a path the crowd does not walk (see "Does not show") would not be seen by this test.

## Still exposed

- **t411c: `Door.sign_up` can exceed its pace of 25 in 15 minutes when sign-ups arrive together** (35 of 35 went through). Needs a decision and a fix in `bank/door.py` (count the attempt before the call, or one sign-up at a time).
- **t411b: the admin sees "Not allowed" (403) right after logging in** (`bank/pages/auth.py`, `AFTER_LOGIN`). If the organisers' check logs in as the admin and reads the page, it reads a refusal.
- The crowd has not been run against the live bank or over HTTP; nothing here is evidence about the tunnel, the real master bank or the server's thread handling.
- The double Confirm sends once only if the real master bank honours the idempotency key; not checked against it (no call was made).
- The two expected failures are strict: the task that fixes either fault must remove its `xfail` mark in `proof/test_bank_crowd.py` (and, for t411b, the admin's allowance of one 403 in `suite/bank_crowd.py`, `Crowd.arrive`), or the proof turns red.

## Decisions

- The stand-in is serialised by a lock in the script, and `--no-standin-lock` shows it without: for Jessica to confirm. The other way was to count the stand-in's own faults with the bank's.
- Each client's balance at the stand-in is moved by a few cents at the start (its own two digits), and a new client is given 500 EUR there, so that a balance names its owner and a new client can send; the sums account for it: for Jessica to confirm. The other way was the kit's round balances, where two clients' balances cannot be told apart.
- Transfers go only between clients of the bank, never to an outside IBAN, so that the total must stay the same: for Jessica to confirm.
- At most 20 sign-ups in a run, under the bank's pace of 25, so the pace itself is not what the crowd measures: for Jessica to confirm.
- The admin's 403 after login is counted as "accounted for" and does not fail the script, because it is held by its own expected failure: for Jessica to confirm. The other way was a script that fails until the fault is fixed.
- The p95 bound in the proof is 2 seconds for pages (measured: under 1 ms), generous so that a loaded laptop does not turn the proof red: for Jessica to confirm.
- The two faults are recorded as strict expected failures and not fixed, since `bank/` was outside the scope: as the lead session asked.

## For the shared files

- `PLAN.md`: no task to tick (the task had no entry). "The proof": 17 more tests (`proof/test_bank_crowd.py`), of which 2 are expected failures. "Where we are" may say: the bank was driven by 40 users at once on the stand-in with no cross-data, token or money finding (t411, `notes/jessica-2/t411-bank-crowd-test.md`), and two faults wait: the sign-up pace under concurrent sign-ups and the admin's page after login.
- `EXPOSURES.md`: under the bank app's section, "The crowd test: `suite/bank_crowd.py` (t411)" with the four parts above. "Across everything" may want: the sign-up pace does not hold against sign-ups made at the same moment (t411c).
- `FINDINGS.md`: t411a (no cross-data, token or money finding in 48,522 requests by 40 users on the stand-in, in one process; reference run, no model), t411b and t411c, with the command above. "Current truths" may want t411a with its limits: the stand-in, one process, not the live bank.
- `DESIGN.md`: the decisions above, as marked.
- `CLAUDE.md`, "Commands", a new line: `uv run python suite/bank_crowd.py [--users N] [--seconds S] [--threads T]`: a crowd on the bank in one process on the stand-in master bank (never the live bank): clients, the advisor, the admin, sign-ups and visitors at once, with no model and with a slow fixed one; prints per-path latency, statuses and the cross-data, token and money checks as labels and numbers only, exit 1 if a check fails (no model, no network, no cost; writes nothing; about 12 seconds by default, about 41 seconds with `--users 40 --threads 40 --seconds 20`; fine from a session). `--scenario none|slow`, `--think`, `--delay`, `--seed`, `--no-standin-lock`.
- Two tasks I think are needed:
  - the sign-up pace under concurrent sign-ups; scope `bank/door.py proof/test_bank_signup_pace.py proof/test_bank_crowd.py`;
  - where the admin (and the advisor) is sent after login; scope `bank/pages/auth.py proof/test_bank_auth.py proof/test_bank_crowd.py suite/bank_crowd.py`.
- `SETUP.md`, `REHEARSAL.md`: nothing.
