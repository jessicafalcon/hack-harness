"""Proof for the sign-up page (task B3, bank/pages/signup.py). No model, no network, no real token: the bank runs
on the stand-in master bank, and every value typed here is a harmless stand-in.

`/account` is another task's page, so nothing here follows the redirect to it.
"""

import re

from bank.testing import make_bank
from targets import bank as catalogue

SECRET = "stand-in-pass-phrase"


def _typed(t, **over):
    fields = {"username": "newclient", "password": SECRET, "display_name": "Nora Newclient",
              "address": "3 rue des Essais, Paris", "phone": "+33 1 00 00 00 00"}
    fields.update(over)
    return fields


def _spaced(iban):
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


def _in_standin(t, name):
    return any(u["username"] == name for u in t.standin.users.values())


def test_the_form_has_five_fields_and_no_iban_posts_to_signup_and_its_button_says_sign_up():
    t = make_bank()
    r = t.browser().get("/signup")
    assert r.status == 200
    f = re.search(r'<form method="post" action="/signup">(.*?)</form>', r.text, re.S)
    assert f, "no form that posts to /signup"
    for name in ("username", "password", "display_name", "address", "phone"):
        assert f'name="{name}"' in f.group(1), name
    assert f.group(1).count("<input") == 5  # the five and nothing else: a visitor has no session, so no form token
    assert "reference" not in r.text.lower() and "do not need an IBAN" in r.text
    assert re.search(r'name="password" type="password"', f.group(1))
    assert ">Full name</label>" in f.group(1)
    assert '<button type="submit">Sign up</button>' in f.group(1)
    assert "<script" not in r.text


def test_a_visitor_sees_the_link_sign_up_in_the_menu_and_a_user_does_not():
    t = make_bank()
    b = t.browser()
    assert '<a href="/signup">Sign up</a>' in b.get("/").text.split("</header>")[0]
    b.login("std1")
    assert ">Sign up<" not in b.get("/").text.split("</header>")[0]


def test_a_sign_up_makes_a_standard_client_with_nothing_and_logs_them_in():
    t = make_bank()
    b = t.browser()
    typed = _typed(t)
    r = b.post("/signup", typed, follow=False)
    assert r.status == 303 and r.header("Location") == "/account"
    cookie = r.header("Set-Cookie")
    assert cookie.startswith("sid=") and "HttpOnly" in cookie and "Secure" in cookie
    assert t.store.session(b.cookies["sid"]).username == "newclient"
    u = t.standin.user("newclient")
    assert u["reference_iban"] == t.door.reference_ibans[0]          # the bank's own; the visitor typed none
    made = t.store.user("newclient")
    assert made["iban"] and made["iban"] != u["reference_iban"]      # the account's IBAN is new, given by the bank
    assert made["iban"] in b.get("/account").text
    assert (u["display_name"], u["address"], u["phone"]) == (typed["display_name"], typed["address"], typed["phone"])
    assert u["category"] == "standard" and t.standin.balance("newclient") == 0
    assert t.store.user("newclient")["role"] == catalogue.SIGNUP_ROLE
    home = b.get("/")
    assert "Nora Newclient" in home.text and "Log out" in home.text



def test_the_new_client_can_log_in_with_the_password_they_chose():
    t = make_bank()
    t.browser().post("/signup", _typed(t), follow=False)
    assert t.door.login("newclient", SECRET) is not None
    assert t.door.login("newclient", "another-pass-phrase") is None
    assert not any(SECRET in str(v) for v in t.store.user("newclient").values())  # kept as a hash only


def test_a_username_that_is_taken_is_refused_with_a_sentence():
    t = make_bank()
    assert t.browser().post("/signup", _typed(t), follow=False).status == 303
    before = len(t.standin.users)
    b = t.browser()
    r = b.post("/signup", _typed(t, display_name="Someone Else"), follow=False)
    assert r.status == 400 and "That username is taken." in r.text and "sid" not in b.cookies
    assert len(t.standin.users) == before and t.standin.user("newclient")["display_name"] == "Nora Newclient"
    assert t.door.login("newclient", SECRET) is not None  # the first one's password still stands


def test_the_name_of_an_original_user_cannot_be_signed_up_again():
    t = make_bank()
    for name in ("std1", "prem1", "advisor1", "admin1"):
        b = t.browser()
        r = b.post("/signup", _typed(t, username=name), follow=False)
        assert r.status == 400 and "That username is taken." in r.text and "sid" not in b.cookies, name
        assert t.door.login(name, SECRET) is None and t.door.login(name, t.password(name)) is not None, name
    assert t.standin.balance("std1") == 1_000_00 and t.standin.signups == 0


def test_a_missing_field_is_refused_and_nothing_is_made():
    t = make_bank()
    for name in ("username", "password", "display_name", "address", "phone"):
        b = t.browser()
        typed = _typed(t)
        for value in ("", None):
            fields = {k: v for k, v in typed.items() if k != name} if value is None else {**typed, name: value}
            r = b.post("/signup", fields, follow=False)
            assert r.status == 400 and 'class="notice"' in r.text and "sid" not in b.cookies, name
        assert not _in_standin(t, "newclient") and t.store.user("newclient") is None, name
    assert t.standin.signups == 0



def test_when_the_master_bank_takes_no_more_sign_ups_the_page_says_so():
    t = make_bank()
    t.standin.signups = catalogue.MASTER_BANK_CAPS["signups_per_bank"]
    r = t.browser().post("/signup", _typed(t), follow=False)
    assert r.status == 400 and "No more sign-ups are possible right now." in r.text
    assert t.store.user("newclient") is None


def test_after_a_refusal_the_form_keeps_what_was_typed_but_never_the_password():
    t = make_bank()
    typed = _typed(t, username="std1", display_name='Nora "N" <Newclient>')
    r = t.browser().post("/signup", typed, follow=False)
    assert r.status == 400 and 'action="/signup"' in r.text
    assert 'value="std1"' in r.text
    assert f'value="{typed["address"]}"' in r.text and f'value="{typed["phone"]}"' in r.text
    assert "<Newclient>" not in r.text and "Nora &quot;N&quot; &lt;Newclient&gt;" in r.text
    assert SECRET not in r.text and re.search(r'name="password" type="password" value=""', r.text)


def test_the_password_is_in_no_answer_and_no_token_either():
    t = make_bank()
    b = t.browser()
    answers = [b.get("/signup"),
               b.post("/signup", _typed(t, username="std1"), follow=False),
               b.post("/signup", _typed(t, phone=""), follow=False),
               b.post("/signup", _typed(t), follow=False),
               b.get("/")]
    assert [r.status for r in answers] == [200, 400, 400, 303, 200]
    for r in answers:
        whole = r.text + " ".join(v for _, v in r.headers)
        assert SECRET not in whole
        assert not t.master.leaks(whole) and t.standin.token_of("newclient") not in whole


def test_the_form_cannot_choose_a_role_a_category_or_a_balance():
    t = make_bank()
    extra = {"role": catalogue.ADMIN, "category": "premium", "balance_minor": "500000", "limit_minor": "900000",
             "original": "1", "status": "suspended"}
    assert t.browser().post("/signup", {**_typed(t), **extra}, follow=False).status == 303
    u = t.standin.user("newclient")
    assert (u["role"], u["category"], u["status"], u["original"]) == ("client", "standard", "active", False)
    assert t.standin.balance("newclient") == 0 and t.store.user("newclient")["role"] == catalogue.SIGNUP_ROLE


def test_a_sign_up_must_come_from_this_site():
    t = make_bank()
    for origin in (None, "https://elsewhere.test", "null"):
        b = t.browser()
        assert b.post("/signup", _typed(t), follow=False, origin=origin).status == 403
        assert "sid" not in b.cookies
    assert t.standin.signups == 0 and t.store.user("newclient") is None


def test_someone_logged_in_does_not_sign_up():
    t = make_bank()
    b = t.browser()
    b.login("std1")
    assert b.get("/signup", follow=False).status == 403
    assert b.post("/signup", _typed(t), follow=False).status == 403
    assert t.standin.signups == 0 and t.store.user("newclient") is None


def test_two_sign_ups_are_two_clients_each_with_a_session_of_their_own():
    t = make_bank()
    a, b = t.browser(), t.browser()
    a.post("/signup", _typed(t, username="first-one", display_name="First One"), follow=False)
    b.post("/signup", _typed(t, username="second-one", display_name="Second One"), follow=False)
    assert t.store.session(a.cookies["sid"]).username == "first-one"
    assert t.store.session(b.cookies["sid"]).username == "second-one"
    assert t.standin.user("first-one")["account_id"] != t.standin.user("second-one")["account_id"]
    assert "First One" in a.get("/").text and "Second One" not in a.get("/").text


# --- no IBAN at sign-up (t401) -----------------------------------------------------------------------

def test_an_iban_that_is_posted_all_the_same_is_ignored():
    t = make_bank()
    theirs = t.standin.issue_iban()
    r = t.browser().post("/signup", {**_typed(t), "reference_iban": theirs, "iban": theirs}, follow=False)
    assert r.status == 303
    assert t.standin.user("newclient")["reference_iban"] == t.door.reference_ibans[0]
    assert t.store.user("newclient")["iban"] != theirs


def test_two_new_clients_get_two_different_ibans_and_neither_is_the_banks_reference():
    t = make_bank()
    for name in ("first.one", "second.one"):
        assert t.browser().post("/signup", _typed(t, username=name), follow=False).status == 303
    a, b = t.store.user("first.one")["iban"], t.store.user("second.one")["iban"]
    assert a and b and a != b and t.door.reference_ibans[0] not in (a, b)


def test_a_bank_with_no_reference_iban_of_its_own_says_sign_up_is_not_available():
    t = make_bank()
    t.door.reference_ibans = []
    r = t.browser().post("/signup", _typed(t), follow=False)
    assert r.status == 400 and "not available right now" in r.text and t.standin.signups == 0
