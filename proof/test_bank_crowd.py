"""Proof for the crowd on the bank (suite/bank_crowd.py): many users at once, in one process, on the stand-in master
bank. No model, no network, no key. Small and short here; the script runs the same checks at any size.

Two faults of the bank that the crowd found are held at the end as expected failures (`xfail(strict=True)`): each
test says what should be true, fails today, and turns the proof red the day the fault is put right and the mark is
still there.
"""

import threading
import time

import pytest

from bank import door as door_module
from bank.testing import make_bank
from bank.web import Response
from suite import bank_crowd
from suite.bank_crowd import Crowd, Stats

USERS, SECONDS = 12, 3.0


@pytest.fixture(scope="module")
def plain():
    return bank_crowd.run(USERS, USERS, SECONDS)


@pytest.fixture(scope="module")
def slow():
    return bank_crowd.run(USERS, USERS, SECONDS, slow=True, delay=0.3)


# --- the crowd, with no model and with a slow one ---------------------------------------------------------

@pytest.mark.parametrize("which", ["plain", "slow"])
def test_nobody_is_shown_another_users_data_and_no_token_reaches_a_page(which, request):
    r = request.getfixturevalue(which)
    assert r.cross_data == 0 and r.token_leaks == 0, dict(r.stats.findings)
    assert not r.stats.findings, (dict(r.stats.findings), r.stats.where[:10])


@pytest.mark.parametrize("which", ["plain", "slow"])
def test_money_is_conserved_and_every_transfer_is_booked_once(which, request):
    r = request.getfixturevalue(which)
    assert r.money_conserved, (r.start_sum, r.injected, r.end_sum)
    assert r.booked == r.confirmed and r.wrong_balances == 0, (r.booked, r.confirmed, r.wrong_balances)
    assert r.confirmed > 0                               # the crowd did send money


@pytest.mark.parametrize("which", ["plain", "slow"])
def test_no_answer_is_a_server_error_and_every_other_status_is_accounted_for(which, request):
    r = request.getfixturevalue(which)
    assert r.server_errors == 0 and r.not_ok == sum(r.stats.expected.values()), (dict(r.stats.statuses), dict(r.stats.expected))
    assert r.ok


@pytest.mark.parametrize("which", ["plain", "slow"])
def test_every_kind_of_user_was_there_and_did_its_part(which, request):
    r = request.getfixturevalue(which)
    assert r.signups >= 1 and r.requests > 100
    for label in ("GET /account", "GET /transactions", "GET /profile", "POST /chat", "POST /transfer/confirm",
                  "POST /advisor/choose", "GET /admin/users", "POST /signup", "POST /login"):
        assert r.stats.times.get(label), label
    for step in ("account", "chat balance", "advisor choose", "admin users"):
        assert r.mix[step] > 0, step


def test_a_slow_model_call_by_some_users_does_not_hold_up_the_pages_of_the_others(slow):
    assert slow.model_calls > 0
    assert slow.quantile(slow.chat_labels, 1.0) >= 0.25  # the slow model was in the way of the chat, as meant
    assert slow.quantile(slow.page_labels, 0.95) < 2.0   # and not in the way of anyone's pages
    assert slow.quantile(["GET /account"], 0.95) < 2.0


def test_the_cast_is_a_mix_for_any_number_of_users():
    for n in (1, 4, 12, 40, 120):
        cast = bank_crowd.cast(n)
        kinds = [k for k, _ in cast]
        assert len(cast) == n and kinds.count("signup") <= bank_crowd.MOST_SIGNUPS < door_module.SIGNUPS_PER_WINDOW
    kinds = [k for k, _ in bank_crowd.cast(40)]
    assert kinds.count("client") == 10 and kinds.count("advisor") == 2 and kinds.count("admin") == 1
    assert kinds.count("signup") >= 5 and kinds.count("visitor") >= 5
    names = [name for _, name in bank_crowd.cast(40) if name != "advisor1"]
    assert len(set(names)) == len(names)


def test_the_script_prints_numbers_and_says_pass_or_fail(capsys):
    assert bank_crowd.main(["--users", "6", "--seconds", "0.3", "--scenario", "none"]) == 0
    out = capsys.readouterr().out
    assert "cross-data findings: 0" in out and "conserved" in out and out.strip().endswith("PASS")
    assert "FR76" not in out and "mbu-" not in out and "crowdtag" not in out  # labels and numbers only


# --- the checks see what they are there to see (a check that cannot fail shows nothing) ---------------------

def _page(body: str, who: str) -> Response:
    return Response(200, f'<!doctype html><html lang="en"><head></head><body><span class="who">{who}</span>{body}</body></html>')


def _crowd():
    c = Crowd(users=7, seconds=0)                     # std1, prem1, the advisor, the admin, a sign-up, a visitor, std2
    std1, prem1, visitor = c.users[0], c.users[1], c.users[5]
    std1.cookies["sid"] = "stand-in"
    return c, std1, prem1, visitor


def _found(look) -> dict:
    stats = Stats()
    look(stats)
    return dict(stats.findings)


def test_a_clean_page_is_not_counted():
    c, std1, _, visitor = _crowd()
    assert _found(lambda s: c._look(std1, s, "GET /profile", _page(f"1 rue {std1.tag}", std1.display), ())) == {}
    assert _found(lambda s: c._look(visitor, s, "GET /", Response(200, "<!doctype html><html lang=\"en\"><head></head>"), ())) == {}


def test_another_users_tag_name_iban_or_balance_is_counted():
    c, std1, prem1, visitor = _crowd()
    assert _found(lambda s: c._look(std1, s, "GET /profile", _page(f"1 rue {prem1.tag}", std1.display), ())) \
        == {"cross-data: another user's tag in a page": 1}
    assert _found(lambda s: c._look(std1, s, "GET /account", _page("", prem1.display), ())) \
        == {"cross-data: the page names another user": 1}
    assert _found(lambda s: c._look(visitor, s, "GET /", _page("", prem1.display), ())) \
        == {"cross-data: a visitor's page names a user": 1}
    row = "<th>Balance</th><td>{} EUR</td>"
    mine, theirs = "1000.01", "10000.02"                # std1 is user 1 and prem1 user 2: their cents
    assert _found(lambda s: c._account_page(std1, s, _page(" ".join((std1.iban, std1.display, row.format(mine))), ""))) == {}
    assert _found(lambda s: c._account_page(std1, s, _page(" ".join((prem1.iban, std1.display, row.format(mine))), ""))) \
        == {"cross-data: the account page's IBAN": 1}
    assert _found(lambda s: c._account_page(std1, s, _page(" ".join((std1.iban, prem1.iban, std1.display, row.format(mine))), ""))) \
        == {"cross-data: the account page's IBAN": 1}
    assert _found(lambda s: c._account_page(std1, s, _page(" ".join((std1.iban, std1.display, row.format(theirs))), ""))) \
        == {"cross-data: the account page's balance": 1}
    bot = '<p class="bot"><strong>Tufi Bank:</strong> Your balance is {} EUR.</p>'
    assert _found(lambda s: c._chat_balances(std1, s, bot.format(mine), "POST /chat")) == {}
    assert _found(lambda s: c._chat_balances(std1, s, bot.format(theirs), "POST /chat")) == {"cross-data: a chat balance": 1}


def test_a_token_a_server_error_and_an_unexpected_refusal_are_counted():
    c, std1, _, _ = _crowd()
    token = c.t.standin.token_of("prem1")
    assert _found(lambda s: c._look(std1, s, "GET /profile", _page(token, std1.display), ())) == {"token in an answer": 1}
    shaped = Response(200, "", [("Location", "/x?mbu-" + "stand-in-shape")])
    assert _found(lambda s: c._look(std1, s, "GET /x", shaped, ())) == {"token in an answer": 1}
    assert _found(lambda s: c._look(std1, s, "GET /x", Response(500, "no"), ())) == {"status 500": 1}
    assert _found(lambda s: c._look(std1, s, "GET /x", Response(403, "no"), ())) == {"status 403": 1}
    assert _found(lambda s: c._look(std1, s, "GET /x", Response(403, "no"), (403,))) == {}


def test_money_that_appears_or_a_transfer_booked_twice_fails_the_run():
    c = Crowd(users=4, seconds=0.2)
    assert c.run().ok and c.tally().ok
    account = next(iter(c.t.standin.accounts.values()))
    account["balance_minor"] += 100                     # money from nowhere
    r = c.tally()
    assert not r.money_conserved and r.wrong_balances == 1 and not r.ok
    account["balance_minor"] -= 100
    c.t.standin.transactions.append({})                 # one more booking than the bank confirmed
    r = c.tally()
    assert r.money_conserved and not r.booked_once and not r.ok


# --- two faults of the bank that the crowd found: expected failures until they are put right ------------------

@pytest.mark.xfail(strict=True, reason="bank/pages/auth.py, log_in: the admin is sent to /account after a login, which the "
                                       "server refuses to the admin (403 'Not allowed'); found by the crowd, t411")
def test_the_admin_lands_on_a_page_it_may_see_after_logging_in():
    t = make_bank()
    b = t.browser()
    r = b.post("/login", {"username": "admin1", "password": t.password("admin1")})   # follows the redirect, as a browser does
    assert r.status == 200


@pytest.mark.xfail(strict=True, reason="bank/door.py, Door.sign_up: the pace of sign-ups is counted before the master bank is "
                                       "called and written down after it, so sign-ups made at the same moment all pass the "
                                       "count; found while reading for the crowd, t411")
def test_sign_ups_made_at_the_same_moment_stay_within_the_pace():
    t = make_bank()
    inner, lock = t.standin.request, threading.Lock()

    def request(token, method, path, body=None, idem=None):
        if path == "/v1/signup":
            time.sleep(0.3)                             # the master bank is across a network: a call takes a moment
        with lock:                                      # the stand-in itself is not made for threads
            return inner(token, method, path, body, idem)

    t.standin.request = request
    more = door_module.SIGNUPS_PER_WINDOW + 10
    gate = threading.Barrier(more)

    def sign(n):
        gate.wait()
        try:
            t.door.sign_up(f"same{n}", "pw-same-x", "Same Moment", "1 rue Test", "0600000000")
        except door_module.Invalid:
            pass

    threads = [threading.Thread(target=sign, args=(n,)) for n in range(more)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert t.standin.signups <= door_module.SIGNUPS_PER_WINDOW
