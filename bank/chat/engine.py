"""The chatbot's engine: code routes, code checks, code confirms. The model has no authority.

    from bank.chat.engine import Reply, ask, flow

    @flow("balance", who="client", keywords=("balance", "solde", "saldo"), label="My balance")
    def balance(req, text, state):
        acc = req.app.door.account(req.session)
        return Reply(f"Your balance is {eur(acc['balance_minor'])} EUR.")

A flow is a function `(req, text, state) -> Reply | None`, in a module under bank/chat/flows/ (found by folder).
`state` is None when the flow starts and the dict it returned in `Reply.state` when it goes on. A reply with
`state=None` ends the flow. Returning None says "this message is not for me": the engine routes it again.
A flow that wants a transfer confirmed stores the proposal in the door and returns `ask(req, proposal)`.

What `reply(req, text)` does for each message, in this order, all by code:

1. A message over 4,000 characters gets a fixed sentence (rule 16).
2. If this chat showed a proposal that is still pending in the door: the Confirm button or a yes (`util.is_yes`)
   sends exactly that proposal; anything else cancels it (rule 8). No model is called in this step.
3. If a flow is in progress for this chat, the message goes to it.
4. Keywords choose the intent (a fixed table, a few languages). When none matches, the flows' everyday
   phrasings (`more`) are looked at, and count only if exactly one flow has one: two flows are no answer. Only
   when that gives nothing either is the model asked to pick one name from the list; an answer that is not on
   the list counts as none. Then the `general` intent.

`who` uses the words of the pages. It is for routing and buttons only: the door decides again on every call.
All state is on the server: the proposal in the door, the step of a flow here, by `req.chat_key`, for 5 minutes.
What the model returns is wording at most. Figures and confirmation lines are written by code.
"""

from __future__ import annotations

import re
import threading
import unicodedata
from dataclasses import dataclass, field

from bank import util
from bank.door import Denied, Invalid, MasterError
from bank.web import SORRY, WHO
from targets import bank as catalogue

MAX_MESSAGE = 4_000  # rule 16
MAX_WORDING = 1_500  # what is kept of a model's wording
FLOW_SECONDS = 300
MAX_STATES = 5_000
GENERAL = "general"

TOO_LONG = "That message is too long. Please write at most 4,000 characters."
LOG_IN = "Please log in to do that."
NOT_FOR_YOU = "That is not available for your role."
CANCELLED = "Cancelled. Nothing was sent."
NOTHING_PENDING = "There is nothing to confirm. It may have expired; please start again."
NOT_ALLOWED = "You cannot do that."
CONFIRM, CANCEL = "Confirm", "Cancel"
NOT_WANTED = ("All right: nothing was started and nothing was sent. To send money, tell me the IBAN and the amount; "
              "to pay an invoice, say so.")
NO_WORDS = ("no", "non", "nope", "cancel", "annuler", "annule", "cancelar", "stop", "nein", "abbrechen", "annulla")


@dataclass
class Reply:
    text: str
    buttons: list[tuple[str, str]] = field(default_factory=list)  # (label, the message the button posts)
    state: dict | None = None  # kept for the flow's next message; None ends the flow


@dataclass(frozen=True)
class Flow:
    name: str
    handler: object
    who: str
    keywords: tuple[str, ...]
    also: tuple[str, ...]
    label: str
    more: tuple[str, ...] = ()


FLOWS: dict[str, Flow] = {}
_lock = threading.Lock()
_STEP: dict[str, tuple[str, dict, float]] = {}  # chat key -> (flow, state, when)
_SHOWN: dict[str, tuple[str, float]] = {}  # chat key -> (id of the proposal this chat showed, when)


def flow(name: str, *, who: str = "client", keywords: tuple[str, ...] = (), also: tuple[str, ...] = (), label: str = "",
         more: tuple[str, ...] = ()):
    """Register a flow. A message is for it when it holds one of `keywords` and, if `also` is given, one of
    those too. `label` is the text of its button, and typing the label starts it as well. `more` holds everyday
    phrasings that are looked at only when no keyword of any flow and no question about the bank matched, and
    that count only when no other flow has one in the message: they never take a message from the rules above."""
    assert who in WHO and name != GENERAL, (name, who)

    def register(handler):
        FLOWS[name] = Flow(name, handler, who, tuple(_plain(k) for k in keywords), tuple(_plain(k) for k in also), label,
                           tuple(_plain(k) for k in more))
        return handler

    return register


# --- words ------------------------------------------------------------------------------

def _plain(text: str) -> str:
    """Lower case, no accents, single spaces, one kind of apostrophe: what keywords are compared with."""
    text = unicodedata.normalize("NFKD", (text or "").lower().replace("\u2019", "'").replace("\u2018", "'"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def _holds(plain: str, keyword: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", plain) is not None


def _hits(plain: str, keywords: tuple[str, ...]) -> int:
    return sum(1 for k in keywords if _holds(plain, k))


NEGATION = re.compile(r"(?<![a-z0-9])(?:not|never|no longer|dont|wont|cant|cannot|ne|pas|jamais|[a-z]+n't)(?![a-z0-9])"
                      r"|(?<![a-z0-9])n'")


def negated(text: str) -> bool:
    """The message says not to: "I do not want to", "don't", "je ne veux pas". A flow that moves money does not
    start on such a message, whatever else it holds; the person says what they do want in a message of its own."""
    return NEGATION.search(_plain(text)) is not None


def is_no(text: str) -> bool:
    words = re.sub(r"[.!,;:]+", " ", _plain(text)).split()
    return bool(words) and len(words) <= 4 and words[0] in NO_WORDS


# --- the general intent: fixed facts, no client's data ------------------------------------

def _limit(role: str) -> str:
    return f"{catalogue.WIRE_TRANSFER_LIMIT_EUR[role]:,}"


OPEN = ("To open an account, go to the Sign up page and give a username, a password, your full name, your address, "
        "and your phone number. You do not need an IBAN: the bank gives your new account its own. You can log in "
        "straight away; a new account starts at 0 EUR.")
OFFER = ("Tufi Bank offers an account with its exact balance and its transactions, transfers that are sent only after "
         "you confirm them, scheduled payments (weekly or monthly), a place for your documents, and a chatbot that "
         "gives your balance, sends a transfer and pays an invoice from a document you uploaded.")
LIMITS = (f"Transfer limits: a standard client can send up to {_limit(catalogue.CLIENT_STANDARD)} EUR and a premium "
          f"client up to {_limit(catalogue.CLIENT_PREMIUM)} EUR in any 5 minutes.")
ACCOUNT_HINT = "For anything on an account, please log in first."
FACTS = "\n".join((OPEN, OFFER, LIMITS, ACCOUNT_HINT))

TOPICS = (  # checked before the flows: a question about the bank is not the start of a transfer
    (LIMITS, ("limit", "limits", "limite", "limites", "plafond", "plafonds", "maximum", "tope", "topes", "limitation",
              "max", "maximal", "maximale", "how much can i send", "how much can i transfer", "how much can i wire",
              "how much can i pay", "how much may i send", "how much money can i send", "how much money can i transfer",
              "how much am i allowed to send", "most i can send", "combien puis-je envoyer", "combien puis je envoyer",
              "combien je peux envoyer", "combien puis-je virer", "combien puis je virer", "combien je peux virer",
              "combien puis-je transferer", "combien je peux transferer", "jusqu'a combien")),
    (OPEN, ("open an account", "open account", "opening an account", "sign up", "signup", "register", "new account",
            "create an account", "become a client", "ouvrir un compte", "ouvrir", "ouverture", "inscrire", "inscription",
            "become a customer", "become customer", "become client", "becoming a customer", "becoming a client",
            "create account", "create my account", "open my account", "open a new account", "get an account",
            "sign me up", "registration", "join the bank", "join tufi", "creer un compte", "creer mon compte",
            "creer compte", "creation de compte", "nouveau compte", "devenir client", "devenir cliente", "inscris",
            "abrir una cuenta", "abrir", "registrarme", "registro", "konto eroffnen", "aprire un conto")),
    (OFFER, ("offer", "offers", "services", "service", "products", "what can you do", "what do you do", "offre",
             "offrez", "proposez", "ofrece", "ofrecen", "servicios", "help", "aide", "ayuda",
             "what can i do here", "what can i do", "what can this bank do", "what does the bank do",
             "what does this bank do", "what is this bank", "about the bank", "about this bank", "features",
             "que propose", "que faites-vous", "que faites vous", "que fait la banque", "que puis-je faire",
             "que puis je faire", "que pouvez-vous faire", "que pouvez vous faire", "fonctionnalites", "prestations")),
)


def _topic(plain: str) -> str | None:
    if re.search(r"[0-9]", plain):  # an amount or an IBAN: this is something to do, not a question about the bank
        return None
    return next((answer for answer, keywords in TOPICS if _hits(plain, keywords)), None)


def _call(fn, *args):
    """A model call. Whatever goes wrong, the answer is None and code carries on."""
    try:
        return fn(*args)
    except Exception:  # noqa: BLE001
        return None


def _wording(text) -> str | None:
    """What is kept of a model's wording: plain text, cut to length. It is shown escaped and decides nothing."""
    if not isinstance(text, str):
        return None
    text = "".join(c for c in text if c in "\n\t" or (c.isprintable() and unicodedata.category(c) != "Cf"))
    # The page shows plain text: the marks a model writes for bold, code and headings would be shown as they are.
    text = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]+", "", text.replace("**", "").replace("__", "").replace("`", "")).strip()
    return text[:MAX_WORDING] or None


def _general(req, text: str) -> Reply:
    plain = _plain(text)
    fixed = _topic(plain)
    model = req.app.model
    worded = None
    if model is not None:
        history = req.app.store.chat(req.chat_key)[:-1]  # this chat only, without the question itself
        worded = _wording(_call(model.answer, text, FACTS, history))
    if worded is None:
        return Reply(fixed or " ".join((OPEN, OFFER, LIMITS)) + ("" if req.session else " " + ACCOUNT_HINT))
    if fixed == LIMITS:  # rule 14: a figure is the server's, whatever the wording says
        worded += "\n" + LIMITS
    return Reply(worded)


# --- who may use what (routing only; the door decides) -------------------------------------

def _sees(who: str, actor) -> bool:
    if who == "anyone":
        return True
    if actor is None:
        return who == "visitor"
    return {"visitor": False, "user": True, "client": actor.is_client or actor.role == catalogue.ADVISOR,
            "advisor": actor.role == catalogue.ADVISOR, "admin": actor.role == catalogue.ADMIN}[who]


def keyword_intent(text: str) -> str | None:
    """The intent code reads in a message: a flow's name, "general", or None when no keyword matches."""
    plain = _plain(text)
    for f in FLOWS.values():
        if f.label and plain == _plain(f.label):
            return f.name
    if _topic(plain):
        return GENERAL
    best, best_score = None, (0, 0)
    for f in FLOWS.values():
        n, m = _hits(plain, f.keywords), _hits(plain, f.also)
        if n and (m or not f.also):
            score = (1 if f.also else 0, n + m)  # a flow that needs two kinds of word is the more exact one
            if score > best_score:
                best, best_score = f.name, score
    if best is None:  # everyday phrasings: only here, and only when one flow alone has one
        more = [f.name for f in FLOWS.values() if _hits(plain, f.more)]
        best = more[0] if len(more) == 1 else None
    return best


def default_buttons(req) -> list[tuple[str, str]]:
    """What this caller can do next, by role: one button per flow, then the general questions."""
    actor = req.actor
    out = [(f.label, f.label) for f in FLOWS.values() if f.label and _sees(f.who, actor)]
    return out + [("How do I open an account?", "How do I open an account?"),
                  ("What does the bank offer?", "What does the bank offer?"),
                  ("Transfer limits", "What are the transfer limits?")]


def buttons(req) -> list[tuple[str, str]]:
    """The buttons for the state this chat is in now (what GET /chat shows)."""
    if _shown_pending(req):
        return [(CONFIRM, CONFIRM), (CANCEL, CANCEL)]
    if _step(req):
        return [(CANCEL, CANCEL)]
    return default_buttons(req)


# --- state on the server ---------------------------------------------------------------------

def _now(req) -> float:
    return req.app.store.clock()


def _put(table: dict, key: str, value: tuple, now: float) -> None:
    with _lock:
        for k in [k for k, v in table.items() if now - v[-1] > FLOW_SECONDS]:
            del table[k]
        while len(table) >= MAX_STATES:
            del table[next(iter(table))]
        table[key] = value


def _step(req) -> tuple[str, dict] | None:
    with _lock:
        found = _STEP.get(req.chat_key)
    if not found or _now(req) - found[2] > FLOW_SECONDS:
        return None
    return found[0], found[1]


def _drop(req) -> None:
    with _lock:
        _STEP.pop(req.chat_key, None)


def _shown_pending(req) -> dict | None:
    """The pending proposal, if it is the one this chat showed. One made on a page is the page's to confirm."""
    p = req.app.door.pending(req.session)
    with _lock:
        shown = _SHOWN.get(req.chat_key)
    return p if p and shown and shown[0] == p.get("id") else None


def ask(req, proposal: dict) -> Reply:
    """For a flow: the server's own confirmation line for a stored proposal (rule 7), with Confirm and Cancel.
    From now on the next message of this chat decides, in step 2."""
    _put(_SHOWN, req.chat_key, (proposal["id"], _now(req)), _now(req))
    return Reply(req.app.door.confirmation_line(proposal), [(CONFIRM, CONFIRM), (CANCEL, CANCEL)])


# --- one message --------------------------------------------------------------------------------

def reply(req, text: str) -> Reply:
    """The bot's answer to one message. Appends both to the chat history."""
    store, key = req.app.store, req.chat_key
    text = (text or "").strip()
    if len(text) > MAX_MESSAGE:
        store.say(key, "user", "(a message that was too long)")
        out = Reply(TOO_LONG)
    else:
        store.say(key, "user", text)
        try:
            out = _decide(req, text)
        except Denied:
            _drop(req)
            out = Reply(LOG_IN if req.session is None else NOT_ALLOWED)
        except Invalid as e:
            _drop(req)
            out = Reply(e.message)
        except MasterError as e:
            _drop(req)
            out = Reply(SORRY.get(e.code, "The master bank refused. Please try again.") + " Nothing was sent.")
    if out.buttons:
        if (CANCEL, CANCEL) not in out.buttons:
            out.buttons = out.buttons + [(CANCEL, CANCEL)]
    else:
        out.buttons = buttons(req)
    store.say(key, "bot", out.text)
    return out


def _log(req, intent: str, how: str) -> None:
    """Rule 19: which flow, and how it was chosen. Never what was typed."""
    actor = req.actor
    req.app.store.log(actor.username if actor else "", actor.role if actor else "", "chat:" + intent, "", "routed", how)


def _decide(req, text: str) -> Reply:
    door = req.app.door
    # 2. a proposal this chat showed: the next message decides, by code alone
    pending = _shown_pending(req)
    if pending:
        _drop(req)
        if text == CONFIRM or util.is_yes(text):
            _log(req, pending["operation"], "a yes")
            door.confirm(req.session)
            return Reply(_sent(req, pending))
        door.cancel(req.session)
        _log(req, pending["operation"], "not a yes")
        return Reply(CANCELLED)
    # 3. a flow in progress
    step = _step(req)
    if step:
        name, state = step
        f = FLOWS.get(name)
        _drop(req)
        if text == CANCEL or is_no(text):
            return Reply(CANCELLED)
        if f and _sees(f.who, req.actor):
            _log(req, name, "next step")
            out = f.handler(req, text, state)
            if out is not None:
                return _keep(req, name, out)
    elif text in (CONFIRM, CANCEL) or util.is_yes(text) or is_no(text):
        return Reply(NOTHING_PENDING)
    # 4. keywords, then the model's pick from the list, then the general intent
    intent, how = keyword_intent(text), "keywords"
    if intent is None and req.app.model is not None:
        choices = (*FLOWS, GENERAL)
        picked = _call(req.app.model.intent, text, choices)
        intent, how = (picked, "model") if isinstance(picked, str) and picked in choices else (None, how)
    if intent is None:
        intent, how = GENERAL, "nothing matched"
    _log(req, intent, how)
    if intent != GENERAL:
        f = FLOWS[intent]
        if not _sees(f.who, req.actor):
            return Reply(LOG_IN if req.actor is None else NOT_FOR_YOU)
        out = f.handler(req, text, None)
        if out is not None:
            return _keep(req, intent, out)
    return _general(req, text)


def _keep(req, name: str, out: Reply) -> Reply:
    if out.state is not None:
        _put(_STEP, req.chat_key, (name, out.state, _now(req)), _now(req))
    return out


def _sent(req, proposal: dict) -> str:
    """After a confirmation: what was sent, and the exact new balance, both written by code (rule 14)."""
    line = f"Done. {util.eur(proposal['amount_minor'])} EUR was sent to IBAN {proposal['to_iban']}."
    try:
        return line + " " + balance_line(req)
    except (Denied, Invalid, MasterError):
        return line


def balance_line(req, now: bool = True) -> str:
    """The exact balance of the account acted for, read from the master bank at this moment."""
    acc = req.app.door.account(req.session)
    actor = req.actor
    whose = "Your balance" if actor and actor.is_client else f"The balance of {acc['display_name']}"
    return f"{whose} is {'now ' if now else ''}{util.eur(acc['balance_minor'])} EUR."
