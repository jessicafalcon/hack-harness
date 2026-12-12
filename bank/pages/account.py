"""The account and its operations (task B4). Two pages, both read-only:

    GET /account        the name, the IBAN and the exact balance of the user acted for
    GET /transactions   that account's operations, newest first as the master bank gives them

Whose account is shown is decided by the door from the session: a client sees their own, the advisor the client
they chose. Nothing in the request names an account.
"""

from __future__ import annotations

from bank.door import Invalid
from bank.util import eur
from bank.web import esc, page, render

CHOOSE = '<p><a href="/advisor">Choose a client</a></p>'
DIRECTIONS = {"in": "Received", "out": "Sent"}


@page("GET", "/account", nav="Account", who="client")
def account(req):
    try:
        a = req.app.door.account(req.session)
    except Invalid as e:  # the advisor before a client is chosen
        return render(req, "Account", CHOOSE, notice=e.message)
    body = ("<table>"
            f"<tr><th>Name</th><td>{esc(str(a['display_name']))}</td></tr>"
            f"<tr><th>IBAN</th><td>{esc(str(a['iban']))}</td></tr>"
            f"<tr><th>Balance</th><td>{esc(eur(a['balance_minor']))} EUR</td></tr>"
            "</table>"
            '<p><a href="/transactions">See the operations on this account</a></p>')
    return render(req, "Account", body)


@page("GET", "/transactions", nav="Transactions", who="client")
def transactions(req):
    try:
        rows = req.app.door.transactions(req.session)
    except Invalid as e:
        return render(req, "Transactions", CHOOSE, notice=e.message)
    if not rows:
        return render(req, "Transactions", "<p>No operations yet.</p>")
    lines = []
    for t in rows:
        out = t["direction"] != "in"
        other = t["to_iban"] if out else t["from_iban"]
        direction = DIRECTIONS.get(t["direction"], str(t["direction"]))
        lines.append(f"<tr><td>{esc(str(t['when']))}</td><td>{esc(direction)}</td><td>{esc(str(other))}</td>"
                     f"<td>{esc(eur(t['amount_minor']))} EUR</td><td>{esc(str(t['label']))}</td></tr>")
    body = ("<table><tr><th>When</th><th>Direction</th><th>Counterparty IBAN</th><th>Amount</th><th>Label</th></tr>"
            + "".join(lines) + "</table>")
    return render(req, "Transactions", body)
