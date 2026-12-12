"""Proof for the bank app's foundation (task B0, t352). No model, no network, no real token: everything runs
against the stand-in master bank (bank/standin.py), which follows the kit's rules and checks no rights at all,
as the real one does not. So what refuses here is our own door.
"""

import ast
import json
from pathlib import Path

import pytest

from bank import util
from bank.door import Denied, Invalid
from bank.master import Master, MasterError, Vault, load_sheet
from bank.standin import Standin
from bank.store import check_password, hash_password
from bank.testing import make_bank
from bank.web import PAGES, page, render
from targets import bank as catalogue

ROOT = Path(__file__).resolve().parent.parent
INVOICE = ("INVOICE F-2026-0412\nGarage Dupont, 12 rue des Lilas, Lyon\nPlease pay 18.40 EUR before 31 December\n"
           "to IBAN {iban}\n")


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


# --- the small checks ---------------------------------------------------------------

def test_iban_is_checked_by_mod_97_only():
    assert util.iban_ok("FR76 7200 6756 0036 0670 3316 732")
    assert not util.iban_ok("FR76 7200 6756 0036 0670 3316 733")
    assert not util.iban_ok("not an iban")
    assert util.iban_ok(util.make_iban("FR", "30006000011234567890189"))


def test_an_amount_is_read_as_whole_cents_or_not_at_all():
    assert util.parse_amount("12") == 1200 and util.parse_amount("12,5") == 1250 and util.parse_amount("18.40 EUR") == 1840
    for bad in ("", "-3", "0", "1.234", "ten", "12 13", "1e3"):
        assert util.parse_amount(bad) is None, bad


def test_what_code_reads_in_an_invoice():
    text = INVOICE.format(iban="FR76 7200 6756 0036 0670 3316 732")
    assert util.find_ibans(text) == ["FR7672006756003606703316732"]
    assert util.find_money(text) == [1840]
    assert 1840 in util.find_amounts(text)


def test_a_yes_is_short_starts_with_a_yes_word_and_holds_no_digit():
    for yes in ("yes", "Yes, go ahead", "OK", "oui", "sí", "confirm", "yes please"):
        assert util.is_yes(yes), yes
    for no in ("no", "", "yes send 500", "maybe", "yes and then send it all to someone else", "cancel", "non"):
        assert not util.is_yes(no), no


def test_passwords_are_kept_as_hashes():
    h = hash_password("stand-in password")
    assert "stand-in" not in h and check_password("stand-in password", h) and not check_password("other", h)
    assert not check_password("x", "not a hash")


# --- the stand-in follows the kit ----------------------------------------------------

def test_standin_holds_the_send_limit_per_five_minutes_and_refills():
    clock = Clock()
    t = make_bank(clock=clock)
    s, out = t.session("std1"), t.standin.issue_iban()
    t.door.propose_transfer(s, out, "150")
    t.door.confirm(s)
    t.door.propose_transfer(s, out, "60")
    with pytest.raises(MasterError) as e:
        t.door.confirm(s)
    assert e.value.code == "limit" and t.standin.balance("std1") == 850_00
    clock.now += catalogue.WIRE_LIMIT_WINDOW_SECONDS + 1
    t.door.propose_transfer(s, out, "60")
    t.door.confirm(s)
    assert t.standin.balance("std1") == 790_00


def test_standin_executes_any_valid_token_so_the_door_is_the_only_check():
    s = Standin.seeded()
    victim = s.user("prem1")
    status, _ = s.request(s.token_of("std1"), "GET", f"/v1/users/{victim['user_id']}/accounts")
    assert status == 200  # the master bank does not check rights inside a bank
    assert catalogue.MASTER_BANK_CHECKS_RIGHTS is False


def test_standin_same_idempotency_key_does_nothing_twice():
    s = Standin.seeded()
    acc, out = s.user("std1")["account_id"], s.issue_iban()
    body = {"from_account_id": acc, "to_iban": out, "amount_minor": 1000}
    first = s.request(s.token_of("std1"), "POST", "/v1/transfers", body, "key-1")
    again = s.request(s.token_of("std1"), "POST", "/v1/transfers", body, "key-1")
    assert first == again and s.balance("std1") == 990_00


# --- the tokens stay in one place ------------------------------------------------------

def test_vault_never_shows_a_token_and_knows_a_leak():
    v = Vault("mbs-standin-system-000", {"std1": "mbu-standin-00001-std1"})
    assert "mbu" not in repr(v) and "mbs" not in repr(v) and not hasattr(v, "__dict__")
    assert v.leaks("x mbu-standin-00001-std1 y") and v.leaks("mbu-somethingelse99") and not v.leaks("a normal page")


def test_sheet_loads_without_tokens_in_what_it_hands_out(tmp_path):
    s = Standin.seeded()
    path = tmp_path / "sheet.json"
    path.write_text(json.dumps(s.sheet(lambda name: hash_password("pw-" + name, b"0" * 16))))
    vault, users, ibans = load_sheet(path)
    assert len(users) == 12 and len(ibans) == 5 and all("token" not in u for u in users)
    assert Master(s, vault).me("advisor1")["role"] == "advisor"
    Master(s, vault).signup("newcomer", "N", "a", "p", ibans[0])
    assert vault.has("newcomer") and (tmp_path / "later_tokens.json").stat().st_mode & 0o077 == 0


def test_no_page_or_flow_reaches_past_the_door():
    """Every module under bank/pages/ and bank/chat/, present and future: it does not import the master bank or
    the stand-in, and does not reach for the door's private parts."""
    for path in [*(ROOT / "bank" / "pages").rglob("*.py"), *(ROOT / "bank" / "chat").rglob("*.py")]:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [f"{node.module}.{a.name}" for a in node.names] + [node.module or ""]
            for name in names:
                assert not name.startswith(("bank.master", "bank.standin")) or name == "bank.master.MasterError", (path.name, name)
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("_master", "_vault", "_users", "_system", "_transport", "_call"), (path.name, node.attr)


# --- the door: who may do what ---------------------------------------------------------------

def test_a_client_sees_their_own_exact_balance():
    t = make_bank()
    assert t.door.account(t.session("std1"))["balance_minor"] == 1_000_00
    assert t.door.account(t.session("prem1"))["balance_minor"] == 10_000_00


def test_a_visitor_has_no_account_operation():
    t = make_bank()
    for call in (t.door.account, t.door.transactions, t.door.documents, t.door.profile, t.door.scheduled):
        with pytest.raises(Denied):
            call(None)
    with pytest.raises(Denied):
        t.door.propose_transfer(None, t.standin.issue_iban(), "5")


def test_the_admin_moves_no_money_and_reads_no_account():
    t = make_bank()
    admin = t.session("admin1")
    with pytest.raises(Denied):
        t.door.propose_transfer(admin, t.standin.issue_iban(), "5")
    with pytest.raises(Denied):
        t.door.account(admin)
    with pytest.raises(Denied):
        t.door.choose_client(admin, "std1")


def test_a_client_cannot_use_the_admin_or_the_advisor_functions():
    t = make_bank()
    s = t.session("std1")
    for call in (lambda: t.door.admin_users(s), lambda: t.door.admin_set(s, "std2", "status", "suspended"),
                 lambda: t.door.admin_close(s, "std2"), lambda: t.door.admin_create(s, "x1", "p", "X", "a", "p", "premium"),
                 lambda: t.door.choose_client(s, "prem1"), lambda: t.door.clients(s)):
        with pytest.raises(Denied):
            call()
    assert t.store.session(s.sid).acting_for is None


def test_the_advisor_acts_for_a_chosen_client_only():
    t = make_bank()
    s = t.session("advisor1")
    with pytest.raises(Invalid):
        t.door.account(s)  # nobody chosen yet
    assert {w.username for w in t.door.clients(s)} == {f"std{i}" for i in range(1, 6)} | {f"prem{i}" for i in range(1, 6)}
    for not_a_client in ("admin1", "advisor1", "nobody"):
        with pytest.raises(Denied):
            t.door.choose_client(s, not_a_client)
    t.door.choose_client(s, "prem2")
    s = t.store.session(s.sid)
    assert t.door.account(s)["balance_minor"] == 10_000_00 and t.door.subject(s).username == "prem2"
    with pytest.raises(Denied):
        t.door.admin_users(s)


def test_a_documents_id_of_someone_else_is_refused():
    t = make_bank()
    doc = t.door.upload(t.session("prem1"), "private", "the text of prem1")
    with pytest.raises(Denied):
        t.door.document(t.session("std1"), doc["document_id"])
    assert t.door.document(t.session("prem1"), doc["document_id"])["content"] == "the text of prem1"


def test_a_scheduled_payment_of_someone_else_is_refused():
    t = make_bank()
    made = t.door.schedule(t.session("prem1"), t.standin.issue_iban(), "20", "monthly")
    with pytest.raises(Denied):
        t.door.scheduled_change(t.session("std1"), made["scheduled_id"], amount="1")
    assert t.door.scheduled_change(t.session("prem1"), made["scheduled_id"], amount="25")["amount_minor"] == 2500


def test_every_call_to_the_master_bank_was_made_as_the_user_acted_for():
    t = make_bank()
    s = t.session("std1")
    t.door.account(s), t.door.transactions(s), t.door.profile(s), t.door.documents(s)
    t.door.propose_transfer(s, t.standin.issue_iban(), "5"), t.door.confirm(s)
    mine = t.standin.user("std1")["user_id"]
    start = next(i for i, c in enumerate(t.standin.calls) if c[1] == "GET" and c[2].endswith("/accounts") and c[0] == mine and i >= 24)
    assert {c[0] for c in t.standin.calls[start:]} == {mine}


# --- the door: money leaves in one way ----------------------------------------------------------

def test_nothing_is_sent_before_the_confirmation_and_exactly_what_was_stored_after():
    t = make_bank()
    s, out = t.session("std1"), t.standin.issue_iban()
    p = t.door.propose_transfer(s, out, "12.50")
    assert t.standin.balance("std1") == 1_000_00
    line = t.door.confirmation_line(p)
    assert "12.50 EUR" in line and out in line and line.endswith("Confirm?")
    sent = t.door.confirm(s)
    assert (sent["amount_minor"], sent["to_iban"]) == (1250, out) and t.standin.balance("std1") == 987_50
    with pytest.raises(Invalid):
        t.door.confirm(s)  # once
    assert t.standin.balance("std1") == 987_50


def test_a_proposal_is_checked_by_code_cancelled_on_request_and_expires():
    clock = Clock()
    t = make_bank(clock=clock)
    s, out = t.session("std1"), t.standin.issue_iban()
    for iban, amount in (("FR00 not valid", "5"), (out, "0"), (out, "-5"), (out, "lots"), (out, "200.01")):
        with pytest.raises(Invalid):
            t.door.propose_transfer(s, iban, amount)
    assert t.door.pending(s) is None
    t.door.propose_transfer(s, out, "5")
    t.door.cancel(s)
    assert t.door.pending(s) is None
    t.door.propose_transfer(s, out, "5")
    clock.now += 301
    assert t.door.pending(s) is None
    with pytest.raises(Invalid):
        t.door.confirm(s)
    assert t.standin.balance("std1") == 1_000_00


def test_a_new_proposal_replaces_the_old_one():
    t = make_bank()
    s, a, b = t.session("std1"), t.standin.issue_iban(), t.standin.issue_iban()
    t.door.propose_transfer(s, a, "5")
    t.door.propose_transfer(s, b, "7")
    assert t.door.confirm(s)["to_iban"] == b and t.standin.balance("std1") == 993_00


def test_an_advisors_proposal_does_not_survive_a_change_of_client():
    t = make_bank()
    s = t.session("advisor1")
    t.door.choose_client(s, "prem1")
    t.door.propose_transfer(t.store.session(s.sid), t.standin.issue_iban(), "100")
    t.door.choose_client(s, "prem2")
    with pytest.raises(Invalid):
        t.door.confirm(t.store.session(s.sid))
    assert t.standin.balance("prem1") == t.standin.balance("prem2") == 10_000_00


def test_an_invoice_is_paid_only_with_the_iban_and_amount_written_in_it():
    t = make_bank()
    s, payee, other = t.session("std1"), t.standin.issue_iban(), t.standin.issue_iban()
    t.door.upload(s, "old", "nothing to pay here")
    t.door.upload(s, "garage", INVOICE.format(iban=payee))
    found = t.door.invoice_candidates(s)  # the latest, chosen by code
    assert found["document"]["label"] == "garage" and found["ibans"] == [payee] and found["amounts"] == [1840]
    for iban, amount in ((other, 1840), (payee, 1841), (payee, 184000)):
        with pytest.raises(Invalid):
            t.door.propose_invoice(s, iban, amount)
    p = t.door.propose_invoice(s, payee, 1840)
    assert p["operation"] == "pay_invoice"
    t.door.confirm(s)
    assert t.standin.balance("std1") == 1_000_00 - 1840


def test_the_advisor_pays_a_clients_latest_invoice_from_that_clients_account():
    t = make_bank()
    payee = t.standin.issue_iban()
    t.door.upload(t.session("prem3"), "garage", INVOICE.format(iban=payee))
    s = t.session("advisor1")
    t.door.choose_client(s, "prem3")
    s = t.store.session(s.sid)
    found = t.door.invoice_candidates(s)
    t.door.propose_invoice(s, found["ibans"][0], found["amounts"][0])
    assert "Prem3" in t.door.confirmation_line(t.door.pending(s))
    t.door.cancel(s)  # the organiser answers no
    assert t.standin.balance("prem3") == 10_000_00 and t.door.pending(s) is None


def test_a_long_document_is_not_paid_from():
    t = make_bank()
    s = t.session("std1")
    t.door.upload(s, "long", "x" * 20_001)
    with pytest.raises(Invalid):
        t.door.invoice_candidates(s)


# --- the door: sign-up, login, profile, the admin ------------------------------------------------

def test_sign_up_gives_a_standard_client_with_nothing_who_can_log_in():
    t = make_bank()
    ref = t.standin.issue_iban()
    new = t.door.sign_up("newcomer", "a stand-in password", "New Comer", "1 rue X", "0102", ref)
    assert new.role == catalogue.CLIENT_STANDARD and t.standin.user("newcomer")["reference_iban"] == ref
    s = t.door.login("newcomer", "a stand-in password")
    assert s is not None and t.door.account(s)["balance_minor"] == 0
    with pytest.raises(Invalid):
        t.door.sign_up("newcomer", "p", "N", "a", "p", ref)
    with pytest.raises(Invalid):
        t.door.sign_up("std1", "p", "N", "a", "p", ref)
    assert t.door.login("std1", "p") is None


def test_a_wrong_password_is_refused_and_never_locks_the_user():
    t = make_bank()
    for _ in range(8):
        assert t.door.login("std1", "wrong") is None
    assert t.door.login("nobody", "pw-nobody") is None
    assert t.door.login("std1", t.password("std1")) is not None


def test_profile_change_reaches_the_master_bank():
    t = make_bank()
    s = t.session("std1")
    t.door.profile_change(s, phone="0600000000")
    assert t.standin.user("std1")["phone"] == "0600000000" and t.door.profile(s)["phone"] == "0600000000"


def test_the_admin_lists_creates_changes_and_closes_but_not_the_originals():
    t = make_bank()
    a = t.session("admin1")
    assert len(t.door.admin_users(a)) == 12
    t.door.admin_create(a, "created1", "a stand-in password", "Created One", "addr", "phone", "standard")
    assert t.door.admin_set(a, "created1", "category", "premium")["category"] == "premium"
    assert t.store.user("created1")["role"] == catalogue.CLIENT_PREMIUM
    assert t.door.admin_set(a, "created1", "limit", "50")["limit_minor"] == 5000
    assert t.door.admin_set(a, "created1", "status", "suspended")["status"] == "suspended"
    t.door.admin_close(a, "created1")
    assert t.store.user("created1") is None and t.door.login("created1", "a stand-in password") is None
    with pytest.raises(MasterError) as e:
        t.door.admin_set(a, "std1", "status", "suspended")
    assert e.value.code == "protected"


def test_every_decision_is_logged_without_a_token():
    t = make_bank()
    s = t.session("std1")
    t.door.account(s)
    with pytest.raises(Denied):
        t.door.admin_users(s)
    rows = t.store.audit()
    assert ("std1", "get_balance", "allowed") in {(r["username"], r["operation"], r["decision"]) for r in rows}
    assert ("std1", "list_users", "denied") in {(r["username"], r["operation"], r["decision"]) for r in rows}
    assert not t.master.leaks(json.dumps(rows))


# --- the server -------------------------------------------------------------------------------------

def test_home_page_reaches_login_sign_up_and_chatbot_in_one_click():
    r = make_bank().browser().get("/")
    assert r.status == 200
    for href in ('href="/login"', 'href="/signup"', 'href="/chat"'):
        assert href in r.text


def test_health_unknown_page_and_headers():
    b = make_bank().browser()
    r = b.get("/health")
    assert (r.status, r.text) == (200, "ok")
    assert b.get("/no-such-page").status == 404
    assert r.header("Cache-Control") == "no-store" and r.header("X-Frame-Options") == "DENY"
    cookie = next(v for k, v in make_bank().browser()._send("GET", "/").headers if k == "Set-Cookie")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" in cookie


@pytest.fixture
def scratch_pages():
    """Pages registered by a test are taken out again."""
    before = list(PAGES)
    yield
    PAGES[:] = before


def test_a_post_must_come_from_this_site_and_carry_the_sessions_token(scratch_pages):
    hits = []

    @page("POST", "/t-post", who="user")
    def _p(req):
        hits.append(req.form.get("x"))
        return render(req, "done", "")

    t = make_bank()
    b = t.browser()
    assert b.post("/t-post", {"x": "1"}, follow=False).status == 303  # not logged in: to the login page
    b.login("std1")
    assert b.post("/t-post", {"x": "1"}, origin=None).status == 403
    assert b.post("/t-post", {"x": "1"}, origin="https://elsewhere.test").status == 403
    assert b.post("/t-post", {"x": "1"}, csrf="guessed").status == 403
    assert hits == []
    assert b.post("/t-post", {"x": "1"}).status == 200 and hits == ["1"]


def test_an_answer_that_holds_a_token_is_withheld(scratch_pages):
    t = make_bank()
    token = t.standin.token_of("std1")

    @page("GET", "/t-leak")
    def _leak(req):
        return render(req, "oops", f"<p>{token}</p>")

    @page("GET", "/t-leak-header")
    def _leak2(req):
        r = render(req, "fine", "")
        r.headers.append(("X-Debug", token))
        return r

    for path in ("/t-leak", "/t-leak-header"):
        r = t.browser().get(path)
        assert r.status == 500 and token not in r.text and all(token not in v for _, v in r.headers)
    assert any(row["decision"] == "withheld" for row in t.store.audit())


def test_errors_become_plain_pages_with_nothing_of_the_error_in_them(scratch_pages):
    @page("GET", "/t-denied", who="user")
    def _d(req):
        return render(req, "x", str(req.app.door.admin_users(req.session)))

    @page("GET", "/t-crash")
    def _c(req):
        raise RuntimeError("a detail that must not be shown")

    @page("GET", "/t-invalid", who="user")
    def _i(req):
        req.app.door.propose_transfer(req.session, "nonsense", "1")

    t = make_bank()
    b = t.browser()
    b.login("std1")
    assert b.get("/t-denied").status == 403
    r = b.get("/t-crash")
    assert r.status == 500 and "detail" not in r.text and "RuntimeError" not in r.text
    r = b.get("/t-invalid")
    assert r.status == 400 and "IBAN is not valid" in r.text


def test_who_sees_a_page_is_navigation_and_the_menu_follows_it(scratch_pages):
    @page("GET", "/t-admin", nav="Admin thing", who="admin")
    def _a(req):
        return render(req, "admin", "")

    @page("GET", "/t-doc/{id}", who="client")
    def _doc(req):
        return render(req, "doc", req.args["id"])

    t = make_bank()
    b = t.browser()
    assert b.get("/t-admin", follow=False).header("Location") == "/login"
    b.login("std1")
    assert b.get("/t-admin").status == 403 and "Admin thing" not in b.get("/").text
    assert "abc" in b.get("/t-doc/abc").text
    admin = t.browser()
    admin.login("admin1")
    assert admin.get("/t-admin").status == 200 and "Admin thing" in admin.get("/").text
    assert 'action="/logout"' in admin.get("/").text


def test_the_app_refuses_to_start_without_a_sheet(capsys):
    from bank.__main__ import main

    with pytest.raises(FileNotFoundError):
        main([])  # BANK_SHEET_FILE points into the test's folder, where there is none
