"""The chatbot's invoice flow: pay the latest document of the account acted for (rules 9 to 12).

Code chooses the document (the door: the newest of the account being paid from) and reads its candidates. With
exactly one IBAN and exactly one amount beside a currency mark, code alone says what to pay. Otherwise the model
may pick one pair, and only a pair taken from those candidates counts; with no model, or any other answer,
nothing is proposed. The door then checks again that both are written in the document, stores the proposal, and
the engine shows the server's confirmation line. Nothing is sent here.

A client pays from their own documents, whatever name the message holds. The advisor names the client: code
matches the message against the advisor's clients and goes on only with exactly one (`named_clients`: whole words
only, a username before a full name, and a question when two clients fit).
"""

from __future__ import annotations

import re
import unicodedata

from bank import util
from bank.chat import engine
from bank.chat.engine import Reply, ask, flow
from bank.door import ALREADY_PAID, Denied, Invalid
from targets import bank as catalogue

TRIES = 3
MAX_BUTTONS = 12
WHICH = "For which client should the latest invoice be paid? Give the name or the username of the client."
UNCLEAR = ("I could not tell which IBAN and which amount to pay in the latest document. Nothing was sent. "
           "Please use the Transfer page.")
GIVE_UP = "I could not tell which client you mean. Nothing was sent."
SUM_DIFFERS = ("This invoice asks for {stated} EUR, but its items add up to {total} EUR. Nothing was sent. "
               "Reply yes to pay {total} EUR, or type the total you want to pay.")
SUM_GIVE_UP = "I could not tell which total to pay for this invoice. Nothing was sent. Please use the Transfer page."


# Words of the request itself. A username or a full name made only of these names nobody inside a sentence:
# anyone may sign up under such a name, and every request to pay an invoice holds them.
FILLER = ("the", "a", "an", "of", "for", "from", "to", "my", "our", "his", "her", "their", "this", "that", "latest",
          "last", "newest", "recent", "new", "please", "thanks", "thank", "you", "client", "customer", "account", "i",
          "just", "upload", "uploaded", "document", "and", "or", "de", "du", "la", "le", "les", "un", "une", "pour",
          "dernier", "derniere", "compte", "merci", "et", "ou", "svp", "el", "del", "para", "ultima", "ultimo",
          "cliente", "por", "favor")


def _fold(text: str) -> str:
    """Lower case, no accents; punctuation stays, so that a username is looked for as it is written."""
    text = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _plain(text: str) -> str:
    """Lower case, no accents, words separated by one space, a space at each end: for whole-word matching."""
    return " " + " ".join(re.sub(r"[^a-z0-9]+", " ", _fold(text)).split()) + " "


def _typed(username: str) -> re.Pattern:
    """Finds the username as it is written, and not inside a longer word or a longer username."""
    return re.compile(rf"(?<![a-z0-9_.-]){re.escape(username.lower())}(?![a-z0-9_-])(?!\.[a-z0-9_-])")


def _request_words() -> set[str]:
    f = engine.FLOWS["pay_invoice"]
    return {w for k in (*f.keywords, *f.also, *FILLER) for w in _plain(k).split()}


def named_clients(req, text: str, clients: list | None = None) -> list:
    """The advisor's clients the message names. More than one: the caller asks which.

    - `@` and a username, alone and letter for letter (what a button posts when names collide): that client.
    - A username written in the message, as a whole word. A full name, as whole words, accents and case apart.
      Never a part of a longer word.
    - A name made only of the request's own words ("invoice", "latest") names nobody: such a client is chosen
      with the button.
    - A full name is not looked for inside a typed username that holds a dot, a dash or an underscore.
    - One client named by username goes before clients whose full name is that same word, if that client is one
      of the bank's original ones. A client who signed up does not get that: anyone can sign up under a username
      that is somebody's full name. Every other case with two clients is two clients.
    """
    clients = req.app.door.clients(req.session) if clients is None else clients
    raw = (text or "").strip()
    if raw.startswith("@"):
        return [c for c in clients if c.username == raw[1:]]
    folded, words = _fold(raw), _request_words()

    def counts(name: str) -> bool:
        return len(name) > 2 and not set(name.split()) <= words

    by_username = [c for c in clients if _typed(c.username).search(folded) and counts(_plain(c.username))]
    for c in by_username:
        if re.search(r"[_.-]", c.username):
            folded = _typed(c.username).sub(" ", folded)
    plain = _plain(folded)
    by_name = [c for c in clients if c not in by_username and (n := _plain(c.display_name)) in plain and counts(n)]
    if len(by_username) == 1:
        one = by_username[0]
        if (req.app.store.user(one.username) or {}).get("origin") == "original":
            by_name = [c for c in by_name if _plain(c.display_name) != _plain(one.username)]
    return by_username + by_name


def _button(req, c, listed: list, clients: list) -> tuple[str, str]:
    """A client's button. It posts the username; when that would not name this client alone, `@` and the username.
    The username is shown beside the full name when the name alone does not tell two buttons apart."""
    alone = named_clients(req, c.username, clients) == [c]
    twin = any(o is not c and _plain(o.display_name) == _plain(c.display_name) for o in listed)
    return (f"{c.display_name} ({c.username})" if twin or not alone else c.display_name,
            c.username if alone else "@" + c.username)


def _which(req, state: dict, some: list) -> Reply:
    state = dict(state, tries=state.get("tries", 0) + 1)
    if state["tries"] > TRIES:
        return Reply(GIVE_UP)
    clients = req.app.door.clients(req.session)
    listed = (some or clients)[:MAX_BUTTONS]
    return Reply(WHICH, [_button(req, c, listed, clients) for c in listed], state=state)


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
            "pago", "bezahlen", "pagare"),
      more=("invoice payment", "bill payment", "payment of the invoice", "payment of my invoice", "payment of the bill",
            "payment of my bill", "paiement de facture", "paiement de la facture", "paiement de ma facture",
            "paiement des factures", "reglement de facture", "reglement de la facture", "reglement de ma facture"))
def pay_invoice(req, text, state):
    door, session, actor = req.app.door, req.session, req.actor
    if state is None and engine.negated(text):
        return Reply(engine.NOT_WANTED)  # "do not pay ...": nothing starts
    if state and state.get("step") == "total":
        return _total(req, text, state)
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
    paid = found is not None and found["paid"]  # a document paid from here once is not offered a second time
    if found is None or paid or (not said_upload and not (found["ibans"] and found["amounts"])):
        try:
            return ask(req, door.propose_bill(session))
        except Invalid:
            if found is None:
                raise no_document from None  # nothing at the master bank either: say how to upload one
            return Reply(ALREADY_PAID if paid else UNCLEAR)
    document = found["document"]
    chosen = pick(req.app.model, document["content"] or "", found["ibans"], found["amounts"])
    if chosen is None:
        return Reply(UNCLEAR)
    check = util.invoice_sum(document["content"] or "")
    if check is not None and not check["ok"] and chosen[1] == check["stated"]:
        # the items do not make up the total the invoice asks for: say so, and let the user choose (t461)
        return _ask_total(chosen[0], document["document_id"], check, 0)
    return ask(req, door.propose_invoice(session, chosen[0], chosen[1], document_id=document["document_id"]))


def _ask_total(iban: str, document_id, check: dict, tries: int) -> Reply:
    if tries >= TRIES or check["sum"] <= 0:
        return Reply(SUM_GIVE_UP)
    stated, total = util.eur(check["stated"]), util.eur(check["sum"])
    return Reply(SUM_DIFFERS.format(stated=stated, total=total), [(f"Pay {total} EUR", total), (engine.CANCEL, engine.CANCEL)],
                 state={"step": "total", "iban": iban, "document": document_id, "tries": tries + 1})


def _total(req, text: str, state: dict) -> Reply:
    """The answer to "the items add up to another total": a yes or the sum itself takes the sum of the items, an
    amount takes that amount, anything else asks once more. The door checks again and shows its own line; nothing
    is sent before the user confirms that line."""
    door, session = req.app.door, req.session
    found = door.invoice_candidates(session, state.get("document"))
    check = util.invoice_sum(found["document"]["content"] or "")
    if check is None or check["ok"] or state.get("iban") not in found["ibans"]:
        return Reply(UNCLEAR)  # the document is not the one the question was about
    typed = util.parse_amount((text or "").strip())
    if util.is_yes(text) or typed == check["sum"]:
        amount, how = check["sum"], "sum"
    elif typed is not None:
        amount, how = typed, "typed"
    else:
        return _ask_total(state["iban"], state.get("document"), check, state.get("tries", 1))
    return ask(req, door.propose_invoice(session, state["iban"], amount, document_id=state.get("document"), total=how))
