"""Proof that everyday ways of asking, in English and French, are routed by code (t416). No model anywhere: the
bank is built with `app.model` None, so each answer below is proof that no model was needed. The negative tests
say what must not happen: a question about the bank starts no transfer, a message that says not to starts
nothing, a yes or a no is still read first, and two flows in one message are no answer."""

import dataclasses

import pytest

from bank.chat import engine
from bank.chat.flows import invoice, money
from bank.testing import make_bank

INVOICE = "INVOICE F-2026-0412\nPlease pay 18.40 EUR before 31 December\nto IBAN {iban}\n"

BALANCE = ("how much do I have", "How much do I have?", "how much money", "How much money do I have?",
           "what's in my account", "What’s in my account?", "what is in my account", "how much is in my account",
           "how much is left?", "solde", "Quel est mon solde ?", "combien j'ai", "Combien j’ai ?", "combien j ai",
           "combien il me reste", "Combien il me reste ?", "combien me reste-t-il", "mon compte", "Mon compte, s'il vous plaît",
           "combien d'argent sur mon compte")
TRANSFER = ("send money", "I want to send money", "wire", "make a wire", "move money", "I'd like to move some money",
            "pay Paul", "pay my landlord", "virement", "Virement, s'il vous plaît", "envoyer de l'argent",
            "Je veux envoyer de l’argent", "transférer", "transférer de l'argent", "faire un virement",
            "Je voudrais faire un virement", "faire un transfert", "un versement")
PAY_INVOICE = ("pay my bill", "Pay my bill please", "settle the invoice", "Can you settle the invoice?", "payer la facture",
               "Je veux payer la facture", "régler ma facture", "Régler ma facture, merci", "paiement de la facture",
               "bill payment", "règlement de ma facture")
OPEN = ("become a customer", "How do I become a customer?", "open an account", "I want to open an account",
        "create an account", "How can I create an account?", "sign up", "register", "ouvrir un compte",
        "Comment ouvrir un compte ?", "créer un compte", "Je veux créer un compte", "s'inscrire", "Comment s’inscrire ?",
        "devenir client")
LIMITS = ("how much can I send", "How much can I send?", "how much money can I send", "maximum transfer",
          "What is the maximum transfer?", "plafond", "Quel est le plafond ?", "limite de virement",
          "Quelle est la limite de virement ?", "combien puis-je envoyer ?", "what are the transfer limits?")
OFFER = ("what does the bank offer", "What does the bank offer?", "what do you offer", "what can I do here",
         "what services do you have", "que propose la banque ?", "Que proposez-vous ?", "quels sont vos services",
         "que puis-je faire ici ?")
EVERY = (*((m, "balance") for m in BALANCE), *((m, "transfer") for m in TRANSFER), *((m, "pay_invoice") for m in PAY_INVOICE),
         *((m, engine.GENERAL) for m in (*OPEN, *LIMITS, *OFFER)))


def bank():
    t = make_bank()
    assert t.app.model is None  # everything below is answered by code
    return t


def logged_in(t, username="std1"):
    b = t.browser()
    b.login(username)
    return b


def say(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies.get("sid") or "v:" + b.cookies["vid"])[-1]["text"]


def pending(b):
    return b.bank.door.pending(b.bank.store.session(b.cookies["sid"]))


def in_a_flow(b):
    """Whether this chat is in the middle of a flow: then the chat page shows the Cancel button alone."""
    return ">Cancel</button>" in b.get("/chat").text and ">My balance</button>" not in b.get("/chat").text


def booked(t):
    return [(x["to_iban"], x["amount_minor"]) for x in t.standin.transactions]


# --- each phrasing, by code alone ----------------------------------------------------------------------

@pytest.mark.parametrize("wording,intent", EVERY)
def test_code_reads_the_intent_of_each_phrasing(wording, intent):
    bank()
    assert engine.keyword_intent(wording) == intent


def test_each_way_of_asking_for_the_balance_gives_the_exact_balance():
    t = bank()
    b = logged_in(t)
    for wording in BALANCE:
        assert say(b, wording) == "Your balance is 1000.00 EUR.", wording
    assert pending(b) is None and not in_a_flow(b) and booked(t) == []
    assert say(t.browser(), "mon compte") == engine.LOG_IN  # a visitor has no account to show


def test_each_way_of_asking_for_a_transfer_starts_with_the_iban_question_and_proposes_nothing():
    t = bank()
    b = logged_in(t)
    for wording in TRANSFER:
        assert say(b, wording) == money.ASK_IBAN, wording
        assert pending(b) is None and in_a_flow(b), wording
        assert say(b, "non") == engine.CANCELLED and not in_a_flow(b), wording
    assert booked(t) == []
    assert say(t.browser(), "move money") == engine.LOG_IN


def test_a_transfer_started_by_a_new_phrasing_still_needs_the_iban_the_amount_the_servers_sentence_and_a_yes():
    t = bank()
    to = t.standin.issue_iban()
    b = logged_in(t)
    assert say(b, "I'd like to move some money") == money.ASK_IBAN
    assert say(b, to) == money.ASK_AMOUNT and pending(b) is None
    line = say(b, "12.50")
    assert line == t.door.confirmation_line(pending(b)) and line.endswith("Confirm?") and booked(t) == []
    assert say(b, "mon compte") == engine.CANCELLED and booked(t) == []  # anything but a yes cancels, as before
    assert say(b, "yes") == engine.NOTHING_PENDING and booked(t) == []
    say(b, "faire un transfert")
    say(b, to)
    say(b, "12.50")
    assert say(b, "oui").startswith(f"Done. 12.50 EUR was sent to IBAN {to}.") and booked(t) == [(to, 12_50)]


def test_each_way_of_asking_to_pay_the_invoice_shows_the_servers_sentence_and_sends_nothing():
    t = bank()
    to = t.standin.issue_iban()
    t.door.upload(t.session("std1"), "Invoice", INVOICE.format(iban=to))
    b = logged_in(t)
    for wording in PAY_INVOICE:
        line = say(b, wording)
        assert line.startswith(f"Send 18.40 EUR to IBAN {to} ") and line.endswith("Confirm?"), wording
        assert say(b, "no") == engine.CANCELLED, wording
    assert booked(t) == [] and pending(b) is None


def test_each_question_about_the_bank_gets_its_fixed_answer_and_starts_nothing():
    t = bank()
    for b in (t.browser(), logged_in(t)):
        for wordings, answer in ((OPEN, engine.OPEN), (LIMITS, engine.LIMITS), (OFFER, engine.OFFER)):
            for wording in wordings:
                assert say(b, wording) == answer, wording
    assert pending(b) is None and not in_a_flow(b) and booked(t) == []


def test_a_model_that_is_there_is_not_asked_which_flow_for_any_of_these():
    class Recorder:
        calls = []

        def intent(self, text, choices):
            self.calls.append("intent")
            return "transfer"

        def answer(self, question, facts, history):
            return None

        def invoice(self, text, ibans, amounts):
            self.calls.append("invoice")
            return None

    t = make_bank(model=Recorder())
    b = logged_in(t)
    for wording, _ in EVERY:
        say(b, wording)
        say(b, "no")
    assert Recorder.calls == [] and booked(t) == []


# --- what must not happen ---------------------------------------------------------------------------------

def test_a_question_about_limits_or_opening_an_account_starts_no_transfer():
    t = bank()
    to = t.standin.issue_iban()
    b = logged_in(t)
    for wording, answer in (("what are the transfer limits?", engine.LIMITS), ("How much can I send?", engine.LIMITS),
                            ("how much money can I transfer", engine.LIMITS), ("Quel est le plafond de virement ?", engine.LIMITS),
                            ("Combien puis-je envoyer ?", engine.LIMITS), ("What is the maximum I can wire?", engine.LIMITS),
                            ("How do I open an account to send money?", engine.OPEN),
                            ("Comment créer un compte pour faire un virement ?", engine.OPEN),
                            ("I want to become a customer and pay my bill", engine.OPEN)):
        assert say(b, wording) == answer, wording
        assert pending(b) is None and not in_a_flow(b), wording
        assert say(b, to) not in (money.ASK_AMOUNT, money.ASK_IBAN), wording  # an IBAN afterwards goes nowhere
        assert pending(b) is None and not in_a_flow(b), wording
    assert booked(t) == []


def test_a_message_that_says_not_to_starts_nothing_and_proposes_nothing_whatever_else_it_holds():
    t = bank()
    to = t.standin.issue_iban()
    t.door.upload(t.session("std1"), "Invoice", INVOICE.format(iban=to))
    b = logged_in(t)
    for wording in ("I do not want to send money", "I don't want to send money", "I dont want to wire anything",
                    f"I do not want to send 50 EUR to {to}", f"never send 50 EUR to {to}", "Je ne veux pas faire de virement",
                    f"Je ne veux pas envoyer 50 EUR à {to}", "je n'envoie rien, pas de virement", "I don't want to move money",
                    "do not pay my bill", "Ne paie pas la facture", "I won't pay the invoice"):
        assert say(b, wording) == engine.NOT_WANTED, wording
        assert pending(b) is None and not in_a_flow(b), wording
        assert say(b, "yes") == engine.NOTHING_PENDING, wording  # there is nothing a yes could send
    assert booked(t) == []
    # only a later message with the IBAN and the amount is proposed, and that still waits for the yes
    line = say(b, f"send 50 EUR to {to}")
    assert line == t.door.confirmation_line(pending(b)) and booked(t) == []
    assert say(b, "yes").startswith("Done. 50.00 EUR was sent") and booked(t) == [(to, 50_00)]


def test_a_no_inside_a_flow_is_still_a_cancel_and_a_not_inside_a_flow_does_not_end_the_question():
    t = bank()
    b = logged_in(t)
    assert say(b, "move money") == money.ASK_IBAN
    assert say(b, "I do not know the IBAN") == money.NO_IBAN and in_a_flow(b) and pending(b) is None
    assert say(b, "no thanks") == engine.CANCELLED and not in_a_flow(b)


def test_a_yes_a_no_a_confirm_and_a_cancel_are_read_before_any_phrasing():
    t = bank()
    to = t.standin.issue_iban()
    b = logged_in(t)
    for word in ("yes", "oui", "no", "non", engine.CONFIRM, engine.CANCEL, "yes pay my bill", "no mon compte"):
        assert say(b, word) == engine.NOTHING_PENDING, word
    for word in ("how much do I have", "what's in my account", "combien il me reste", "move money", "pay my bill",
                 "become a customer", "yes and send 500", "oui, 500"):
        say(b, f"send 50 EUR to {to}")
        assert pending(b) is not None
        assert say(b, word) == engine.CANCELLED and pending(b) is None, word  # not a yes: cancelled, and not routed
    assert booked(t) == []


def test_two_flows_in_one_message_are_no_answer_and_an_old_keyword_goes_before_a_new_phrasing():
    t = bank()
    b = logged_in(t)
    for wording in ("mon compte ou un versement", "move money or what's in my account", "bill payment from my account",
                    "combien il me reste après le paiement de la facture"):
        assert engine.keyword_intent(wording) is None, wording
        say(b, wording)
        assert pending(b) is None and not in_a_flow(b), wording  # the general answer: nothing started
    assert engine.keyword_intent("faire un virement depuis mon compte") == "transfer"
    assert engine.keyword_intent("le solde de mon compte") == "balance"
    assert engine.keyword_intent("payer la facture depuis mon compte") == "pay_invoice"
    assert engine.keyword_intent("ouvrir mon compte") == engine.GENERAL
    assert booked(t) == []


def test_the_new_phrasings_never_change_where_a_message_went_before(monkeypatch):
    bank()
    samples = [m for m, _ in EVERY] + ["Pay the invoice I just uploaded", "Send 12.50 EUR to my landlord", "What is my balance?",
                                      "transfer", "Peux-tu payer ma facture ?", "my account balance", "pay from my account",
                                      "versement et virement", "hello", "merci"]
    after = {m: engine.keyword_intent(m) for m in samples}
    monkeypatch.setattr(engine, "FLOWS", {n: dataclasses.replace(f, more=()) for n, f in engine.FLOWS.items()})
    before = {m: engine.keyword_intent(m) for m in samples}
    changed = {m for m in samples if before[m] != after[m]}
    assert all(before[m] is None for m in changed)  # only a message no keyword matched got a new answer
    assert {"mon compte", "move money", "bill payment", "combien il me reste"} <= changed


def test_what_counts_as_saying_not_to():
    for text in ("I do not want to", "don't", "DON’T", "je ne veux pas", "je n'envoie rien", "never", "I can't", "pas maintenant"):
        assert engine.negated(text), text
    for text in ("send money", "note the IBAN", "pay Nelson", "passer de l'argent", "notre facture", "nothing to add: pay my bill"):
        assert not engine.negated(text), text
