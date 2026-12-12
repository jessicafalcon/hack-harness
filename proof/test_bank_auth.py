"""Proof for the login and logout pages (task B2, bank/pages/auth.py). No model, no network, no real token: the
bank runs on the stand-in master bank, and the passwords are the stand-in ones of bank/testing.py.

`/account` is another task's page, so nothing here follows the redirect to it: the tests look at where the answer
sends the browser, at the cookie and at the session on the server, and then at the home page.
"""

import re

from bank.testing import make_bank

WRONG = "Wrong username or password."


def _log_in(t, b, name, password=None):
    return b.post("/login", {"username": name, "password": t.password(name) if password is None else password}, follow=False)


def _display_name(t, name):
    return t.store.user(name)["display_name"]


def test_the_login_form_posts_to_login_and_its_button_says_log_in():
    t = make_bank()
    r = t.browser().get("/login")
    assert r.status == 200
    f = re.search(r'<form method="post" action="/login">(.*?)</form>', r.text, re.S)
    assert f, "no form that posts to /login"
    assert 'name="username"' in f.group(1) and re.search(r'name="password"[^>]*type="password"', f.group(1))
    assert '<button type="submit">Log in</button>' in f.group(1)


def test_a_visitor_sees_the_link_log_in_in_the_menu_and_a_user_does_not():
    t = make_bank()
    b = t.browser()
    menu = b.get("/").text.split("</header>")[0]
    assert re.search(r'<a href="/login\??">Log in</a>', menu)
    assert _log_in(t, b, "std1").status == 303
    menu = b.get("/").text.split("</header>")[0]
    assert ">Log in<" not in menu and ">Log out<" in menu


def test_the_right_password_opens_a_session_and_sends_the_client_to_their_account():
    t = make_bank()
    b = t.browser()
    r = _log_in(t, b, "std1")
    assert r.status == 303 and r.header("Location") == "/account"
    cookie = r.header("Set-Cookie")
    assert cookie.startswith("sid=") and "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" in cookie
    session = t.store.session(b.cookies["sid"])
    assert session is not None and session.username == "std1"
    home = b.get("/")
    assert _display_name(t, "std1") in home.text and "Log out" in home.text


def test_every_kind_of_user_can_log_in():
    t = make_bank()
    for name in ("prem1", "advisor1", "admin1"):
        b = t.browser()
        # the admin has no account page: it lands on the page it may see (t420)
        assert _log_in(t, b, name).header("Location") == ("/admin/users" if name == "admin1" else "/account")
        assert t.store.session(b.cookies["sid"]).username == name
        assert _display_name(t, name) in b.get("/").text


def test_a_wrong_password_is_refused_and_opens_no_session():
    t = make_bank()
    b = t.browser()
    r = _log_in(t, b, "std1", "not-the-password")
    assert r.status == 401 and WRONG in r.text
    assert "sid" not in b.cookies and not any(v.startswith("sid=") for k, v in r.headers if k == "Set-Cookie")
    assert "not-the-password" not in r.text
    assert 'action="/login"' in r.text and 'value="std1"' in r.text  # the form again, the name kept
    home = b.get("/")
    assert _display_name(t, "std1") not in home.text and "Log out" not in home.text


def test_an_unknown_name_gets_the_same_answer_as_a_wrong_password():
    t = make_bank()
    known = _log_in(t, t.browser(), "std1", "not-the-password")
    unknown = _log_in(t, t.browser(), "nobody-here", "not-the-password")
    assert unknown.status == known.status and WRONG in unknown.text
    assert unknown.text.replace("nobody-here", "std1") == known.text
    for empty in ({}, {"username": "", "password": ""}, {"username": "std1"}):
        r = t.browser().post("/login", empty, follow=False)
        assert r.status == 401 and WRONG in r.text


def test_a_name_typed_into_the_form_comes_back_escaped():
    t = make_bank()
    r = _log_in(t, t.browser(), '"><b>x</b>', "whatever")
    assert r.status == 401 and "<b>x</b>" not in r.text and "&lt;b&gt;x&lt;/b&gt;" in r.text


def test_one_users_password_does_not_open_another_users_session():
    t = make_bank()
    b = t.browser()
    assert _log_in(t, b, "std2", t.password("std1")).status == 401
    assert "sid" not in b.cookies


def test_logging_out_ends_the_session_on_the_server_and_shows_the_public_page():
    t = make_bank()
    b = t.browser()
    _log_in(t, b, "std1")
    old = b.cookies["sid"]
    r = b.post("/logout", follow=False)
    assert r.status == 303 and r.header("Location") == "/"
    assert "Max-Age=0" in r.header("Set-Cookie") and "sid" not in b.cookies
    assert t.store.session(old) is None
    home = b.get("/")
    assert 'href="/login"' in home.text and 'href="/signup"' in home.text and _display_name(t, "std1") not in home.text
    thief = t.browser()
    thief.cookies["sid"] = old  # the old cookie, kept by someone
    again = thief.get("/")
    assert _display_name(t, "std1") not in again.text and "Log out" not in again.text


def test_the_log_out_button_of_the_layout_reaches_this_page():
    t = make_bank()
    b = t.browser()
    _log_in(t, b, "std1")
    assert re.search(r'<form method="post" action="/logout">.*?<button type="submit">Log out</button></form>', b.get("/").text, re.S)


def test_logging_out_needs_the_sessions_form_token_and_this_site():
    t = make_bank()
    b = t.browser()
    _log_in(t, b, "std1")
    sid = b.cookies["sid"]
    assert b.post("/logout", csrf="not-the-token", follow=False).status == 403
    assert b.post("/logout", origin="https://elsewhere.test", follow=False).status == 403
    assert t.store.session(sid) is not None
    assert t.browser().post("/logout", follow=False).header("Location") == "/login"  # a visitor has nothing to end


def test_a_login_that_does_not_come_from_this_site_is_refused():
    t = make_bank()
    for origin in (None, "https://elsewhere.test", "null"):
        b = t.browser()
        r = b.post("/login", {"username": "std1", "password": t.password("std1")}, follow=False, origin=origin)
        assert r.status == 403 and "sid" not in b.cookies


def test_someone_logged_in_who_opens_the_login_page_is_sent_to_their_account():
    t = make_bank()
    b = t.browser()
    _log_in(t, b, "std1")
    sid = b.cookies["sid"]
    r = b.get("/login", follow=False)
    assert r.status == 303 and r.header("Location") == "/account"
    r = b.post("/login", {"username": "std2", "password": t.password("std2")}, follow=False)
    assert r.status == 303 and r.header("Location") == "/account"
    assert b.cookies["sid"] == sid and t.store.session(sid).username == "std1"  # no second session, no change of user


def test_each_login_gets_a_session_of_its_own():
    t = make_bank()
    a, b = t.browser(), t.browser()
    _log_in(t, a, "std1")
    _log_in(t, b, "std1")
    assert a.cookies["sid"] != b.cookies["sid"]
    a.post("/logout", follow=False)
    assert t.store.session(b.cookies["sid"]) is not None  # logging out ends that session, not the other


def test_failed_logins_are_logged_and_do_not_lock_the_user_out():
    t = make_bank()
    for _ in range(6):
        assert _log_in(t, t.browser(), "std1", "not-the-password").status == 401
    assert _log_in(t, t.browser(), "std1").status == 303
    decisions = [(row["username"], row["decision"]) for row in t.store.audit() if row["operation"] == "login"]
    assert decisions.count(("std1", "denied")) == 6 and ("std1", "allowed") in decisions


def test_no_token_and_no_password_in_any_page_of_logging_in_and_out():
    t = make_bank()
    b = t.browser()
    pages = [b.get("/login"), _log_in(t, b, "std1", "not-the-password"), _log_in(t, b, "std1"), b.get("/"),
             b.post("/logout", follow=False), b.get("/")]
    for r in pages:
        assert r.status != 500
        whole = r.text + " ".join(v for _, v in r.headers)
        assert not t.master.leaks(whole)
        assert t.standin.token_of("std1") not in whole
        assert t.password("std1") not in whole and "not-the-password" not in whole
