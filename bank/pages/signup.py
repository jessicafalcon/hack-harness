"""Signing up (task B3).

    GET  /signup   the form: username, password, full name, address, phone, the button "Sign up".
    POST /signup   the door creates a standard client with 0 EUR at the master bank, then the new client is logged
                   in at once and sent to /account. If it cannot be done, the form again with one sentence and what
                   was typed, except the password.

No IBAN is asked for (Jessica, 2026-12-12, after the organisers' answer): a visitor has none before they have an
account. The bank gives the new account its own IBAN, shown on the account page. The reference IBAN the master
bank's sign-up call requires is the bank's own and never appears in a page. What the new client becomes (role,
balance, limit) is not on the form either: the door and the master bank decide it.
"""

from __future__ import annotations

from bank.door import Invalid, MasterError
from bank.web import SORRY, Request, Response, esc, form, page, redirect, render

AFTER_SIGNUP = "/account"
FIELDS = (  # name, label, type, the browser's autocomplete hint, most characters
    ("username", "Username", "text", "username", 32),
    ("password", "Password", "password", "new-password", 128),
    ("display_name", "Full name", "text", "name", 200),
    ("address", "Address", "text", "street-address", 500),
    ("phone", "Phone", "tel", "tel", 64),
)
IBAN_NOTE = "You do not need an IBAN to sign up. Your new account gets its own IBAN from the bank, shown on your account page."


def _form(req: Request, typed: dict[str, str] | None = None, *, notice: str = "", status: int = 200) -> Response:
    typed = typed or {}
    inner = ""
    for name, label, kind, hint, most in FIELDS:
        value = "" if name == "password" else typed.get(name, "")  # the password is never put back into a page
        inner += (f'<label for="{name}">{esc(label)}</label><input id="{name}" name="{name}" type="{kind}" '
                  f'value="{esc(value)}" maxlength="{most}" autocomplete="{hint}" required>')
    body = f"<p>{IBAN_NOTE}</p>" + form(req, "/signup", inner, "Sign up") + '<p>Already a client? <a href="/login">Log in</a></p>'
    return render(req, "Sign up", body, notice=notice, status=status)


@page("GET", "/signup", nav="Sign up", who="visitor")
def show(req: Request) -> Response:
    return _form(req)


@page("POST", "/signup", who="visitor")
def sign_up(req: Request) -> Response:
    typed = {name: req.form.get(name, "") for name, *_ in FIELDS}
    try:
        req.app.door.sign_up(typed["username"], typed["password"], typed["display_name"], typed["address"], typed["phone"])
    except Invalid as e:
        return _form(req, typed, notice=e.message, status=400)
    except MasterError as e:
        return _form(req, typed, notice=SORRY.get(e.code, "The master bank refused. Please try again."), status=400)
    session = req.app.door.login(typed["username"], typed["password"])
    if session is None:  # the account exists; only the login did not happen
        return redirect("/login")
    resp = redirect(AFTER_SIGNUP)
    resp.headers.append(("Set-Cookie", req.app.cookie("sid", session.sid)))
    return resp
