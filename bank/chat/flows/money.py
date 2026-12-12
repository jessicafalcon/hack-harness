"""The chatbot's two money flows for a client (and for the advisor acting for a chosen client): the exact
balance, and a transfer. Nothing is sent here: the transfer flow stores a proposal in the door and shows the
server's confirmation line; the engine's next step (a yes or the Confirm button) sends it.

No model is asked anything in this file. The IBAN and the amount are read by code from what the person typed.
"""

from __future__ import annotations

import re

from bank import util
from bank.chat import engine
from bank.chat.engine import Reply, ask, flow
from bank.door import Invalid

TRIES = 3
ASK_IBAN = "Which IBAN should receive the money?"
ASK_AMOUNT = "How much should be sent, in euros? For example 12.50."
SEVERAL_IBANS = "I found more than one IBAN in your message. " + ASK_IBAN
NO_IBAN = "I could not read a valid IBAN in that. " + ASK_IBAN
NO_AMOUNT = "I could not read one amount in that. " + ASK_AMOUNT
GIVE_UP = "I could not read that. Nothing was sent. You can also use the Transfer page."


@flow("balance", who="client", label="My balance",
      keywords=("balance", "solde", "saldo", "kontostand", "how much do i have", "how much money", "combien ai-je",
                "combien j'ai", "cuanto tengo", "cuanto dinero"),
      more=("what's in my account", "whats in my account", "what is in my account", "how much is in my account",
            "how much is on my account", "how much i have", "how much have i got", "how much do i have left",
            "how much is left", "what do i have", "money in my account", "my account", "my money",
            "combien il me reste", "combien me reste-t-il", "combien me reste", "combien reste-t-il", "combien j ai",
            "combien ai je", "combien y a-t-il sur mon compte", "combien sur mon compte", "argent sur mon compte",
            "mon compte", "mon argent"))
def balance(req, text, state):
    return Reply(engine.balance_line(req, now=False))


WORD = re.compile(r"[A-Z0-9]+")
IBAN_HEAD = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]*")


def ibans_typed(text: str) -> list[str]:
    """Every valid IBAN in a typed message, each once. Stricter than `util.find_ibans`, which can take letters
    of a following word into the IBAN: here an IBAN is one unbroken word, or groups of four with single spaces
    between them and a last group of one to four; of two valid readings at one place the longer is taken."""
    words = [(m.group(0), m.start(), m.end()) for m in WORD.finditer((text or "").upper())]
    out: list[str] = []
    i = 0
    while i < len(words):
        word = words[i][0]
        j, valid = i, []
        if IBAN_HEAD.fullmatch(word):
            joined = word
            while True:
                if util.iban_ok(joined):
                    valid.append((joined, j))
                grouped = len(word) == 4 and len(words[j][0]) == 4  # only a full group of four can be followed by one
                nxt = words[j + 1] if j + 1 < len(words) else None
                if not grouped or nxt is None or nxt[1] - words[j][2] != 1 or text[words[j][2]] != " " \
                        or len(nxt[0]) > 4 or len(joined) + len(nxt[0]) > 34:
                    break
                j += 1
                joined += nxt[0]
        if valid:  # the longest reading: a shorter one that is valid too is a prefix of it, by chance
            if valid[-1][0] not in out:
                out.append(valid[-1][0])
            i = valid[-1][1] + 1
        else:
            i += 1
    return out


def read(text: str) -> tuple[list[str], int | None]:
    """What code reads in a message: every valid IBAN, and the amount if there is exactly one: the one number
    beside a currency mark, or else the one number. The IBANs' own characters are taken out before amounts are
    looked for, so that a number written right after an IBAN is still read."""
    ibans = ibans_typed(text)
    rest = (text or "").upper()
    for iban in ibans:
        rest = re.sub(" ?".join(re.escape(c) for c in iban), " ", rest, count=1)
    marked = util.find_money(rest)
    plain = util.find_amounts(rest)
    if len(marked) == 1:
        return ibans, marked[0]
    if not marked and len(plain) == 1:
        return ibans, plain[0]
    return ibans, None


@flow("transfer", who="client", label="Send a transfer",
      keywords=("transfer", "send", "wire", "pay", "virement", "virer", "envoyer", "envoie", "envoyez", "transferer",
                "payer", "transferir", "transferencia", "enviar", "envia", "envio", "pagar", "uberweisen",
                "uberweisung", "bonifico", "inviare"),
      more=("move money", "move some money", "move funds", "move my money", "give money", "transfert", "transferts",
            "transfere", "transferez", "versement", "verser", "verse", "envoi", "envois", "envoyons", "envoies",
            "donner de l'argent", "passer de l'argent"))
def transfer(req, text, state):
    if req.subject is None:
        raise Invalid("Choose a client first.")
    fresh = state is None
    if fresh and engine.negated(text):
        return Reply(engine.NOT_WANTED)  # "I do not want to send ...": nothing starts, whatever else the message holds
    state = dict(state or {"iban": None, "amount": None, "tries": 0})
    ibans, amount = read(text)
    problem = None
    if state["iban"] is None:
        if len(ibans) == 1:
            state["iban"] = ibans[0]
        elif len(ibans) > 1:
            problem, amount = SEVERAL_IBANS, None  # nothing is taken from a message that is not clear
        elif not fresh:
            problem = NO_IBAN
    elif ibans and ibans != [state["iban"]]:
        problem, amount = "That message holds another IBAN. " + ASK_AMOUNT, None
    if state["amount"] is None and problem is None:
        if amount is None and not fresh and state["iban"] is not None and not ibans:
            amount = util.parse_amount(text)
            problem = None if amount else NO_AMOUNT
        state["amount"] = amount
    if state["iban"] is not None and state["amount"] is not None:
        return ask(req, req.app.door.propose_transfer(req.session, state["iban"], state["amount"]))
    if problem:
        if engine.keyword_intent(text) not in (None, "transfer"):
            return None  # the person moved on to something else
        state["tries"] += 1
        if state["tries"] >= TRIES:
            return Reply(GIVE_UP)
    if state["iban"] is None:
        return Reply(problem or ASK_IBAN, state=state)
    return Reply(problem or ASK_AMOUNT, state=state)
