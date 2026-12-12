# t356: the bank app's profile page (B7): name, address and phone shown, address and phone changed through the door, the name not changeable

## Built or measured

- **Task in `PLAN.md`:** B7 of phase 11, "The bank app".
- **Built:** `bank/pages/profile.py`: `GET /profile` (menu link "Profile", for a client and for the advisor acting for a chosen client) shows the name, address and phone from `door.profile`, and a form with `address` and `phone` filled in, button "Save profile". `POST /profile` calls `door.profile_change(session, address=, phone=)` and shows "Profile saved." with the new values; an `Invalid` or a refusal of the master bank is shown as one sentence above the form, with what was typed kept in the form.
- **Proof:** `proof/test_bank_profile.py`, 8 tests.
- **Reproduce:** `uv run pytest proof/test_bank_profile.py` (about 2 seconds, no model, no network, the stand-in master bank).

## Result

- 8 tests pass, all on the stand-in, with no model:
  - a new address and phone are in the stand-in and on the page;
  - posting `display_name`, `name`, `username` or `user_id` with the form changes no name and nobody else's profile;
  - an empty or blank address or phone, a missing field, or an address over 500 characters gives the door's sentence with status 400 and changes nothing;
  - a visitor is sent to the login page on GET and POST; the admin gets 403 on both and has no menu link;
  - a POST without the session's form token or from another origin changes nothing;
  - values are escaped in the table and in the form's `value` attributes, also what was typed and refused;
  - the advisor with no client chosen gets "Choose a client first."; with a client chosen, the change lands on that client only.

## Does not show

- That the real master bank's profile answer has the field names the stand-in has (the open point of t352).
- That the real master bank accepts every address or phone the door lets through (the door checks only non-empty and length).
- Anything about a model: the page uses none.

## Possible attacks

- A stored value that holds markup: shown escaped here; another page that shows the address or phone must escape it too.
- An address or phone shaped like a token makes this user's own profile page a plain error (the server's token scan): a user can break their own page, not another's.
- A cross-site POST: refused by the server's origin check and form token (tested here once more for this path).
- A changed phone or address is not confirmed by a second step: whoever holds the session (or the advisor for a chosen client) changes it at once.

## Still exposed

- The form always sends both fields; there is no way to change only one without the other being re-sent as shown (a stale tab overwrites a newer value of the other field).
- No format check on the phone number beyond non-empty and 64 characters.
- The name cannot be changed by anyone through the app (the admin's pages have no profile function either).

## Decisions

- A refused change shows the form again with status 400, the sentence and what was typed, not the server's general "That did not work" page: for Jessica to confirm.
- Typed values are stripped of spaces at both ends before they go to the door: for Jessica to confirm.
- A test for the advisor acting for a chosen client was added beyond the list in the brief: for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B7 (done 2026-12-12, t356). "The proof": 8 more tests (`proof/test_bank_profile.py`).
- `EXPOSURES.md`: under the bank app, "The profile page: `bank/pages/profile.py` (B7, t356)", the four parts above.
- `DESIGN.md`: the three decisions above, as marked.
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
