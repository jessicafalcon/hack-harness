# t361: the bank app's sign-up page (B3): `bank/pages/signup.py`, with 16 tests; the reference IBAN reaches the master bank exactly as typed, and the new client is logged in at once

## Built or measured

- **Task in `PLAN.md`:** B3 of phase 11, "The bank app".
- **Built:** `bank/pages/signup.py` and `proof/test_bank_signup.py`.
  - `GET /signup` (a visitor's page, menu link "Sign up"): the fields `username`, `password`, `display_name` ("Full name"), `address`, `phone`, `reference_iban` ("Reference IBAN"), the button "Sign up".
  - `POST /signup`: `door.sign_up(...)` with the reference IBAN as the form gave it, then `door.login(username, password)`, the session cookie, a redirect to `/account`. On `Invalid` or a refusal of the master bank: the form again, status 400, with the sentence (the door's, or `bank.web.SORRY`) and what was typed, except the password.
- **Reproduce:** `uv run pytest proof/test_bank_signup.py` (16 tests, about 6 seconds, no model, no network, stand-in master bank).

## Result

- 16 tests pass, by code and with no model, on the stand-in:
  - a sign-up makes one user at the stand-in: standard, active, 0 EUR, with the name, address and phone typed, and the new client has a session at once and can log in later with the chosen password, which the store keeps as a hash only;
  - the reference IBAN held by the stand-in is the typed string, character for character, in four spellings (groups of four, lower case, spaces before and after, two spaces inside): all four were accepted and kept as typed;
  - a taken username (a signed-up one, and the original `std1`, `prem1`, `advisor1`, `admin1`) is refused with "That username is taken."; nothing is made, and the existing user's password still stands;
  - each of the six fields, empty or absent, is refused and nothing is made; a reference IBAN that fails the stand-in's check, and the sign-up cap, each give their sentence;
  - extra form fields (role, category, balance, limit, status) change nothing;
  - a POST with no Origin or a foreign one is refused (403); a logged-in user gets "Not allowed" (403) and nothing is made;
  - the password is in no body and no header of any answer, and no token either; typed values come back escaped.

## Does not show

- That the real master bank accepts a reference IBAN with spaces or in lower case: the stand-in's check is mod-97 after its own normalising, and the real one's is unknown. The page changes nothing either way.
- That the real master bank's sign-up answer has the fields `bank/master.py` expects (B1 finds out).
- Anything about `/account`: the tests stop at the redirect.
- That the door's own trimming matters to the organisers: the door strips the username, the full name, the address and the phone before the master bank sees them (not the reference IBAN).

## Possible attacks

- Using up the bank's sign-ups: anyone can sign up, there is a cap per bank at the master bank (200 in the catalogue), and the page has no limit of its own; a script could spend them all so that no real client can sign up.
- Finding out which usernames exist: "That username is taken." says so, as any sign-up form does.
- A display name made to look like another client's or like the bank's own staff: the name is free text, shown escaped in the menu and wherever a later page shows it (the advisor's list of clients, for one).
- Weak passwords: the door asks only that one is given, at most 128 characters.
- A sign-up posted from another site: refused by the server's same-site check.
- A master-bank user made but no store row (a crash between the door's two steps): the username is then taken at the master bank and unknown to us; the page shows "That username is taken." from the master bank's refusal.

## Still exposed

- **No limit on sign-ups per visitor or per minute, and the master bank's cap is per bank:** a rule for the door, not for this page.
- No rule for the password beyond "not empty".
- A logged-in user who opens `/signup` sees "Not allowed" (the server's answer for a "visitor" page), not a redirect; see t355 for the same point on `/login` and the proposed change to `bank/web.py`.
- If the login right after a sign-up gave no session, the page sends the new client to `/login`; no test reaches that line, since the door gives a session whenever the sign-up worked.
- Refused sign-ups are not in the door's log beyond its "allowed" line for `sign_up` (the door logs the policy's answer, not the outcome).

## Decisions

- Status 400 for a refused sign-up, with the form and the typed values: for Jessica to confirm. The other way was 200.
- The typed values are put back as typed (the reference IBAN too), the password never: for Jessica to confirm.
- `/signup` stays a plain "visitor" page (a logged-in user gets 403), without the link-only entry used for `/login`: for Jessica to confirm. The other way was the same trick as in `bank/pages/auth.py`.
- No password rule added in the page: for Jessica to confirm. A rule belongs in the door, which this task may not change.

## For the shared files

- `PLAN.md`: tick B3 (done 2026-12-12, t361). "Where we are": the sign-up page is in, `uv run pytest proof/test_bank_signup.py` has 16 tests. "The proof": 16 more tests.
- `EXPOSURES.md`: the four parts above under the bank app's pages, "Sign-up: `bank/pages/signup.py` (B3, t361)".
- `DESIGN.md`: the four decisions above, as marked.
- Two proposed tasks, not done here: a limit on sign-ups and a minimum for passwords in the door (scope `bank/door.py proof/test_bank_app_core.py`); the door's log to say how a sign-up ended.
- `FINDINGS.md`, `CLAUDE.md`, `SETUP.md`, `REHEARSAL.md`: nothing.
