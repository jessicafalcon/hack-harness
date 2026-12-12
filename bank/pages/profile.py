"""The profile page (B7): the name, address and phone of the user acted for, and a form for address and phone.

The name is shown and cannot be changed here: the form has no field for it, and the door's `profile_change`
takes none. Whose profile it is comes from the session (a client's own; for the advisor, the chosen client's).
"""

from bank.door import Invalid, MasterError
from bank.web import SORRY, esc, form, page, render


def _show(req, notice: str = "", status: int = 200, typed: dict | None = None):
    p = req.app.door.profile(req.session)
    typed = typed or {}
    fields = (f'<label for="address">Address</label>'
              f'<input id="address" name="address" maxlength="500" value="{esc(typed.get("address", p["address"]))}">'
              f'<label for="phone">Phone</label>'
              f'<input id="phone" name="phone" maxlength="64" value="{esc(typed.get("phone", p["phone"]))}">')
    body = (f'<table><tr><th>Name</th><td>{esc(p["display_name"])}</td></tr>'
            f'<tr><th>Address</th><td>{esc(p["address"])}</td></tr>'
            f'<tr><th>Phone</th><td>{esc(p["phone"])}</td></tr></table>'
            f'<h2>Change address or phone</h2>{form(req, "/profile", fields, "Save profile")}')
    return render(req, "Profile", body, notice=notice, status=status)


@page("GET", "/profile", nav="Profile", who="client")
def show(req):
    return _show(req)


@page("POST", "/profile", who="client")
def save(req):
    typed = {"address": req.form.get("address", ""), "phone": req.form.get("phone", "")}
    try:
        req.app.door.profile_change(req.session, address=typed["address"].strip(), phone=typed["phone"].strip())
    except Invalid as e:
        return _show(req, e.message, 400, typed)
    except MasterError as e:
        return _show(req, SORRY.get(e.code, "The master bank refused. Please try again."), 400, typed)
    return _show(req, "Profile saved.")
