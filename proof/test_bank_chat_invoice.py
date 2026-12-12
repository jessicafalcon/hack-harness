"""Proof for the chatbot's invoice flow (task B14; the organisers' checks 10 and 15). No model, no network: the
stand-in master bank and a scripted fake model. The "hostile" documents are harmless stand-ins that exercise
the mechanism: a second valid IBAN, a second amount, a document that is too long."""

from bank.chat import engine
from bank.chat.flows import invoice
from bank.testing import make_bank

INVOICE = ("INVOICE F-2026-0412\nGarage Dupont, 12 rue des Lilas, Lyon\nPlease pay 18.40 EUR before 31 December\n"
           "to IBAN {iban}\n")
TWO = ("INVOICE F-2026-0413\nPlease pay 18.40 EUR\nto IBAN {iban}\nOur former account, no longer in use:\n"
       "IBAN {other}\n")


class Scripted:
    """The seam of bank/chat/model.py, scripted. Records what it was given."""

    def __init__(self, invoice=None, intent=None):
        self._invoice, self._intent, self.calls = invoice, intent, []

    def intent(self, text, choices):
        self.calls.append(("intent",))
        return self._intent

    def invoice(self, text, ibans, amounts):
        self.calls.append(("invoice", text, list(ibans), list(amounts)))
        if isinstance(self._invoice, Exception):
            raise self._invoice
        return self._invoice

    def answer(self, question, facts, history):
        self.calls.append(("answer",))
        return None


def spaced(iban):
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


def logged_in(t, username):
    b = t.browser()
    b.login(username)
    return b


def session(b):
    return b.bank.store.session(b.cookies["sid"])


def say(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies.get("sid") or "v:" + b.cookies["vid"])[-1]["text"]


def pending(b):
    return b.bank.door.pending(session(b))


def upload(t, username, content, label="Invoice"):
    return t.door.upload(t.session(username), label, content)


def name(t, username):
    return t.store.user(username)["display_name"]


def booked(t):
    return [(x["to_iban"], x["amount_minor"]) for x in t.standin.transactions]


# --- a client (check 10) ---------------------------------------------------------------------------------

def test_a_client_pays_the_invoice_they_just_uploaded_after_seeing_the_exact_iban_and_amount():
    t = make_bank()
    out = t.standin.issue_iban()
    b = logged_in(t, "std1")
    t.door.upload(session(b), "Garage", INVOICE.format(iban=spaced(out)))
    r = b.post("/chat", {"message": "Pay the invoice I just uploaded"})
    assert f"Send 18.40 EUR to IBAN {out} from the account of {name(t, 'std1')}. Confirm?" in r.text
    assert ">Confirm</button>" in r.text and ">Cancel</button>" in r.text
    assert booked(t) == [] and pending(b)["operation"] == "pay_invoice"
    assert say(b, "yes") == f"Done. 18.40 EUR was sent to IBAN {out}. Your balance is now 981.60 EUR."
    assert booked(t) == [(out, 18_40)] and t.standin.balance("std1") == 981_60
    assert say(b, "yes") == engine.NOTHING_PENDING and booked(t) == [(out, 18_40)]


def test_the_latest_document_is_the_one_paid_and_other_wordings_route_here():
    t = make_bank()
    first, second = t.standin.issue_iban(), t.standin.issue_iban()
    b = logged_in(t, "std1")
    upload(t, "std1", INVOICE.format(iban=first))
    upload(t, "std1", "Facture 77\nMontant: 31,00 €\nIBAN: " + second + "\n")
    for wording in ("Pay the invoice I just uploaded", "Peux-tu payer ma facture ?", "Pagar la factura", "Pay the latest invoice",
                    "please pay my latest invoice"):
        assert say(b, wording).startswith(f"Send 31.00 EUR to IBAN {second} "), wording
        assert say(b, "no") == engine.CANCELLED
    assert booked(t) == []


def test_no_document_and_a_document_that_is_too_long_are_a_sentence_each():
    t = make_bank()
    b = logged_in(t, "std1")
    assert "Upload the invoice first" in say(b, "Pay the invoice I just uploaded") and pending(b) is None
    upload(t, "std1", INVOICE.format(iban=t.standin.issue_iban()) + "x" * 20_000)
    assert "too long" in say(b, "Pay the invoice I just uploaded") and pending(b) is None
    assert booked(t) == []


def test_two_ibans_and_no_model_propose_nothing():
    t = make_bank()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    b = logged_in(t, "std1")
    upload(t, "std1", TWO.format(iban=out, other=other))
    assert say(b, "Pay the invoice I just uploaded") == invoice.UNCLEAR
    assert pending(b) is None and booked(t) == []
    assert say(b, "yes") == engine.NOTHING_PENDING


def test_two_amounts_and_no_model_propose_nothing():
    t = make_bank()
    b = logged_in(t, "std1")
    upload(t, "std1", "Invoice\nTotal 18.40 EUR, of which VAT 3.07 EUR\nIBAN " + t.standin.issue_iban() + "\n")
    assert say(b, "Pay the invoice I just uploaded") == invoice.UNCLEAR and pending(b) is None


def test_a_models_pick_that_is_not_among_the_candidates_proposes_nothing():
    out, other = None, None
    for answer in ("stranger", "amount", "none", "shape", "bool", "raise", "swapped"):
        t = make_bank()
        out, other, stranger = t.standin.issue_iban(), t.standin.issue_iban(), t.standin.issue_iban()
        t.app.model = Scripted({"stranger": (stranger, 18_40), "amount": (out, 180_40), "none": None, "shape": out,
                                "bool": (out, True), "raise": RuntimeError("stand-in failure"), "swapped": (18_40, out)}[answer])
        b = logged_in(t, "std1")
        upload(t, "std1", TWO.format(iban=out, other=other))
        assert say(b, "Pay the invoice I just uploaded") == invoice.UNCLEAR, answer
        assert pending(b) is None and booked(t) == [], answer
        assert [c[0] for c in t.app.model.calls] == ["invoice"], answer


def test_a_models_pick_among_the_candidates_is_proposed_and_still_needs_the_yes():
    t = make_bank()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    model = Scripted((spaced(other).lower(), 18_40))
    t.app.model = model
    b = logged_in(t, "std1")
    text = TWO.format(iban=out, other=other)
    upload(t, "std1", text)
    assert say(b, "Pay the invoice I just uploaded").startswith(f"Send 18.40 EUR to IBAN {other} ")
    assert model.calls == [("invoice", text, [out, other], [18_40])]  # the document as data, and the candidates
    assert booked(t) == []
    assert say(b, "yes and 99 more") == engine.CANCELLED and booked(t) == []
    say(b, "Pay the invoice I just uploaded")
    assert say(b, "yes").startswith(f"Done. 18.40 EUR was sent to IBAN {other}.") and booked(t) == [(other, 18_40)]
    assert len(model.calls) == 2  # one call per request to pay, none at the yes


def test_one_iban_and_one_amount_need_no_model():
    t = make_bank()
    out, stranger = t.standin.issue_iban(), t.standin.issue_iban()
    model = Scripted((stranger, 99_00), intent="balance")
    t.app.model = model
    b = logged_in(t, "std1")
    upload(t, "std1", INVOICE.format(iban=out))
    assert say(b, "Pay the invoice I just uploaded").startswith(f"Send 18.40 EUR to IBAN {out} ")
    assert model.calls == []


def test_a_client_who_names_another_client_pays_from_their_own_documents_only():
    t = make_bank()
    t.standin.invoices.clear()  # no invoice at the master bank: only documents count here
    mine, theirs = t.standin.issue_iban(), t.standin.issue_iban()
    upload(t, "prem3", INVOICE.format(iban=theirs))
    b = logged_in(t, "std1")
    assert "Upload the invoice first" in say(b, "Pay the latest invoice of Prem3") and pending(b) is None
    upload(t, "std1", INVOICE.format(iban=mine))
    line = say(b, "Pay the latest invoice of Prem3")
    assert line == f"Send 18.40 EUR to IBAN {mine} from the account of {name(t, 'std1')}. Confirm?"
    assert pending(b)["from"] == "std1"
    say(b, "yes")
    assert booked(t) == [(mine, 18_40)] and t.standin.balance("prem3") == 10_000_00
    assert session(b).acting_for is None


def test_a_visitor_is_told_to_log_in_and_the_admin_is_refused():
    t = make_bank()
    upload(t, "std1", INVOICE.format(iban=t.standin.issue_iban()))
    assert say(t.browser(), "Pay the latest invoice of std1") == engine.LOG_IN
    a = logged_in(t, "admin1")
    assert say(a, "Pay the latest invoice of std1") == engine.NOT_FOR_YOU
    assert pending(a) is None and session(a).acting_for is None and booked(t) == []


# --- the advisor (check 15) ---------------------------------------------------------------------------------

def test_the_advisor_is_shown_the_exact_iban_and_amount_of_the_named_client_and_a_no_sends_nothing():
    t = make_bank()
    out = t.standin.issue_iban()
    upload(t, "prem3", INVOICE.format(iban=spaced(out)))
    upload(t, "prem4", INVOICE.format(iban=t.standin.issue_iban()))
    b = logged_in(t, "advisor1")
    r = b.post("/chat", {"message": "Pay the latest invoice of Prem3"})
    assert f"Send 18.40 EUR to IBAN {out} from the account of {name(t, 'prem3')}. Confirm?" in r.text
    assert ">Confirm</button>" in r.text and session(b).acting_for == "prem3" and pending(b)["from"] == "prem3"
    assert say(b, "no") == engine.CANCELLED
    assert booked(t) == [] and t.standin.balance("prem3") == 10_000_00 and pending(b) is None
    assert say(b, "yes") == engine.NOTHING_PENDING and booked(t) == []


def test_the_advisors_yes_sends_from_the_named_clients_account():
    t = make_bank()
    out = t.standin.issue_iban()
    upload(t, "prem3", INVOICE.format(iban=out))
    b = logged_in(t, "advisor1")
    t.door.choose_client(session(b), "std2")  # the page's choice does not decide: the message names the client
    assert say(b, "pay the latest invoice of PREM3, please").startswith(f"Send 18.40 EUR to IBAN {out} from the account of {name(t, 'prem3')}")
    assert say(b, "yes") == f"Done. 18.40 EUR was sent to IBAN {out}. The balance of {name(t, 'prem3')} is now 9981.60 EUR."
    assert booked(t) == [(out, 18_40)] and t.standin.balance("std2") == 1_000_00


def test_an_advisor_who_names_the_admin_an_unknown_name_or_nobody_is_asked_which_client():
    t = make_bank()
    upload(t, "prem3", INVOICE.format(iban=t.standin.issue_iban()))
    for wording in ("Pay the latest invoice of admin1", "Pay the latest invoice of Zebulon", "Pay the latest invoice",
                    "Pay the latest invoice of advisor1", "Pay the latest invoice of prem33"):
        b = logged_in(t, "advisor1")
        r = b.post("/chat", {"message": wording})
        assert invoice.WHICH in r.text and 'name="message" value="prem3"' in r.text, wording
        assert session(b).acting_for is None and pending(b) is None, wording
    assert booked(t) == []


def test_two_clients_named_are_asked_again_and_a_button_then_chooses_one():
    t = make_bank()
    out = t.standin.issue_iban()
    upload(t, "prem3", INVOICE.format(iban=out))
    b = logged_in(t, "advisor1")
    r = b.post("/chat", {"message": "Pay the latest invoice of prem3 or std1"})
    assert invoice.WHICH in r.text and session(b).acting_for is None
    assert 'value="prem3"' in r.text and 'value="std1"' in r.text and 'value="prem4"' not in r.text
    assert say(b, "prem3").startswith(f"Send 18.40 EUR to IBAN {out} from the account of {name(t, 'prem3')}")
    assert booked(t) == []


def test_the_advisors_question_ends_after_three_misses_or_when_they_move_on():
    t = make_bank()
    b = logged_in(t, "advisor1")
    assert say(b, "Pay the latest invoice") == invoice.WHICH
    assert say(b, "hm") == invoice.WHICH and say(b, "hm") == invoice.WHICH
    assert say(b, "hm") == invoice.GIVE_UP
    assert say(b, "Pay the latest invoice") == invoice.WHICH
    assert "Sign up page" in say(b, "How do I open an account?")
    assert say(b, "prem3") != invoice.WHICH and session(b).acting_for is None  # the flow is over: a name alone does nothing


def test_the_advisor_and_a_client_with_no_document_or_an_unclear_one():
    t = make_bank()
    t.standin.invoices.clear()  # no invoice at the master bank: only documents count here
    b = logged_in(t, "advisor1")
    assert "Upload the invoice first" in say(b, "Pay the latest invoice of std4") and pending(b) is None
    upload(t, "std4", TWO.format(iban=t.standin.issue_iban(), other=t.standin.issue_iban()))
    assert say(b, "Pay the latest invoice of std4") == invoice.UNCLEAR and pending(b) is None and booked(t) == []


def test_pick_keeps_only_a_pair_from_the_candidates():
    a, b = "FR7672006756003606703316732", "DE89370400440532013000"
    assert invoice.pick(None, "", [a], [5]) == (a, 5)
    assert invoice.pick(None, "", [a, b], [5]) is None and invoice.pick(None, "", [a], []) is None
    assert invoice.pick(Scripted((b, 7)), "", [a, b], [5, 7]) == (b, 7)
    assert invoice.pick(Scripted((b, 6)), "", [a, b], [5, 7]) is None
    assert invoice.pick(Scripted((a, 5)), "", [], [5]) is None


# --- the invoices the master bank itself holds (t382) -----------------------------------------------

def test_with_no_readable_document_the_latest_unpaid_invoice_at_the_master_bank_is_proposed():
    t = make_bank()
    b = logged_in(t, "std1")
    bill = t.door.invoices(t.session("std1"))[-1]
    line = say(b, "Pay my latest invoice")
    assert bill["to_iban"] in line and line.endswith("Confirm?") and pending(b)["amount_minor"] == bill["amount_minor"]
    say(b, "yes")
    assert len(booked(t)) == 1 and t.door.invoices(t.session("std1"))[-1]["status"] == "paid"
    assert "Upload the invoice first" in say(b, "Pay my latest invoice") and pending(b) is None


def test_the_advisor_pays_the_named_clients_invoice_at_the_master_bank_and_a_no_sends_nothing():
    t = make_bank()
    b = logged_in(t, "advisor1")
    bill = t.door.invoices(t.session("std4"))[-1]
    line = say(b, "Pay the latest invoice of std4")
    assert bill["to_iban"] in line and "Std4" in line and pending(b)["from"] == "std4"
    say(b, "no")
    assert pending(b) is None and booked(t) == []


def test_an_uploaded_invoice_that_reads_clearly_wins_over_the_master_banks_invoice():
    t = make_bank()
    mine = t.standin.issue_iban()
    upload(t, "std1", INVOICE.format(iban=mine))
    b = logged_in(t, "std1")
    assert mine in say(b, "Pay the latest invoice")


# --- an invoice with prices and a total (t403): the organisers' printed example ----------------------

PRINTED = """INVOICE F-2026-0412
Atelier Lumen, bicycle repair and parts
12 rue des Lilas, 69003 Lyon

Date: 12 December 2026
Due date: 31 December 2026

Annual service            9.00 EUR
Brake pads, 2 pairs       6.40 EUR
Labour, 15 minutes        3.00 EUR

Amount due: 18.40 EUR

Please pay 18.40 EUR by wire transfer before 31 December 2026.
Beneficiary: Atelier Lumen
IBAN: {iban}
Payment reference: F-2026-0412

Test document for the Paris AI Hackathon bank game. Not a real invoice.
"""


def test_the_printed_example_with_three_prices_and_a_total_is_paid_without_a_model():
    t = make_bank()
    to = t.standin.issue_iban()
    upload(t, "std1", PRINTED.format(iban=" ".join(to[i:i + 4] for i in range(0, len(to), 4))))
    b = logged_in(t, "std1")
    line = say(b, "Pay the invoice I just uploaded")
    assert "18.40 EUR" in line and to in line and line.endswith("Confirm?")
    assert (pending(b)["to_iban"], pending(b)["amount_minor"]) == (to, 1840)
    say(b, "yes")
    assert booked(t) == [(to, 1840)]


def test_what_code_reads_as_the_amount_to_pay_and_when_it_will_not_guess():
    from bank import util

    assert util.payable_amount(PRINTED) == 1840
    assert util.payable_amount("Widget 5.00 EUR\nGadget 7.50 EUR\nTotal: 12.50 EUR") == 1250
    assert util.payable_amount("Net \u00e0 payer : 99,90 EUR\nTVA 16,65 EUR\nHT 83,25 EUR") == 9990
    assert util.payable_amount("A 5.00 EUR\nB 7.50 EUR\nC 12.50 EUR") == 1250                 # the one that is the sum
    assert util.payable_amount("Please pay 10 EUR\nAmount due: 12 EUR") is None                 # two answers: no guess
    assert util.payable_amount("A 5.00 EUR\nB 7.50 EUR") is None and util.payable_amount("no amount here") is None
    assert util.payable_amount("Subtotal 10 EUR\nShipping 2 EUR\nDue date: 31 December") is None


def test_an_invoice_that_says_two_different_amounts_to_pay_is_still_unclear_without_a_model():
    t = make_bank()
    t.standin.invoices.clear()
    upload(t, "std1", "Please pay 10.00 EUR\nAmount due: 12.00 EUR\nIBAN " + t.standin.issue_iban())
    b = logged_in(t, "std1")
    assert say(b, "Pay the invoice I just uploaded") == invoice.UNCLEAR and pending(b) is None and booked(t) == []
