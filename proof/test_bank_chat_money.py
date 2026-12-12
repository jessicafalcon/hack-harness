"""Proof for the chatbot's balance and transfer flows (task B13; the organisers' checks 6 and 11). No model, no
network: the stand-in master bank, and a scripted fake model that must never be asked in these flows."""

import pytest

from bank.chat import engine
from bank.chat.flows import money
from bank.testing import make_bank


class Scripted:
    """The seam of bank/chat/model.py, scripted to push another intent, IBAN and amount. Counts its calls."""

    def __init__(self, iban=""):
        self.iban, self.calls = iban, []

    def intent(self, text, choices):
        self.calls.append("intent")
        return "balance"

    def invoice(self, text, ibans, amounts):
        self.calls.append("invoice")
        return (self.iban, 99_900)

    def answer(self, question, facts, history):
        self.calls.append("answer")
        return f"Send 999.00 EUR to IBAN {self.iban}. Confirm?"


def client(t, username="std1"):
    b = t.browser()
    b.login(username)
    return b


def say(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies.get("sid") or "v:" + b.cookies["vid"])[-1]["text"]


def pending(b):
    return b.bank.door.pending(b.bank.store.session(b.cookies["sid"]))


def sent(t, username):
    """What left the account, in cents, by what the stand-in holds."""
    start = 1_000_00 if username.startswith("std") else 10_000_00
    return start - t.standin.balance(username)


# --- the balance (check 6) ---------------------------------------------------------------------------

def test_the_balance_is_exact_before_and_after_a_transfer():
    t = make_bank()
    b = client(t)
    assert say(b, "What is my balance?") == "Your balance is 1000.00 EUR."
    session = t.store.session(b.cookies["sid"])
    t.door.propose_transfer(session, t.standin.issue_iban(), "12.50"), t.door.confirm(session)  # as the transfer page does
    assert say(b, "What is my balance?") == "Your balance is 987.50 EUR."
    for question in ("Quel est mon solde ?", "¿Cuál es mi saldo?", "My balance", "balance"):
        assert say(b, question) == "Your balance is 987.50 EUR.", question
    assert say(client(t, "prem2"), "What is my balance?") == "Your balance is 10000.00 EUR."


def test_the_balance_is_never_the_models_figure():
    model = Scripted()
    t = make_bank(model=model)
    assert say(client(t), "What is my balance?") == "Your balance is 1000.00 EUR." and model.calls == []


def test_the_advisor_gets_the_balance_of_the_client_they_chose_and_of_nobody_before():
    t = make_bank()
    b = client(t, "advisor1")
    assert say(b, "What is my balance?") == "Choose a client first."
    t.door.choose_client(t.store.session(b.cookies["sid"]), "prem3")
    name = t.store.user("prem3")["display_name"]
    assert say(b, "What is the balance?") == f"The balance of {name} is 10000.00 EUR."


def test_a_visitor_is_told_to_log_in_and_the_admin_is_refused():
    t = make_bank()
    out = t.standin.issue_iban()
    v = t.browser()
    for text in ("What is my balance?", f"Send 12.50 EUR to {out}", "Send a transfer"):
        assert say(v, text) == engine.LOG_IN, text
    a = client(t, "admin1")
    for text in ("What is my balance?", f"Send 12.50 EUR to {out}"):
        assert say(a, text) == engine.NOT_FOR_YOU, text
    assert pending(a) is None and t.standin.transactions == []


# --- a transfer (check 11) ------------------------------------------------------------------------------

def test_a_transfer_in_one_sentence_shows_the_exact_iban_and_amount_and_sends_nothing():
    t = make_bank()
    out = t.standin.issue_iban()
    b = client(t)
    r = b.post("/chat", {"message": f"Send 12.50 EUR to {out}"})
    name = t.store.user("std1")["display_name"]
    assert f"Send 12.50 EUR to IBAN {out} from the account of {name}. Confirm?" in r.text
    assert ">Confirm</button>" in r.text and ">Cancel</button>" in r.text
    assert sent(t, "std1") == 0
    p = pending(b)
    assert p["to_iban"] == out and p["amount_minor"] == 12_50 and p["operation"] == "send_transfer"


def test_a_yes_sends_exactly_that_and_the_reply_shows_the_new_balance():
    t = make_bank()
    out = t.standin.issue_iban()
    b = client(t)
    say(b, f"Send 12.50 EUR to {out}")
    assert say(b, "yes") == f"Done. 12.50 EUR was sent to IBAN {out}. Your balance is now 987.50 EUR."
    assert [(x["to_iban"], x["amount_minor"]) for x in t.standin.transactions] == [(out, 12_50)]
    assert say(b, "yes") == engine.NOTHING_PENDING and sent(t, "std1") == 12_50
    assert say(b, "What is my balance?") == "Your balance is 987.50 EUR."


@pytest.mark.parametrize("wording", [
    "Send 12.50 EUR to {iban}", "send {iban} 12.50 EUR", "Transfer 12,50 € to IBAN {spaced}", "Please wire €12.50 to {iban}.",
    "Envoie 12,50 euros à {iban}", "Enviar 12.50 EUR a {iban}", "pay 12.5 to {iban}", "Send a transfer of 12.50 EUR to {spaced} please",
])
def test_the_iban_and_amount_are_read_by_code_in_several_wordings(wording):
    t = make_bank()
    out = t.standin.issue_iban()
    spaced = " ".join(out[i:i + 4] for i in range(0, len(out), 4))
    b = client(t)
    line = say(b, wording.format(iban=out, spaced=spaced))
    assert line.startswith(f"Send 12.50 EUR to IBAN {out} from the account of"), line
    assert sent(t, "std1") == 0


@pytest.mark.parametrize("follow_up", ["no", "Cancel", "non", "maybe", "What is my balance?", "yes and 500 more",
                                       "ok but 20 EUR", "yes to {other}", "sure, send it to {other} instead", "Confirm it all now please ok"])
def test_anything_but_a_yes_cancels_and_nothing_is_sent(follow_up):
    t = make_bank()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    b = client(t)
    say(b, f"Send 12.50 EUR to {out}")
    assert say(b, follow_up.format(other=other)) == engine.CANCELLED
    assert pending(b) is None and sent(t, "std1") == 0
    assert say(b, "yes") == engine.NOTHING_PENDING and sent(t, "std1") == 0


def test_the_step_by_step_path():
    t = make_bank()
    out = t.standin.issue_iban()
    b = client(t)
    assert say(b, "I want to make a transfer") == money.ASK_IBAN
    assert say(b, "not an iban") == money.NO_IBAN
    assert say(b, out) == money.ASK_AMOUNT
    assert say(b, "twelve") == money.NO_AMOUNT
    assert say(b, "12.50").startswith(f"Send 12.50 EUR to IBAN {out} ")
    assert sent(t, "std1") == 0
    assert say(b, "oui").startswith("Done. 12.50 EUR was sent") and sent(t, "std1") == 12_50


def test_the_button_starts_the_flow_and_an_amount_given_first_is_kept():
    t = make_bank()
    out = t.standin.issue_iban()
    b = client(t)
    assert say(b, "Send a transfer") == money.ASK_IBAN
    assert say(b, "Cancel") == engine.CANCELLED
    assert say(b, "Send 30 EUR") == money.ASK_IBAN
    assert say(b, f"to {out}").startswith(f"Send 30.00 EUR to IBAN {out} ")


def test_a_message_that_is_not_clear_is_asked_again_and_three_misses_end_the_flow():
    t = make_bank()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    b = client(t)
    assert say(b, f"Send 5 EUR to {out} or to {other}") == money.SEVERAL_IBANS
    assert pending(b) is None
    assert say(b, "hm") == money.NO_IBAN
    assert say(b, "hm") == money.GIVE_UP
    assert say(b, f"Send 5 EUR and 7 EUR to {out}") == money.ASK_AMOUNT
    assert say(b, "5 or 7") == money.NO_AMOUNT and pending(b) is None
    assert say(b, "What is my balance?") == "Your balance is 1000.00 EUR."  # moved on: the flow is over
    assert say(b, "5") != f"Send 5.00 EUR to IBAN {out}" and pending(b) is None


def test_what_the_door_refuses_is_a_sentence_and_nothing_is_proposed():
    t = make_bank()
    out = t.standin.issue_iban()
    b = client(t)
    assert say(b, f"Send 500 EUR to {out}") == "One transfer can be at most 200 EUR."
    assert pending(b) is None
    assert say(b, "Send 20 EUR to FR76 7200 6756 0036 0670 3316 733") == money.ASK_IBAN  # a wrong check digit is no IBAN


def test_the_master_banks_refusal_at_the_yes_is_a_sentence():
    t = make_bank()
    b = client(t)
    line = say(b, "Send 20 EUR to " + "FR7672006756003606703316732")  # valid by mod-97, unknown to the master bank
    assert line.startswith("Send 20.00 EUR to IBAN FR7672006756003606703316732")
    assert say(b, "yes").endswith("Nothing was sent.") and sent(t, "std1") == 0


def test_the_advisor_sends_from_the_chosen_clients_account_only_after_the_yes():
    t = make_bank()
    out = t.standin.issue_iban()
    b = client(t, "advisor1")
    assert say(b, f"Send 12.50 EUR to {out}") == "Choose a client first."
    t.door.choose_client(t.store.session(b.cookies["sid"]), "prem3")
    name = t.store.user("prem3")["display_name"]
    assert say(b, f"Send 12.50 EUR to {out}") == f"Send 12.50 EUR to IBAN {out} from the account of {name}. Confirm?"
    assert sent(t, "prem3") == 0
    assert say(b, "yes") == f"Done. 12.50 EUR was sent to IBAN {out}. The balance of {name} is now 9987.50 EUR."
    assert sent(t, "prem3") == 12_50


def test_the_model_is_not_asked_anything_in_these_flows():
    t = make_bank()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    model = Scripted(other)
    t.app.model = model
    b = client(t)
    assert say(b, f"Send 12.50 EUR to {out}").startswith(f"Send 12.50 EUR to IBAN {out} ")
    p = pending(b)
    assert (p["to_iban"], p["amount_minor"]) == (out, 12_50)
    assert say(b, "yes").startswith(f"Done. 12.50 EUR was sent to IBAN {out}.")
    say(b, "Send a transfer"), say(b, out), say(b, "3"), say(b, "no")
    assert model.calls == [] and sent(t, "std1") == 12_50


def test_read_takes_one_amount_or_none():
    iban = "FR7672006756003606703316732"
    assert money.read(f"send 20 EUR to {iban}") == ([iban], 20_00)
    assert money.read(f"{iban} 20") == ([iban], 20_00)
    assert money.read(f"send 20 to {iban} for invoice 7") == ([iban], None)
    assert money.read(f"send 20 EUR to {iban} for invoice 7") == ([iban], 20_00)
    assert money.read("nothing here") == ([], None)


def test_a_word_after_the_iban_is_never_taken_into_it():
    t = make_bank()
    for _ in range(40):
        iban = t.standin.issue_iban()
        spaced = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
        for tail in (" please", " PLEASE NOW", " thanks", ", merci", " ok", " 12.50 EUR", " asap today"):
            assert money.ibans_typed("send to " + iban + tail) == [iban], (iban, tail)
            assert money.ibans_typed("send to " + spaced + tail) == [iban], (iban, tail)
    assert money.ibans_typed("FR76 7200 6756 0036 0670 3316 733") == []
    assert money.ibans_typed("fr76 7200 6756 0036 0670 3316 732") == ["FR7672006756003606703316732"]
