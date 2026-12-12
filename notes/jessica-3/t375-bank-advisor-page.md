# t375: the bank app's advisor page (B9): the ten clients, the choice of the one to act for kept in the session, and a way to stop

## Built or measured

- **Task in `PLAN.md`:** B9 of phase 11, "The bank app".
- **Built:** `bank/pages/advisor.py`:
  - `GET /advisor` (menu link "Choose a client", for the advisor): the clients from `door.clients` (name, username), each with a form to `POST /advisor/choose` carrying `username`, button "Choose <name>"; who is chosen now, with a link to `/account` and a form to `POST /advisor/clear`, button "Stop acting for this client".
  - `POST /advisor/choose`: `door.choose_client(session, username)`, then to `/account`.
  - `POST /advisor/clear`: `door.choose_client(session, None)`, then back to `/advisor`.
- **Proof:** `proof/test_bank_advisor.py`, 9 tests.
- **Reproduce:** `uv run pytest proof/test_bank_advisor.py` (about 3 seconds, no model, no network, the stand-in master bank).

## Result

- 9 tests pass, all on the stand-in, with no model:
  - the advisor sees 10 choose forms, one per client, and none for the admin or the advisor;
  - choosing answers 303 to `/account` and sets the session's `acting_for`; `door.account` then gives that client's balance (10,000.00 for prem2, 1,000.00 for std3);
  - stopping answers 303 to `/advisor`, and the session acts for nobody again;
  - `admin1`, `advisor1`, an unknown name, an empty name, a name with a space and a missing field give 403 and set nothing; a refused choice leaves the earlier one;
  - a client and the admin get 403 on `/advisor`, on choose and on clear, with nothing set and no menu link; a visitor is sent to the login page on all three;
  - a choice without the form token or from another origin is refused;
  - a pending transfer proposal does not survive a choice made on the page;
  - names are escaped, and a client the admin created can be chosen.

## Does not show

- What `/account` shows after the choice: it is another task's page; the redirect and the session are what is tested.
- That every client page acts correctly for the chosen client: each such page proves it for itself.
- Anything about a model: the page uses none.

## Possible attacks

- A username from the form is the one identifier this page hands to the door; the door checks it against the policy and the store. A page that set `acting_for` any other way would be the hole.
- A cross-site POST that makes the advisor choose a client: refused by the origin check and the form token. If it got through, the advisor's next action would land on another client than they believe; the layout shows "for <name>" on every page as the visible check.
- An advisor's stolen session acts for all ten clients: the choice is not confirmed by anything further.
- A client's display name that looks like part of the page ("Choose ..." is the button text): escaped, but a name chosen to mislead is still shown as the button's words.

## Still exposed

- **`door.choose_client(session, None)` asks no policy** (`bank/door.py`). It can only clear the caller's own session's choice and pending proposal, so it is harmless today. This page calls `door.clients` first on `/advisor/clear`, which refuses a client; for the admin the refusal comes from the server's `who="advisor"` check, which the tests cover. If the server's check were ever loosened, the admin could post to `/advisor/clear` with no effect beyond their own session.
- The advisor may act for every client of the bank; there is no list of "this advisor's clients".
- The choice lasts as long as the session (four hours) unless stopped.
- Who is chosen is shown on the page and in the header, but a second tab keeps showing the old client's forms after a new choice; the action then lands on the new client.

## Decisions

- When a client is chosen, the page also shows a link "Open the account of this client" to `/account`: for Jessica to confirm.
- The clients are listed by username: for Jessica to confirm.
- `/advisor/clear` calls `door.clients` before clearing, as a refusal by the door for a non-advisor: for Jessica to confirm. The other way was to rely on the server's check alone.
- Tests beyond the brief's list (the form token, the pending proposal, escaping): for Jessica to confirm.

## For the shared files

- `PLAN.md`: tick B9 (done 2026-12-12, t375). "The proof": 9 more tests (`proof/test_bank_advisor.py`).
- `EXPOSURES.md`: under the bank app, "The advisor's page: `bank/pages/advisor.py` (B9, t375)", the four parts above.
- `DESIGN.md`: the decisions above, as marked.
- A possible later task, for a person to decide: `door.choose_client(session, None)` asks the policy as the other choice does; scope `bank/door.py proof/test_bank_app_core.py`.
- `FINDINGS.md`, `CLAUDE.md` "Commands", `SETUP.md`, `REHEARSAL.md`: nothing.
