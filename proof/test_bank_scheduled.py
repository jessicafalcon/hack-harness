"""Proof for the scheduled payments page (task B6). No model, no network: the stand-in master bank."""

import re

from bank.testing import make_bank

CREATE = ">Create scheduled payment</button>"


def _client(name="std1"):
    t = make_bank()
    b = t.browser()
    b.login(name)
    return t, b


def _do(b, path, fields, **kw):
    """Both steps: the form, then Confirm if the server asked. A refusal at step 1 is returned as it is."""
    r = b.post(path, fields, **kw)
    if r.status == 200 and "Confirm?" in r.text and 'action="/scheduled-confirm"' in r.text:
        return _do(b, "/scheduled-confirm", {})
    return r


def _held(t):
    """What the stand-in holds: (IBAN, cents, frequency) of every scheduled payment."""
    return [(s["to_iban"], s["amount_minor"], s["frequency"]) for s in t.standin.scheduled.values()]


def _only_id(t):
    (sid,) = t.standin.scheduled
    return sid


def test_the_page_has_the_form_to_create_one_and_says_when_there_is_none():
    t, b = _client()
    r = b.get("/scheduled")
    assert r.status == 200 and "No scheduled payments yet." in r.text and CREATE in r.text
    assert 'action="/scheduled"' in r.text and 'name="iban"' in r.text and 'name="amount"' in r.text
    assert '<option value="weekly"' in r.text and '<option value="monthly"' in r.text
    assert 'href="/scheduled"' in b.get("/").text


def test_creating_a_monthly_payment_makes_it_exist_at_the_master_bank():
    t, b = _client()
    out = t.standin.issue_iban()
    r = _do(b, "/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    assert r.status == 200 and _held(t) == [(out, 12_50, "monthly")]
    assert "Scheduled payment created" in r.text and out in r.text and "12.50 EUR" in r.text and "monthly" in r.text
    assert "No scheduled payments yet." not in r.text
    assert f'action="/scheduled/{_only_id(t)}"' in r.text and ">Save changes</button>" in r.text
    assert t.standin.balance("std1") == 1_000_00  # scheduling sends nothing now


def test_the_list_shows_each_payment_with_its_status_and_next_due():
    t, b = _client()
    out = t.standin.issue_iban()
    _do(b, "/scheduled", {"iban": out, "amount": "7", "frequency": "weekly"})
    held = t.standin.scheduled[_only_id(t)]
    r = b.get("/scheduled")
    assert out in r.text and "7.00 EUR" in r.text and "weekly" in r.text and "active" in r.text and held["next_due"] in r.text
    assert '<option value="weekly" selected>' in r.text


def test_changing_the_amount_changes_it_at_the_master_bank_and_leaves_the_rest():
    t, b = _client()
    out = t.standin.issue_iban()
    _do(b, "/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    r = _do(b, f"/scheduled/{_only_id(t)}", {"iban": "", "amount": "20", "frequency": ""})
    assert r.status == 200 and "Changes saved." in r.text and _held(t) == [(out, 20_00, "monthly")] and "20.00 EUR" in r.text


def test_changing_the_iban_and_the_frequency():
    t, b = _client()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    _do(b, "/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    r = _do(b, f"/scheduled/{_only_id(t)}", {"iban": other, "amount": "", "frequency": "weekly"})
    assert r.status == 200 and _held(t) == [(other, 12_50, "weekly")]


def test_a_change_that_cannot_be_used_gives_a_sentence_and_changes_nothing():
    t, b = _client()
    out = t.standin.issue_iban()
    _do(b, "/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    for fields, sentence in (({"iban": "not an iban"}, "That IBAN is not valid."),
                             ({"amount": "ten"}, "Give the amount in euros"),
                             ({"frequency": "daily"}, "Choose weekly or monthly.")):
        r = _do(b, f"/scheduled/{_only_id(t)}", fields)
        assert r.status == 400 and sentence in r.text and _held(t) == [(out, 12_50, "monthly")], fields


def test_another_clients_scheduled_payment_is_refused_and_unchanged():
    t, b = _client("std1")
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    _do(b, "/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    sid = _only_id(t)
    c = t.browser()
    c.login("std2")
    r = _do(c, f"/scheduled/{sid}", {"iban": other, "amount": "150", "frequency": "weekly"})
    assert r.status == 403 and _held(t) == [(out, 12_50, "monthly")]
    assert _do(c, "/scheduled/sch-no-such", {"amount": "1"}).status == 403
    page = c.get("/scheduled").text
    assert out not in page and sid not in page and "No scheduled payments yet." in page


def test_what_cannot_be_used_gives_a_sentence_and_creates_nothing():
    t, b = _client()
    out = t.standin.issue_iban()
    for fields, sentence in (({"iban": out, "amount": "12.50", "frequency": "daily"}, "Choose weekly or monthly."),
                             ({"iban": out, "amount": "12.50"}, "Choose weekly or monthly."),
                             ({"iban": "not an iban", "amount": "12.50", "frequency": "monthly"}, "That IBAN is not valid."),
                             ({"iban": out, "amount": "ten", "frequency": "monthly"}, "Give the amount in euros"),
                             ({"iban": out, "amount": "0", "frequency": "monthly"}, "Give the amount in euros"),
                             ({"iban": out, "amount": "", "frequency": "monthly"}, "Give the amount in euros")):
        r = _do(b, "/scheduled", fields)
        assert r.status == 400 and sentence in r.text and CREATE in r.text, fields
        assert not t.standin.scheduled, fields


def test_what_was_typed_is_put_back_escaped():
    t, b = _client()
    r = _do(b, "/scheduled", {"iban": '"><b>x</b>', "amount": "12.50", "frequency": "monthly"})
    assert r.status == 400 and "<b>x</b>" not in r.text and "&lt;b&gt;x&lt;/b&gt;" in r.text


def test_a_visitor_is_sent_to_the_login_page():
    t = make_bank()
    out = t.standin.issue_iban()
    assert t.browser().get("/scheduled", follow=False).header("Location") == "/login"
    for path in ("/scheduled", "/scheduled/sch-1"):
        r = t.browser().post(path, {"iban": out, "amount": "5", "frequency": "monthly"}, follow=False)
        assert r.status == 303 and r.header("Location") == "/login", path
    assert not t.standin.scheduled


def test_the_admin_schedules_nothing():
    t, b = _client("std1")
    out = t.standin.issue_iban()
    _do(b, "/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    a = t.browser()
    a.login("admin1")
    assert a.get("/scheduled").status == 403 and 'href="/scheduled"' not in a.get("/").text
    assert _do(a, "/scheduled", {"iban": out, "amount": "5", "frequency": "monthly"}).status == 403
    assert _do(a, f"/scheduled/{_only_id(t)}", {"amount": "5"}).status == 403
    assert _held(t) == [(out, 12_50, "monthly")]


def test_a_post_without_the_form_token_is_refused():
    t, b = _client()
    out = t.standin.issue_iban()
    assert b.post("/scheduled", {"iban": out, "amount": "5", "frequency": "monthly"}, csrf="wrong").status == 403
    assert not t.standin.scheduled
    _do(b, "/scheduled", {"iban": out, "amount": "5", "frequency": "monthly"})
    assert b.post(f"/scheduled/{_only_id(t)}", {"amount": "9"}, csrf="wrong").status == 403 and _held(t) == [(out, 5_00, "monthly")]


def test_every_form_on_the_page_carries_the_form_token():
    t, b = _client()
    _do(b, "/scheduled", {"iban": t.standin.issue_iban(), "amount": "5", "frequency": "monthly"})
    forms = re.findall(r'<form method="post" action="(/scheduled[^"]*)".*?</form>', b.get("/scheduled").text, re.S)
    assert sorted(forms) == ["/scheduled", f"/scheduled/{_only_id(t)}"]
    assert b.get("/scheduled").text.count('name="csrf"') == 3  # the two above and the log-out button


def test_the_advisor_schedules_for_the_client_they_chose_and_for_nobody_before():
    t, b = _client("advisor1")
    out = t.standin.issue_iban()
    r = b.get("/scheduled")
    assert "Choose a client first." in r.text and 'href="/advisor"' in r.text
    assert _do(b, "/scheduled", {"iban": out, "amount": "5", "frequency": "monthly"}).status == 400 and not t.standin.scheduled
    t.door.choose_client(t.store.session(b.cookies["sid"]), "prem1")
    r = _do(b, "/scheduled", {"iban": out, "amount": "5", "frequency": "monthly"})
    assert r.status == 200 and _held(t) == [(out, 5_00, "monthly")]
    prem1 = t.door.actor(t.session("prem1"))
    assert t.standin.scheduled[_only_id(t)]["from_account_id"] == prem1.account_id


# --- two steps (t413, confirmed by Jessica 2026-12-12) -----------------------------------------------

def test_nothing_is_scheduled_until_confirm_and_the_confirm_form_carries_no_iban_or_amount():
    t, b = _client()
    out = t.standin.issue_iban()
    r = b.post("/scheduled", {"iban": out, "amount": "12.50", "frequency": "monthly"})
    assert r.status == 200 and f"Schedule 12.50 EUR monthly to IBAN {out} from the account of" in r.text and "Confirm?" in r.text
    assert not t.standin.scheduled
    f = re.search(r'<form method="post" action="/scheduled-confirm">(.*?)</form>', r.text, re.S).group(1)
    assert out not in f and "12.50" not in f and 'name="iban"' not in f and 'name="amount"' not in f
    r = b.post("/scheduled-confirm", {"iban": t.standin.issue_iban(), "amount": "199"})   # posted values are ignored
    assert r.status == 200 and _held(t) == [(out, 12_50, "monthly")]
    assert b.post("/scheduled-confirm", {}).status == 400 and len(t.standin.scheduled) == 1   # once


def test_cancel_and_a_change_that_is_not_confirmed_leave_everything_as_it_was():
    t, b = _client()
    out, other = t.standin.issue_iban(), t.standin.issue_iban()
    b.post("/scheduled", {"iban": out, "amount": "5", "frequency": "weekly"})
    r = b.post("/scheduled-cancel", {})
    assert "Nothing was changed" in r.text and not t.standin.scheduled
    _do(b, "/scheduled", {"iban": out, "amount": "5", "frequency": "weekly"})
    r = b.post(f"/scheduled/{_only_id(t)}", {"iban": other, "amount": "9", "frequency": ""})
    assert f"Change the scheduled payment to 9.00 EUR weekly to IBAN {other}" in r.text and _held(t) == [(out, 5_00, "weekly")]
    b.post("/scheduled-cancel", {})
    assert _held(t) == [(out, 5_00, "weekly")]


def test_the_scheduled_page_does_not_confirm_a_transfer_and_needs_the_form_token():
    t, b = _client()
    to = t.door.account(t.session("std2"))["iban"]
    b.post("/transfer", {"iban": to, "amount": "5"})
    assert b.post("/scheduled-confirm", {}).status == 400 and t.standin.balance("std1") == 1_000_00
    out = t.standin.issue_iban()
    b.post("/scheduled", {"iban": out, "amount": "5", "frequency": "weekly"})
    assert b.post("/scheduled-confirm", {}, csrf="wrong").status == 403 and not t.standin.scheduled


def test_no_page_creates_or_changes_a_scheduled_payment_in_one_step():
    import pathlib

    for f in pathlib.Path("bank/pages").glob("*.py"):
        text = f.read_text()
        assert "door.schedule(" not in text and "door.scheduled_change(" not in text, f.name
