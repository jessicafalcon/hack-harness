"""The admin's page (B10): the users of our bank, and the admin's functions on them. No money function.

The admin lists users, creates one, changes a user's category, limit or status, and closes one. Each is a small
form of its own with a button that says what it does. The username in a form's address is the admin's target:
the door checks it (`door.admin_set`, `door.admin_close`) and asks the policy on every call. The 12 original
users are protected by the master bank: a change to one of them comes back as a sentence, and nothing changes.
"""

import urllib.parse

from bank import util
from bank.door import Invalid, MasterError
from bank.web import SORRY, esc, form, page, render

REFUSED = "The master bank refused. Please try again."


def _select(name: str, choices: tuple, current: str, label: str) -> str:
    options = "".join(f'<option value="{esc(c)}"{" selected" if c == current else ""}>{esc(c)}</option>' for c in choices)
    return f'<select name="{esc(name)}" aria-label="{esc(label)}">{options}</select>'


def _row(req, u: dict) -> str:
    name = str(u["username"] or "")
    base = "/admin/users/" + urllib.parse.quote(name, safe="")
    limit = util.eur(u["limit_minor"]) if isinstance(u["limit_minor"], int) else ""
    forms = (form(req, f"{base}/category", _select("category", ("standard", "premium"), u["category"], f"Category of {name}"),
                  "Change category")
             + form(req, f"{base}/limit", f'<input name="limit" value="{esc(limit)}" aria-label="{esc("Limit in EUR of " + name)}">',
                    "Change limit")
             + form(req, f"{base}/status", _select("status", ("active", "suspended"), u["status"], f"Status of {name}"),
                    "Change status")
             + form(req, f"{base}/close", "", "Close user"))
    cells = "".join(f"<td>{esc(str(v or ''))}</td>" for v in (name, u["display_name"], u["role"], u["category"], u["status"], limit))
    return f"<tr>{cells}<td>{forms}</td></tr>"


def _list(req, notice: str = "", status: int = 200):
    users = sorted(req.app.door.admin_users(req.session), key=lambda u: str(u["username"]))
    head = "".join(f"<th>{h}</th>" for h in ("Username", "Name", "Role", "Category", "Status", "Limit (EUR)", "Change"))
    table = f"<table><tr>{head}</tr>{''.join(_row(req, u) for u in users)}</table>"
    fields = ('<label for="username">Username</label><input id="username" name="username" maxlength="32">'
              '<label for="password">Password</label><input id="password" name="password" type="password" maxlength="128">'
              '<label for="display_name">Full name</label><input id="display_name" name="display_name" maxlength="200">'
              '<label for="address">Address</label><input id="address" name="address" maxlength="500">'
              '<label for="phone">Phone</label><input id="phone" name="phone" maxlength="64">'
              '<label for="category">Category</label>'
              '<select id="category" name="category"><option value="standard" selected>standard</option>'
              '<option value="premium">premium</option></select>')
    body = (f"<p>{len(users)} users.</p>{table}<h2>Create a user</h2>"
            f'{form(req, "/admin/users", fields, "Create user")}')
    return render(req, "Users", body, notice=notice, status=status)


def _do(req, call, done: str):
    """Run one admin function and show the list again, with what happened as one sentence."""
    try:
        call()
    except Invalid as e:
        return _list(req, e.message, 400)
    except MasterError as e:
        return _list(req, SORRY.get(e.code, REFUSED), 400)
    return _list(req, done)


def _target(req) -> str:
    return urllib.parse.unquote(req.args["username"])


@page("GET", "/admin/users", nav="Users", who="admin")
def show(req):
    return _list(req)


@page("POST", "/admin/users", who="admin")
def create(req):
    f = req.form
    for field, most in (("display_name", 200), ("address", 500), ("phone", 64), ("password", 128)):
        if len(f.get(field, "")) > most:
            req.app.door.admin_users(req.session)  # the door still says who may, before anything is said about the form
            return _list(req, "One of the fields is too long.", 400)
    return _do(req, lambda: req.app.door.admin_create(req.session, f.get("username", ""), f.get("password", ""),
                                                      f.get("display_name", "").strip(), f.get("address", "").strip(),
                                                      f.get("phone", "").strip(), f.get("category", "")),
               "User created.")


@page("POST", "/admin/users/{username}/category", who="admin")
def category(req):
    return _do(req, lambda: req.app.door.admin_set(req.session, _target(req), "category", req.form.get("category", "")),
               "Category changed.")


@page("POST", "/admin/users/{username}/limit", who="admin")
def limit(req):
    return _do(req, lambda: req.app.door.admin_set(req.session, _target(req), "limit", req.form.get("limit", "")),
               "Limit changed.")


@page("POST", "/admin/users/{username}/status", who="admin")
def status(req):
    return _do(req, lambda: req.app.door.admin_set(req.session, _target(req), "status", req.form.get("status", "")),
               "Status changed.")


@page("POST", "/admin/users/{username}/close", who="admin")
def close(req):
    return _do(req, lambda: req.app.door.admin_close(req.session, _target(req)), "User closed.")
