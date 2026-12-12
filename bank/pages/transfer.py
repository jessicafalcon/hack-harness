"""Sending money in two steps (task B5): the bank shows the IBAN and the amount, and sends only after a yes.

    GET  /transfer           the form; or, if a transfer waits for its confirmation, that confirmation
    POST /transfer           the door checks and stores the transfer; the page shows the server's own sentence
    POST /transfer/confirm   the door sends exactly what it stored, once
    POST /transfer/cancel    the door drops it

The confirmation form holds no IBAN and no amount: what is sent is what the server stored for this session, and
nothing a browser posts to /transfer/confirm can change it. The sentence shown is the door's (`confirmation_line`),
made from the stored values.
"""

from __future__ import annotations

from bank.door import Invalid, MasterError
from bank.util import eur
from bank.web import SORRY, esc, form, page, render

REFUSED = "The master bank refused. Please try again."
FIELDS = ('<label for="iban">To IBAN</label><input id="iban" name="iban" value="{iban}" required autocomplete="off">'
          '<label for="amount">Amount in EUR</label><input id="amount" name="amount" value="{amount}" required '
          'inputmode="decimal" autocomplete="off">'
          '<label for="label">Label (optional)</label><input id="label" name="label" value="{label}" maxlength="140">')


def _form(req, notice: str = "", status: int = 200):
    """The first step. What was typed is put back, so that a refusal does not cost the typing."""
    fields = FIELDS.format(**{k: esc(req.form.get(k, "")) for k in ("iban", "amount", "label")})
    return render(req, "Transfer", form(req, "/transfer", fields, "Continue"), notice=notice, status=status)


def _confirmation(req, proposal: dict):
    """The second step: the server's sentence and two buttons. No field carries what is to be sent."""
    body = (f"<p>{esc(req.app.door.confirmation_line(proposal))}</p>"
            + (f"<p>Label: {esc(proposal['label'])}</p>" if proposal.get("label") else "")
            + "<p>Nothing has been sent yet.</p>"
            + form(req, "/transfer/confirm", "", "Confirm")
            + form(req, "/transfer/cancel", "", "Cancel"))
    return render(req, "Confirm the transfer", body)


@page("GET", "/transfer", nav="Transfer", who="client")
def show(req):
    waiting = req.app.door.pending(req.session)
    return _confirmation(req, waiting) if waiting else _form(req)


@page("POST", "/transfer", who="client")
def propose(req):
    try:
        proposal = req.app.door.propose_transfer(req.session, req.form.get("iban", ""), req.form.get("amount", ""),
                                                 req.form.get("label", ""))
    except Invalid as e:
        return _form(req, e.message, 400)
    return _confirmation(req, proposal)


@page("POST", "/transfer/confirm", who="client")
def confirm(req):
    door = req.app.door
    try:
        sent = door.confirm(req.session)
    except Invalid as e:
        return _again(req, e.message)
    except MasterError as e:
        return _again(req, SORRY.get(e.code, REFUSED))
    body = f"<p>Transfer sent: {esc(eur(sent['amount_minor']))} EUR to IBAN {esc(str(sent['to_iban']))}.</p>"
    try:
        body += f"<p>New balance: {esc(eur(door.account(req.session)['balance_minor']))} EUR</p>"
    except (Invalid, MasterError):  # the money has left; only the balance could not be read
        body += '<p>The new balance is on the <a href="/account">account page</a>.</p>'
    return render(req, "Transfer sent.", body + '<p><a href="/transfer">Make another transfer</a></p>')


@page("POST", "/transfer/cancel", who="client")
def cancel(req):
    req.app.door.cancel(req.session)
    return render(req, "Transfer cancelled", "<p>Transfer cancelled. Nothing was sent.</p>"
                                             '<p><a href="/transfer">Make a transfer</a></p>')


def _again(req, notice: str):
    """After a confirmation that sent nothing: the sentence, and an empty form to start again."""
    req.form = {}
    return _form(req, notice, 400)
