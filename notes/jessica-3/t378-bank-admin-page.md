# t378: the bank app's admin page (B10): the users listed, a user created, category, limit and status changed, a user closed; no money function

## Built or measured

- **Task in `PLAN.md`:** B10 of phase 11, "The bank app".
- **Built:** `bank/pages/admin.py`:
  - `GET /admin/users` (menu link "Users", for the admin): a table from `door.admin_users` (username, name, role, category, status, limit in EUR) and per user four small forms: `POST /admin/users/{username}/category` ("Change category"), `/limit` ("Change limit"), `/status` ("Change status"), `/close` ("Close user"); and a form `POST /admin/users` to create a user ("Create user").
  - The POSTs call `door.admin_create`, `door.admin_set` and `door.admin_close`, then show the list with one sentence: what was done, or the door's `Invalid` message, or the master bank's refusal (status 400).
  - No transfer link or form: the page has no money function.
- **Proof:** `proof/test_bank_admin.py`, 12 tests.
- **Reproduce:** `uv run pytest proof/test_bank_admin.py` (about 5 seconds, no model, no network, the stand-in master bank).

## Result

- 12 tests pass, all on the stand-in, with no model:
  - the list shows the 12 users with their forms and limits (200.00, 2000.00);
  - the page holds no word of money (transfer, IBAN, balance, pay) and its only form actions are logout, create, category, limit, status, close;
  - a created user is in the stand-in with the name, address, phone and category given, can log in through `door.login`, and has 0 EUR; the password is not on the page;
  - a taken or malformed username, an empty password, an unknown category, an empty form and an over-long field give a sentence and create nothing;
  - category, limit and status changes on a created user are in the stand-in (and the role in the store follows the category); the forms then show the new values;
  - a value that is not one of the choices, and an unknown target, change nothing;
  - closing sets the stand-in's status to closed, removes the user from the store, and the login then fails;
  - every function on an original user (a client, the advisor, the admin) shows the `protected` sentence and changes nothing;
  - a standard client, a premium client, the advisor and a client the admin created get 403 on the GET and on every POST, against a created user, an original user and themselves, and nothing changes; a visitor is sent to the login page on every path;
  - a POST without the form token, from another origin or with no origin changes nothing;
  - names are escaped; a username with markup is refused and not echoed.

## Does not show

- That the real master bank's admin routes answer as the stand-in's do (field names, which statuses a refusal has, what "protected" covers); the open point of t352.
- That closing works on a user with money or an active scheduled payment: the stand-in refuses it as `protected`, and the page shows that sentence, which does not say why.
- Anything about a model: the page uses none.

## Possible attacks

- The username in the form's address is the admin's target and comes from the request: the door checks it and asks the policy on every call. A new admin function that took a target without `_admin_target` would be the hole.
- A cross-site POST that makes the admin suspend or close a user: refused by the origin check and the form token, tested here.
- A stolen admin session: can suspend or close every user the admin created, raise a created user's limit and category, and create users with a password of the thief's choosing, then log in as them. It cannot move money from here, and the 12 originals are protected by the master bank, not by us.
- A raised limit or category on a created user is a way to send more per 5 minutes from that user's account, if that account holds money.
- A display name written to mislead in the table: escaped, but shown as written.

## Still exposed

- "Close user" has no second step: one click closes. There is no JavaScript, so a confirmation would be a page of its own.
- The protection of the 12 original users is the master bank's alone; our door would pass the change on.
- The admin sets a new user's password and no change of password exists, so the admin knows it for as long as the user exists.
- The limit field takes any positive amount; there is no ceiling of our own.
- The page lists what the master bank returns; a user known to the master bank and not to our store is listed, and a change to them gives "No such user."
- `bank/web.py` does not URL-decode `req.args`: the page unquotes the username itself.

## Decisions

- No confirmation step before "Close user": for Jessica to confirm. The other way was a page that shows the user and asks once more.
- A create form with an over-long field is refused in the page with one sentence, since `door.admin_create` checks no length; the door is still asked who may first: for Jessica to confirm.
- After every POST the list is shown again with one sentence, and a refusal has status 400: for Jessica to confirm.
- The forms for every user are shown, the originals included, although the master bank refuses those: for Jessica to confirm. The other way was to hide them, which needs the page to know who is an original.

## For the shared files

- `PLAN.md`: tick B10 (done 2026-12-12, t378). "The proof": 12 more tests (`proof/test_bank_admin.py`).
- `EXPOSURES.md`: under the bank app, "The admin's page: `bank/pages/admin.py` (B10, t378)", the four parts above.
- `DESIGN.md`: the decisions above, as marked.
- A possible later task, for a person to decide: length checks in `door.admin_create` as `door.sign_up` has them; scope `bank/door.py proof/test_bank_app_core.py`.
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
