# t355: the bank app's login and logout pages (B2): `bank/pages/auth.py`, with 16 tests; the menu's "Log in" link uses a link-only entry because the server refuses a "visitor" page to a logged-in user instead of sending them on

## Built or measured

- **Task in `PLAN.md`:** B2 of phase 11, "The bank app".
- **Built:** `bank/pages/auth.py` and `proof/test_bank_auth.py`.
  - `GET /login`: a form with `username` and `password` and the button "Log in"; someone already logged in is sent to `/account`.
  - `POST /login`: `door.login(username, password)`. Right: the session cookie `sid` (from `app.cookie`) and a redirect to `/account`. Wrong: the form again with "Wrong username or password.", status 401, the typed name kept (escaped), the password never.
  - `POST /logout`: `door.logout(session)`, the cookie cleared, a redirect to `/`.
- **Reproduce:** `uv run pytest proof/test_bank_auth.py` (16 tests, about 6 seconds, no model, no network, stand-in master bank).

## Result

- 16 tests pass, by code and with no model, on the stand-in:
  - the right password opens a session for that user (standard, premium, advisor, admin), sets an HttpOnly, SameSite, Secure cookie and sends the browser to `/account`; the home page then shows the user's name;
  - a wrong password, an unknown name, a missing field and another user's password all give the same 401 page with the same sentence and no session; the page for an unknown name is the page for a wrong password, character for character, but for the name;
  - logging out closes the session in the store: the old cookie, kept by someone else, shows the public page; it ends that session and not the user's other one;
  - a login or logout POST with no Origin, a foreign Origin or a wrong form token is refused with 403 and changes nothing;
  - six failed logins do not lock the user out, and each is in the log;
  - no token, and no password, in any body or header of these pages.

## Does not show

- Anything about `/account`: it is another task's page and did not exist in this folder; the tests stop at the redirect.
- That the delay on failed logins works: the test bank's door sleeps for no time.
- That the answer for an unknown name takes as long as for a wrong password (timing was not measured).
- Anything against the real master bank: logging in does not call it.

## Possible attacks

- Password guessing at the pace the door allows (at most two seconds per try, per username, never locked): the page adds nothing to that.
- Telling a known name from an unknown one by time: the store's check of an unknown name may be faster than a hash check. The page gives the same words and status for both.
- Login from another site into the attacker's own account (so that the victim acts in it): refused by the server's same-site check on every POST; SameSite=Lax on the cookie is the second line.
- A stolen session cookie works until logout or four hours; logout ends it on the server.
- The typed username is put back into the form: it is escaped and cut to 64 characters.

## Still exposed

- **The server (`bank/web.py`) cannot send a logged-in user on from a "visitor" page: it answers "Not allowed".** So `/login` is registered open to anyone and a second, link-only entry with the path `/login?` carries the menu link (it is never served: the server cuts the query off before matching). A setting on `page(...)` for "where a logged-in user is sent" would remove the trick; `/signup` (B3) has the same question.
- A failed login answers 401 without a `WWW-Authenticate` header; browsers show the page as usual.
- A logged-in user who posts another user's name and password to `/login` stays who they were (sent to `/account`); they must log out first.
- No test of the pages over a real socket; `Browser` calls the app directly.

## Decisions

- Status 401 for a failed login, not 200: for Jessica to confirm. The other way was 200 with the same page.
- The link-only entry `/login?` for the menu, so that a logged-in user is sent to `/account` and not shown "Not allowed": for Jessica to confirm. The other way was `who="visitor"` on the page itself and a 403 for a logged-in user.
- `POST /login` while logged in changes nothing and sends to `/account`: for Jessica to confirm. The other way was to close the old session and open the new one.
- The typed username is kept in the form after a failure; the password is not: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B2 (done 2026-12-12, t355). "Where we are": the login and logout pages are in, `uv run pytest proof/test_bank_auth.py` has 16 tests. "The proof": 16 more tests.
- `EXPOSURES.md`: the four parts above under a section for the bank app's pages, "Login and logout: `bank/pages/auth.py` (B2, t355)".
- `DESIGN.md`: the four decisions above, as marked.
- A proposed change to the foundation, not made here (scope `bank/web.py proof/test_bank_app_core.py`): let `page(...)` name where a logged-in user is sent from a "visitor" page, then drop the `/login?` entry.
- `FINDINGS.md`, `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
