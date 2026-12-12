"""Proof for the admin's page (task B10). No model, no network: the stand-in master bank, harmless values."""

import html

from bank.testing import make_bank
from bank.web import SORRY
from targets import bank as catalogue

PASSWORD = "a stand-in password"
NEW = {"username": "created1", "password": PASSWORD, "display_name": "Created One", "address": "1 rue X",
       "phone": "0102", "category": "standard"}
ACTIONS = (("category", {"category": "premium"}), ("limit", {"limit": "50"}), ("status", {"status": "suspended"}), ("close", {}))


def _admin():
    t = make_bank()
    b = t.browser()
    b.login("admin1")
    return t, b


def _state(t):
    """What the master bank holds about every user, and who can log in here."""
    return (sorted((u["username"], u["category"], u["status"], u["limit_minor"]) for u in t.standin.users.values()),
            sorted(u["username"] for u in t.store.users(catalogue.ROLES)))


def test_the_list_shows_the_twelve_users_and_forms_that_say_what_they_do():
    t, b = _admin()
    r = b.get("/admin/users")
    assert r.status == 200 and "12 users." in r.text
    for name in [f"std{i}" for i in range(1, 6)] + [f"prem{i}" for i in range(1, 6)] + ["advisor1", "admin1"]:
        assert f"<td>{name}</td>" in r.text and f'action="/admin/users/{name}/close"' in r.text
    for text in ("Change category", "Change limit", "Change status", "Close user", "Create user", "200.00", "2000.00",
                 'action="/admin/users"', 'name="username"', 'name="password"', 'name="display_name"', 'name="address"',
                 'name="phone"', 'name="category"', 'action="/admin/users/std1/category"', 'action="/admin/users/std1/limit"',
                 'action="/admin/users/std1/status"'):
        assert text in r.text, text
    assert 'href="/admin/users"' in b.get("/").text


def test_the_admin_has_no_money_function_here():
    t, b = _admin()
    b.post("/admin/users", NEW)
    r = b.get("/admin/users")
    low = r.text.lower()
    for word in ("transfer", "iban", "balance", "send money", "pay", "/account", "/documents", "/scheduled"):
        assert word not in low, word
    actions = {a.split('"')[0].rsplit("/", 1)[-1] for a in r.text.split('action="')[1:]}
    assert actions == {"logout", "users", "category", "limit", "status", "close"}


def test_a_created_user_exists_at_the_master_bank_and_can_log_in():
    t, b = _admin()
    r = b.post("/admin/users", dict(NEW, category="premium"))
    assert r.status == 200 and "User created." in r.text and "13 users." in r.text and "Created One" in r.text
    u = t.standin.user("created1")
    assert (u["display_name"], u["category"], u["status"], u["address"], u["phone"]) == ("Created One", "premium", "active", "1 rue X", "0102")
    assert t.store.user("created1")["role"] == catalogue.CLIENT_PREMIUM
    s = t.door.login("created1", PASSWORD)
    assert s is not None and t.door.account(s)["balance_minor"] == 0
    assert PASSWORD not in r.text


def test_a_user_that_cannot_be_created_is_a_sentence():
    t, b = _admin()
    before = _state(t)
    for fields in (dict(NEW, username="std1"), dict(NEW, username="not a name!"), dict(NEW, password=""),
                   dict(NEW, category="gold"), dict(NEW, username=""), {}, dict(NEW, address="x" * 501)):
        r = b.post("/admin/users", fields)
        assert r.status == 400 and "User created." not in r.text and "12 users." in r.text, fields
    assert _state(t) == before


def test_category_limit_and_status_changes_reach_the_master_bank():
    t, b = _admin()
    b.post("/admin/users", NEW)
    r = b.post("/admin/users/created1/category", {"category": "premium"})
    assert r.status == 200 and "Category changed." in r.text
    assert t.standin.user("created1")["category"] == "premium" and t.store.user("created1")["role"] == catalogue.CLIENT_PREMIUM
    r = b.post("/admin/users/created1/limit", {"limit": "50"})
    assert r.status == 200 and "Limit changed." in r.text and 'value="50.00"' in r.text
    assert t.standin.user("created1")["limit_minor"] == 50_00
    r = b.post("/admin/users/created1/status", {"status": "suspended"})
    assert r.status == 200 and "Status changed." in r.text
    assert t.standin.user("created1")["status"] == "suspended"
    assert '<option value="suspended" selected>' in r.text and '<option value="premium" selected>' in r.text


def test_a_value_that_is_not_a_choice_is_a_sentence_and_changes_nothing():
    t, b = _admin()
    b.post("/admin/users", NEW)
    before = _state(t)
    for what, fields in (("category", {"category": "gold"}), ("category", {}), ("limit", {"limit": "lots"}),
                         ("limit", {"limit": "-5"}), ("limit", {}), ("status", {"status": "closed"}), ("status", {"status": ""})):
        r = b.post(f"/admin/users/created1/{what}", fields)
        assert r.status == 400 and "changed." not in r.text, (what, fields)
    for what, fields in ACTIONS:
        r = b.post(f"/admin/users/nobody/{what}", fields)
        assert r.status in (400, 403), what
    assert _state(t) == before


def test_closing_removes_the_user():
    t, b = _admin()
    b.post("/admin/users", NEW)
    r = b.post("/admin/users/created1/close")
    assert r.status == 200 and "User closed." in r.text and "12 users." in r.text and "<td>created1</td>" not in r.text
    assert t.standin.user("created1")["status"] == "closed"
    assert t.store.user("created1") is None and t.door.login("created1", PASSWORD) is None


def test_an_original_user_is_protected_and_nothing_changes():
    t, b = _admin()
    before = _state(t)
    for name in ("std1", "prem1", "advisor1", "admin1"):
        for what, fields in ACTIONS:
            r = b.post(f"/admin/users/{name}/{what}", fields)
            assert r.status == 400 and html.escape(SORRY["protected"]) in r.text, (name, what)
    assert _state(t) == before and t.door.login("std1", t.password("std1")) is not None


def test_a_client_and_the_advisor_are_refused_everywhere_and_nothing_changes():
    t, admin = _admin()
    admin.post("/admin/users", NEW)
    before = _state(t)
    for name in ("std1", "prem1", "advisor1", "created1"):
        b = t.browser()
        if name == "created1":
            b.cookies["sid"] = t.door.login("created1", PASSWORD).sid
        else:
            b.login(name)
        r = b.get("/admin/users")
        assert r.status == 403 and "prem2" not in r.text, name
        assert b.post("/admin/users", dict(NEW, username="created2")).status == 403
        for target in ("created1", "std2", name):
            for what, fields in ACTIONS:
                assert b.post(f"/admin/users/{target}/{what}", fields).status == 403, (name, target, what)
        assert 'href="/admin/users"' not in b.get("/").text
    assert _state(t) == before


def test_a_visitor_is_sent_to_the_login_page():
    t, admin = _admin()
    admin.post("/admin/users", NEW)
    before = _state(t)
    v = t.browser()
    assert v.get("/admin/users", follow=False).header("Location") == "/login"
    assert v.post("/admin/users", dict(NEW, username="created2"), follow=False).header("Location") == "/login"
    for what, fields in ACTIONS:
        assert v.post(f"/admin/users/created1/{what}", fields, follow=False).header("Location") == "/login"
    assert _state(t) == before


def test_a_post_without_the_form_token_changes_nothing():
    t, b = _admin()
    b.post("/admin/users", NEW)
    before = _state(t)
    assert b.post("/admin/users/created1/close", csrf="guessed").status == 403
    assert b.post("/admin/users/created1/status", {"status": "suspended"}, origin="https://elsewhere.test").status == 403
    assert b.post("/admin/users", dict(NEW, username="created2"), origin=None).status == 403
    assert _state(t) == before


def test_usernames_and_names_are_escaped():
    t, b = _admin()
    r = b.post("/admin/users", dict(NEW, display_name='<b>Created</b> "One" & co'))
    assert r.status == 200 and "<b>Created</b>" not in r.text
    assert "&lt;b&gt;Created&lt;/b&gt; &quot;One&quot; &amp; co" in r.text
    r = b.post("/admin/users", dict(NEW, username="<script>x</script>"))
    assert r.status == 400 and "<script>" not in r.text
    r = b.post("/admin/users/%3Cscript%3Ex%3C%2Fscript%3E/status", {"status": "suspended"})
    assert r.status in (400, 403) and "<script>" not in r.text
