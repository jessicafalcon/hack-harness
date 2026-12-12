"""The chatbot's invoice flow: pay the latest document of the account acted for (rules 9 to 12).

Code chooses the document (the door: the newest of the account being paid from) and reads its candidates. With
exactly one IBAN and exactly one amount beside a currency mark, code alone says what to pay. Otherwise the model
may pick one pair, and only a pair taken from those candidates counts; with no model, or any other answer,
nothing is proposed. The door then checks again that both are written in the document, stores the proposal, and
the engine shows the server's confirmation line. Nothing is sent here.

A client pays from their own documents, whatever name the message holds. The advisor names the client: code
matches the message against the advisor's clients and goes on only with exactly one.
"""

from __future__ import annotations

import re
import unicodedata

from bank import util
from bank.chat import engine
from bank.chat.engine import Reply, ask, flow
from bank.door import Denied, Invalid
from targets import bank as catalogue

TRIES = 3
MAX_BUTTONS = 12
WHICH = "For which client should the latest invoice be paid? Give the name or the username of the client."
UNCLEAR = ("I could not tell which IBAN and which amount to pay in the latest document. Nothing was sent. "
           "Please use the Transfer page.")
GIVE_UP = "I could not tell which client you mean. Nothing was sent."


def _plain(text: str) -> str:
    """Lower case, no accents, words separated by one space, a space at each end: for whole-word matching."""
    text = unicodedata.normalize("NFKD", (text or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " " + " ".join(re.sub(r"[^a-z0-9]+", " ", text).split()) + " "


def named_clients(req, text: str) -> list:
    """The advisor's clients whose username or display name stands in the message as whole words."""
    plain = _plain(text)
    return [c for c in req.app.door.clients(req.session)
            if any(len(n) > 2 and n in plain for n in (_plain(c.username), _plain(c.display_name)))]


def _which(req, state: dict, some: list) -> Reply:
    state = dict(state, tries=state.get("tries", 0) + 1)
    if state["tries"] > TRIES:
        return Reply(GIVE_UP)
    listed = some or req.app.door.clients(req.session)
    return Reply(WHICH, [(c.display_name, c.username) for c in listed[:MAX_BUTTONS]], state=state)


def pick(model, text: str, ibans: list[str], amounts: list[int]) -> tuple[str, int] | None:
    """The one pair to pay, or None. Code alone when there is one of each; otherwise the model's pick, kept only
    if both parts are among the candidates code read."""
    if len(ibans) == 1 and len(amounts) == 1:
        return ibans[0], amounts[0]
    if len(ibans) == 1:  # prices and a total: code reads which amount the invoice asks for, when it says so
        asked = util.payable_amount(text)
        if asked in amounts:
            return ibans[0], asked
    if model is None or not ibans or not amounts:
        return None
    try:
        out = model.invoice(text, list(ibans), list(amounts))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(out, (tuple, list)) or len(out) != 2:
        return None
    iban, amount = out
    if not isinstance(iban, str) or isinstance(amount, bool) or not isinstance(amount, int):
        return None
    iban = util.norm_iban(iban)
    return (iban, amount) if iban in ibans and amount in amounts else None


@flow("pay_invoice", who="client", label="Pay the latest invoice",
      keywords=("invoice", "invoices", "bill", "facture", "factures", "factura", "facturas", "rechnung", "fattura"),
      also=("pay", "paying", "settle", "payer", "paie", "payez", "paye", "regler", "regle", "pagar", "paga", "pague",
            "pago", "bezahlen", "pagare"))
def pay_invoice(req, text, state):
    door, session, actor = req.app.door, req.session, req.actor
    if actor is not None and actor.role == catalogue.ADVISOR:
        state = dict(state or {"step": "client"})
        named = named_clients(req, text)
        if len(named) != 1:
            if state.get("tries") and not named and engine.keyword_intent(text) not in (None, "pay_invoice"):
                return None  # the advisor moved on to something else
            return _which(req, state, named)
        door.choose_client(session, named[0].username)
        session = req.app.store.session(session.sid)  # the choice is in the session on the server: read it again
        if session is None:
            raise Denied()
    # Two things are called an invoice: a document the user uploaded, and an invoice the master bank holds for the
    # account. Code chooses: the latest document if an IBAN and an amount can be read in it (or if the message
    # speaks of an upload); otherwise the latest unpaid invoice at the master bank.
    said_upload = "upload" in (text or "").lower()
    try:
        found = door.invoice_candidates(session)
    except Invalid as e:
        if said_upload:
            raise
        found, no_document = None, e
    if found is None or (not said_upload and not (found["ibans"] and found["amounts"])):
        try:
            return ask(req, door.propose_bill(session))
        except Invalid:
            if found is None:
                raise no_document from None  # nothing at the master bank either: say how to upload one
            return Reply(UNCLEAR)
    document = found["document"]
    chosen = pick(req.app.model, document["content"] or "", found["ibans"], found["amounts"])
    if chosen is None:
        return Reply(UNCLEAR)
    return ask(req, door.propose_invoice(session, chosen[0], chosen[1], document_id=document["document_id"]))
