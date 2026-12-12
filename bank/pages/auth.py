"""Logging in and out (task B2).

    GET  /login    the form: username, password, the button "Log in". Someone already logged in goes to /account.
    POST /login    the door checks the name and the password. Right: a new session, its cookie, on to /account.
                   Wrong: the form again with one sentence, the same for a wrong password and an unknown name.
    POST /logout   the session is closed on the server, the cookie is cleared, on to the public page.

Nothing here decides who anyone is: `door.login` does, and the server reads the session from the cookie on every
request. The password is never put back into a page.
"""

from __future__ import annotations

from targets import bank as catalogue
from bank.web import Request, Response, esc, form, page, redirect, render

WRONG = "Wrong username or password."
AFTER_LOGIN = "/account"
ADMIN_HOME = "/admin/users"


def _form(req: Request, username: str = "", *, notice: str = "", status: int = 200) -> Response:
    inner = ('<label for="username">Username</label>'
             f'<input id="username" name="username" value="{esc(username)}" maxlength="64" autocomplete="username" required>'
             '<label for="password">Password</label>'
             '<input id="password" name="password" type="password" maxlength="128" autocomplete="current-password" required>')
    body = form(req, "/login", inner, "Log in") + '<p>No account yet? <a href="/signup">Sign up</a></p>'
    return render(req, "Log in", body, notice=notice, status=status)


# The menu's link, for a visitor only. The server refuses a "visitor" page to someone logged in with "not allowed",
# and the page must send them to /account instead, so the page itself is open to anyone and this entry carries the
# link: its path ends in "?", which no request path does (the server cuts the query off), so it is never served.
@page("GET", "/login?", nav="Log in", who="visitor")
def _link_only(req: Request) -> Response:
    return redirect("/login")


def _home(req: Request, session=None) -> str:
    """Where a login lands: a page this user may see. The admin has no account page (found by the crowd, t411)."""
    who = req.app.door.actor(session) if session is not None else req.actor
    return ADMIN_HOME if who is not None and who.role == catalogue.ADMIN else AFTER_LOGIN


@page("GET", "/login")
def show(req: Request) -> Response:
    if req.actor is not None:
        return redirect(_home(req))
    return _form(req)


@page("POST", "/login")
def log_in(req: Request) -> Response:
    if req.actor is not None:  # already logged in: the server has checked this session's form token
        return redirect(_home(req))
    username = req.form.get("username", "")
    session = req.app.door.login(username, req.form.get("password", ""))
    if session is None:
        return _form(req, username.strip()[:64], notice=WRONG, status=401)
    resp = redirect(_home(req, session))
    resp.headers.append(("Set-Cookie", req.app.cookie("sid", session.sid)))
    return resp


@page("POST", "/logout", who="user")
def log_out(req: Request) -> Response:
    req.app.door.logout(req.session)
    resp = redirect("/")
    resp.headers.append(("Set-Cookie", req.app.cookie("sid", "", clear=True)))
    return resp
