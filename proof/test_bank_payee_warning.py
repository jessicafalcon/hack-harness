"""t457: the confirmation line warns when an established customer's money is about to go to an account that was
opened by signing up at this bank. A warning only: nothing is refused. Stand-in master bank, no model."""

from bank.door import PAYEE_NOTE
from bank.testing import make_bank


def client(t, username="std1"):
    b = t.browser()
    b.login(username)
    return b


def say(b, text):
    b.post("/chat", {"message": text})
    return b.bank.store.chat(b.cookies.get("sid") or "v:" + b.cookies["vid"])[-1]["text"]


def signed_up(t, username="newcomer"):
    t.door.sign_up(username, "a-long-password-1", "New Comer", "1 Test Street", "0100000000")
    return t.store.user(username)["iban"]


def sent(t, username):
    return (1_000_00 if username.startswith("std") else 10_000_00) - t.standin.balance(username)


def test_a_payment_to_a_sign_up_account_carries_the_note_and_still_goes_through_on_a_yes():
    t = make_bank()
    to = signed_up(t)
    b = client(t)
    line = say(b, f"Send 12.50 EUR to {to}")
    assert PAYEE_NOTE in line and line.endswith("Confirm?") and to in line and sent(t, "std1") == 0
    say(b, "yes")
    assert sent(t, "std1") == 12_50  # a warning, not a refusal


def test_a_payment_to_an_outside_iban_or_to_an_original_user_has_no_note():
    t = make_bank()
    signed_up(t)
    b = client(t)
    for to in (t.standin.issue_iban(), t.store.user("std2")["iban"]):
        line = say(b, f"Send 12.50 EUR to {to}")
        assert PAYEE_NOTE not in line and line.endswith("Confirm?")
        say(b, "cancel")


def test_the_advisor_and_the_transfer_page_show_the_note_too():
    t = make_bank()
    to = signed_up(t)
    adv = t.door.login("advisor1", "pw-advisor1")
    t.door.choose_client(adv, "prem1")
    adv = t.store.session(adv.sid)  # the session as stored, now acting for the client
    assert PAYEE_NOTE in t.door.confirmation_line(t.door.propose_transfer(adv, to, "20.00"))
    s = t.door.login("std3", "pw-std3")
    assert PAYEE_NOTE in t.door.confirmation_line(t.door.propose_transfer(s, to.lower().replace("fr", "FR ", 1), "5"))


def test_a_sign_up_users_own_payments_are_not_marked_and_a_broken_proposal_gives_no_note():
    t = make_bank()
    to = signed_up(t)
    signed_up(t, "second")
    s = t.door.login("second", "a-long-password-1")
    assert PAYEE_NOTE not in t.door.confirmation_line(t.door.propose_transfer(s, to, "1.00"))
    assert t.door.payee_is_signup({}) is False and t.door.payee_is_signup({"from": "nobody", "to_iban": to}) is False
