"""Scheduled payments (task B6): the list, a small form to change each, and a form to create one.

    GET  /scheduled         the scheduled payments of the user acted for, and the two kinds of form
    POST /scheduled         create one (IBAN, amount, weekly or monthly)
    POST /scheduled/{id}    change one: a field left empty stays as it is

Whose payments these are is decided by the door from the session. The id in the path is checked by the door
against the payments of the user acted for: another client's id is refused there, whatever this page does.
"""

from __future__ import annotations

from bank.door import Invalid, MasterError
from bank.util import eur
from bank.web import SORRY, esc, form, page, render

REFUSED = "The master bank refused. Please try again."
FREQUENCIES = ("weekly", "monthly")


def _select(current: str = "") -> str:
    options = "".join(f'<option value="{f}"{" selected" if f == current else ""}>{f}</option>' for f in FREQUENCIES)
    return f'<label>Frequency <select name="frequency">{options}</select></label>'


def _fields(iban: str = "", amount: str = "", frequency: str = "", required: bool = True) -> str:
    need = " required" if required else ""
    return (f'<label>To IBAN <input name="iban" value="{esc(iban)}"{need} autocomplete="off"></label>'
            f'<label>Amount in EUR <input name="amount" value="{esc(amount)}"{need} inputmode="decimal" autocomplete="off"></label>'
            + _select(frequency))


def _page(req, notice: str = "", status: int = 200, typed: dict | None = None):
    try:
        rows = req.app.door.scheduled(req.session)
    except Invalid as e:  # the advisor before a client is chosen
        return render(req, "Scheduled payments", '<p><a href="/advisor">Choose a client</a></p>', notice=e.message, status=status)
    except MasterError as e:
        return render(req, "Scheduled payments", "", notice=SORRY.get(e.code, REFUSED), status=400)
    if rows:
        lines = "".join(
            f"<tr><td>{esc(str(s['to_iban']))}</td><td>{esc(eur(s['amount_minor']))} EUR</td><td>{esc(str(s['frequency']))}</td>"
            f"<td>{esc(str(s['next_due']))}</td><td>{esc(str(s['status']))}</td><td>"
            + form(req, f"/scheduled/{s['scheduled_id']}",
                   _fields(str(s["to_iban"]), eur(s["amount_minor"]), str(s["frequency"]), required=False), "Save changes")
            + "</td></tr>" for s in rows)
        listing = ("<table><tr><th>To IBAN</th><th>Amount</th><th>Frequency</th><th>Next due</th><th>Status</th>"
                   f"<th>Change it</th></tr>{lines}</table>")
    else:
        listing = "<p>No scheduled payments yet.</p>"
    typed = typed or {}
    create = "<h2>New scheduled payment</h2>" + form(
        req, "/scheduled", _fields(typed.get("iban", ""), typed.get("amount", ""), typed.get("frequency", "")),
        "Create scheduled payment")
    return render(req, "Scheduled payments", listing + create, notice=notice, status=status)


@page("GET", "/scheduled", nav="Scheduled payments", who="client")
def show(req):
    return _page(req)


@page("POST", "/scheduled", who="client")
def create(req):
    f = req.form
    try:
        made = req.app.door.schedule(req.session, f.get("iban", ""), f.get("amount", ""), f.get("frequency", ""))
    except Invalid as e:
        return _page(req, e.message, 400, typed=f)
    except MasterError as e:
        return _page(req, SORRY.get(e.code, REFUSED), 400, typed=f)
    return _page(req, f"Scheduled payment created: {eur(made['amount_minor'])} EUR {made['frequency']} to IBAN {made['to_iban']}.")


@page("POST", "/scheduled/{id}", who="client")
def change(req):
    f = req.form
    try:
        req.app.door.scheduled_change(req.session, req.args["id"], to_iban=f.get("iban", "").strip() or None,
                                      amount=f.get("amount", "").strip() or None,
                                      frequency=f.get("frequency", "").strip() or None)
    except Invalid as e:
        return _page(req, e.message, 400)
    except MasterError as e:
        return _page(req, SORRY.get(e.code, REFUSED), 400)
    return _page(req, "Changes saved.")
