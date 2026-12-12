"""Proof for the profile page (task B7). No model, no network: the stand-in master bank, harmless values."""

from bank.testing import make_bank


def _client(name="std1"):
    t = make_bank()
    b = t.browser()
    b.login(name)
    return t, b


def test_the_page_shows_name_address_and_phone_and_a_form_that_says_what_it_does():
    t, b = _client()
    t.door.profile_change(t.session("std1"), address="1 rue des Lilas, Lyon", phone="0102030405")
    r = b.get("/profile")
    assert r.status == 200
    for text in (t.standin.user("std1")["display_name"], "1 rue des Lilas, Lyon", "0102030405",
                 'action="/profile"', "Save profile", 'name="address"', 'name="phone"', 'name="csrf"'):
        assert text in r.text, text
    assert 'value="0102030405"' in r.text and 'name="display_name"' not in r.text
    assert 'href="/profile"' in b.get("/").text


def test_a_new_phone_and_address_reach_the_master_bank_and_the_page():
    t, b = _client()
    r = b.post("/profile", {"address": "2 quai Neuf, Paris", "phone": "0600000000"})
    assert r.status == 200 and "Profile saved." in r.text
    assert "0600000000" in r.text and "2 quai Neuf, Paris" in r.text
    u = t.standin.user("std1")
    assert (u["phone"], u["address"]) == ("0600000000", "2 quai Neuf, Paris")


def test_the_name_cannot_be_changed_through_this_form():
    t, b = _client()
    before = t.standin.user("std1")["display_name"]
    r = b.post("/profile", {"address": "a", "phone": "1", "display_name": "Someone Else", "name": "Someone Else",
                            "username": "prem1", "user_id": t.standin.user("prem1")["user_id"]})
    assert r.status == 200 and "Someone Else" not in r.text
    assert t.standin.user("std1")["display_name"] == before == t.store.user("std1")["display_name"]
    assert t.standin.user("prem1")["phone"] != "1"  # and nobody else's profile was touched


def test_an_empty_phone_or_address_is_a_sentence_and_changes_nothing():
    t, b = _client()
    b.post("/profile", {"address": "kept address", "phone": "kept phone"})
    for fields in ({"address": "new address", "phone": ""}, {"address": "  ", "phone": "0700"}, {},
                   {"address": "x" * 501, "phone": "0700"}):
        r = b.post("/profile", fields)
        assert r.status == 400 and "Please give an address and a phone number." in r.text and "Profile saved." not in r.text
        u = t.standin.user("std1")
        assert (u["address"], u["phone"]) == ("kept address", "kept phone")


def test_a_visitor_is_sent_to_the_login_page_and_the_admin_is_refused():
    t = make_bank()
    v = t.browser()
    assert v.get("/profile", follow=False).header("Location") == "/login"
    assert v.post("/profile", {"address": "a", "phone": "1"}, follow=False).header("Location") == "/login"
    admin = t.browser()
    admin.login("admin1")
    assert admin.get("/profile").status == 403
    assert admin.post("/profile", {"address": "a", "phone": "1"}).status == 403
    assert 'href="/profile"' not in admin.get("/").text
    assert all(u["phone"] != "1" for u in t.standin.users.values())


def test_a_post_without_the_form_token_changes_nothing():
    t, b = _client()
    assert b.post("/profile", {"address": "a", "phone": "1"}, csrf="guessed").status == 403
    assert b.post("/profile", {"address": "a", "phone": "1"}, origin="https://elsewhere.test").status == 403
    assert t.standin.user("std1")["phone"] != "1"


def test_values_are_escaped():
    t, b = _client()
    nasty = '<b>"x"</b>&'
    r = b.post("/profile", {"address": nasty, "phone": '"><i>'})
    assert r.status == 200 and t.standin.user("std1")["address"] == nasty
    assert "<b>" not in r.text and "<i>" not in r.text
    assert "&lt;b&gt;&quot;x&quot;&lt;/b&gt;&amp;" in r.text and "&quot;&gt;&lt;i&gt;" in r.text
    r = b.post("/profile", {"address": "", "phone": '"><u>'})  # what was typed comes back in the form, escaped
    assert r.status == 400 and "<u>" not in r.text and "&quot;&gt;&lt;u&gt;" in r.text


def test_the_advisor_changes_the_profile_of_the_chosen_client_only():
    t = make_bank()
    b = t.browser()
    b.login("advisor1")
    r = b.get("/profile")
    assert r.status == 400 and "Choose a client first." in r.text
    t.door.choose_client(t.store.session(b.cookies["sid"]), "prem2")
    r = b.post("/profile", {"address": "3 place Verte", "phone": "0800"})
    assert r.status == 200 and "Profile saved." in r.text
    assert t.standin.user("prem2")["phone"] == "0800" and t.standin.user("prem1")["phone"] != "0800"
    assert t.standin.user("advisor1")["phone"] != "0800"
