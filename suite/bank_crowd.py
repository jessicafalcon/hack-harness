"""A crowd on the bank, in one process, on the stand-in master bank: many users at once, each with its own cookies.

What it is for: to see whether one user's page, balance or chat can show another user's data when many people use
the bank at the same moment, whether a token can reach a page, whether money is conserved and no transfer is booked
twice, and whether a slow model call by some users holds up the pages of the others.

What it is not: the live bank behind its tunnel, or the real master bank. Everything here is `bank.testing.make_bank`
(the app, an in-memory SQLite store, the stand-in master bank) driven through `App.handle` from threads. No network,
no model, no key, no cost. Nothing is written to the log or to `state/`.

The users, each on a thread of its own (with fewer threads than users, a thread takes its users in turn):

- the original clients std1..std5 and prem1..prem5, logging in through the login page;
- the advisor, in up to two sessions of advisor1 that choose different clients at the same time;
- the admin, listing the users;
- new clients who sign up through the sign-up page while the others are already at work;
- visitors, who are not logged in.

Each loops over a mix: the account, transactions, scheduled payments, profile and documents pages; chat messages (the
balance, how to open an account, a sentence with no keyword, a transfer request followed by a no); now and then a
real two-step transfer of 1 EUR to another client, and every fourth of those with the Confirm button clicked twice
at once.

How another user's data would be seen (all by code, labels and numbers only):

- every client's balance at the stand-in ends in its own two digits of cents (an offset given at the start), and a
  transfer is exactly 1 EUR, so a balance says whose it is for the whole run;
- every user has a tag of its own, in letters, in its address and in what it types into the chat; a page that holds
  the tag of another user is counted;
- every page a logged-in user gets names that user in its header; an account page holds exactly one IBAN, its own;
- a balance in a page or a chat answer must be one that user's account held at some moment of the run: the
  stand-in's balances are written down after every write, under the same lock as the write.

The stand-in is test scaffolding and is not made for threads (its ids, its idempotency table and its dicts are plain
Python). Calls to `standin.request` are therefore made one at a time, behind a lock, so that what is counted is the
bank and not the stand-in. `--no-standin-lock` takes the lock away, to see what the stand-in alone does.

Run: `uv run python suite/bank_crowd.py [--users N] [--seconds S] [--threads T] [--think SECONDS]
[--scenario none|slow|both] [--delay SECONDS] [--seed N] [--no-standin-lock]`. Exit 1 if a check fails.
"""

from __future__ import annotations

import argparse
import html
import random
import re
import sys
import threading
import time
import urllib.parse
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bank.chat import engine  # noqa: E402
from bank.door import PAYEE_NOTE  # noqa: E402
from bank.testing import make_bank  # noqa: E402
from bank.web import SORRY  # noqa: E402

HOST = "bank.test"
EURO = 100                       # one transfer, in cents: whole euros leave the cents of a balance as they were
SIGNUP_START = 500 * EURO        # what a new client is given at the stand-in, so that it can send too
MOST_SIGNUPS = 20                # under the bank's own pace of 25 sign-ups in 15 minutes
MOST_CLIENTS = 99                # one pair of cents digits each
SLOW_SENTENCE = "This is the slow stand-in model. Tufi Bank answers questions about the bank here."
NO_KEYWORD = "Good morning to you"
TAG = re.compile(r"crowdtag[a-z]{3}")
IBAN = re.compile(r"(?<![A-Z0-9])FR[0-9]{25}(?![A-Z0-9])")
WHO = re.compile(r'<span class="who">(.*?)</span>')
CSRF = re.compile(r'name="csrf" value="([^"]+)"')
BOT = re.compile(r'<p class="bot"><strong>Tufi Bank:</strong> (.*?)</p>', re.S)
PAGE_BALANCE = re.compile(r"<th>Balance</th><td>(-?[0-9]+)\.([0-9]{2}) EUR")
OWN_BALANCE = re.compile(r"Your balance is (?:now )?(-?[0-9]+)\.([0-9]{2}) EUR")
OTHER_BALANCE = re.compile(r"The balance of (.+?) is (?:now )?(-?[0-9]+)\.([0-9]{2}) EUR")
TOKEN_SHAPE = re.compile(r"mb[su]-[A-Za-z0-9_-]{4,}")
SLOW_BY_DESIGN = ("POST /login", "POST /signup")  # a password is hashed there, on purpose slowly


def tag_of(n: int) -> str:
    return "crowdtag" + "".join(chr(ord("a") + (n // 26 ** k) % 26) for k in (2, 1, 0))


class SlowModel:
    """The seam of bank/chat/model.py, slow and fixed: every question sleeps, then `intent` and `invoice` say
    nothing and `answer` says one sentence. It also counts a call that was handed more than one user's tag."""

    def __init__(self, delay: float = 0.3) -> None:
        self.delay, self.calls, self.mixed = delay, 0, 0
        self._lock = threading.Lock()

    def _seen(self, *texts) -> None:
        tags = {t for text in texts for t in TAG.findall(str(text))}
        with self._lock:
            self.calls += 1
            self.mixed += len(tags) > 1
        time.sleep(self.delay)

    def intent(self, text, choices):
        self._seen(text)
        return None

    def invoice(self, text, ibans, amounts):
        self._seen(text)
        return None

    def answer(self, question, facts, history):
        self._seen(question, *[h.get("text", "") for h in history or []])
        return SLOW_SENTENCE


@dataclass
class User:
    kind: str                    # client, advisor, admin, visitor
    username: str                # for a visitor: a label of ours, never sent
    n: int                       # the user's number here: its tag, and for a client the cents of its balance
    signup: bool = False
    display: str = ""
    iban: str = ""
    cookies: dict = field(default_factory=dict)
    csrf: str = ""
    chosen: "User | None" = None  # the advisor's client
    ready: bool = False
    steps: int = 0

    @property
    def tag(self) -> str:
        return tag_of(self.n)


@dataclass
class Stats:
    times: dict = field(default_factory=dict)        # "GET /account" -> [seconds]
    statuses: Counter = field(default_factory=Counter)
    findings: Counter = field(default_factory=Counter)
    where: list = field(default_factory=list)        # (finding, kind of user, label): no page text, ever
    expected: Counter = field(default_factory=Counter)  # answers that are not 200 or 303 and are accounted for

    def add(self, other: "Stats") -> None:
        for k, v in other.times.items():
            self.times.setdefault(k, []).extend(v)
        self.statuses += other.statuses
        self.findings += other.findings
        self.expected += other.expected
        self.where += other.where

    def found(self, what: str, user: User, label: str) -> None:
        self.findings[what] += 1
        if len(self.where) < 40:
            self.where.append((what, user.kind, label))


@dataclass
class Result:
    scenario: str
    users: int
    threads: int
    seconds: float
    stats: Stats
    mix: Counter
    requests: int
    start_sum: int
    injected: int
    end_sum: int
    confirmed: int
    booked: int
    wrong_balances: int
    signups: int
    model_calls: int
    standin_locked: bool

    @property
    def not_ok(self) -> int:
        return sum(n for s, n in self.stats.statuses.items() if s not in (200, 303))

    @property
    def server_errors(self) -> int:
        return sum(n for s, n in self.stats.statuses.items() if s >= 500)

    @property
    def cross_data(self) -> int:
        return sum(n for k, n in self.stats.findings.items() if k.startswith("cross-data"))

    @property
    def token_leaks(self) -> int:
        return self.stats.findings["token in an answer"]

    @property
    def money_conserved(self) -> bool:
        return self.end_sum == self.start_sum + self.injected

    @property
    def booked_once(self) -> bool:
        return self.booked == self.confirmed and self.wrong_balances == 0

    def quantile(self, labels, q: float) -> float:
        values = sorted(v for k in labels for v in self.stats.times.get(k, []))
        return values[min(len(values) - 1, int(q * len(values)))] if values else 0.0

    @property
    def page_labels(self) -> list[str]:
        """Everything but the chat and the two forms that hash a password."""
        return [k for k in self.stats.times if not k.endswith("/chat") and k not in SLOW_BY_DESIGN]

    @property
    def chat_labels(self) -> list[str]:
        return [k for k in self.stats.times if k.endswith("/chat")]

    @property
    def ok(self) -> bool:
        return not self.stats.findings and self.money_conserved and self.booked_once and self.server_errors == 0


def cast(users: int) -> list[tuple[str, str]]:
    """Who the users are, for any number of them: (kind, username). A sign-up is a client who is not there yet."""
    originals = [f"{k}{i}" for i in range(1, 6) for k in ("std", "prem")]
    head = []
    for i in range(0, 10, 2):
        head += [("client", originals[i]), ("client", originals[i + 1])]
        if i == 0:
            head += [("advisor", "advisor1"), ("admin", "admin1")]
        if i == 4:
            head += [("advisor", "advisor1")]
        head += [("signup", ""), ("visitor", "")]
    out, signups, visitors = [], 0, 0
    for n in range(users):
        kind, name = head[n] if n < len(head) else (("signup", "") if n % 2 else ("visitor", ""))
        if kind == "signup" and (signups >= MOST_SIGNUPS or 10 + signups >= MOST_CLIENTS):
            kind = "visitor"
        if kind == "signup":
            signups += 1
            name = f"crowd{signups:02d}"
        elif kind == "visitor":
            visitors += 1
            name = f"visitor{visitors:02d}"
        out.append((kind, name))
    return out


class Crowd:
    def __init__(self, users: int = 12, threads: int | None = None, seconds: float = 3.0, *, model=None, think: float = 0.02,
                 seed: int = 1, standin_lock: bool = True, scenario: str = "") -> None:
        self.t = make_bank(model=model)
        self.model, self.seconds, self.think, self.seed = model, seconds, think, seed
        self.scenario = scenario or ("slow model" if model is not None else "no model")
        self.threads = max(1, min(threads or users, users))
        self.locked = standin_lock
        self.lock = threading.RLock()            # the stand-in, one call at a time; and what we write down about it
        self.history: dict[str, set[int]] = {}   # IBAN -> every balance the account held
        self.injected = 0
        self.confirmed: list[tuple[str, str]] = []  # (from IBAN, to IBAN), one per transfer the bank said it sent
        self.clients: list[User] = []            # the clients who are there (a sign-up joins when it is done)
        self.by_display: dict[str, User] = {}
        self.stats = Stats()
        self.mix: Counter = Counter()
        standin = self.t.standin
        inner = standin.request

        def request(token, method, path, body=None, idem=None):
            if not self.locked:
                out = inner(token, method, path, body, idem)
                if method != "GET":
                    self._write_down()
                return out
            with self.lock:
                out = inner(token, method, path, body, idem)
                if method != "GET":
                    self._write_down()
                return out

        standin.request = request                # the master client calls it through the instance
        self.users: list[User] = []
        for n, (kind, name) in enumerate(cast(users), start=1):
            u = User("client" if kind == "signup" else kind, name, n, signup=kind == "signup")
            if kind == "signup":
                u.display = f"Crowd Person {name[-2:]}"
            elif kind != "visitor":
                u.display = self.t.store.user(name)["display_name"]
            if kind == "client":
                held = standin.user(name)
                held["address"] = f"1 rue {u.tag}"
                account = standin.accounts[held["account_id"]]
                account["balance_minor"] += n    # its own cents, for the whole run
                u.iban = account["iban"]
                self._joined(u)
            self.users.append(u)
        self._write_down()
        self.start = {a["iban"]: a["balance_minor"] for a in standin.accounts.values()}
        self.start_sum = sum(self.start.values())

    # --- what the stand-in holds ------------------------------------------------------------
    def _write_down(self) -> None:
        with self.lock:
            for a in list(self.t.standin.accounts.values()):
                self.history.setdefault(a["iban"], set()).add(a["balance_minor"])

    def _joined(self, u: User) -> None:
        with self.lock:
            self.by_display[u.display] = u
            self.clients.append(u)

    def _tokens(self) -> list[str]:
        with self.lock:
            return [self.t.standin.system_token, *list(self.t.standin.tokens)]

    # --- one request ----------------------------------------------------------------------------
    def once(self, u: User, stats: Stats, method: str, path: str, fields: dict | None = None, *, expect: tuple = ()):
        """One request with the user's cookies, timed, and looked at. Returns the response, or None if the server
        raised. `expect` names statuses that are right here besides 200 and 303."""
        headers = {"Host": HOST, "Cookie": "; ".join(f"{k}={v}" for k, v in u.cookies.items())}
        body = b""
        if method == "POST":
            fields = dict(fields or {})
            if u.csrf and "sid" in u.cookies:
                fields.setdefault("csrf", u.csrf)
            body = urllib.parse.urlencode(fields).encode()
            headers |= {"Content-Type": "application/x-www-form-urlencoded", "Origin": f"https://{HOST}"}
        label = f"{method} {path}"
        began = time.perf_counter()
        try:
            r = self.t.app.handle(method, path, headers, body)
        except Exception:  # noqa: BLE001  (a real server would drop the connection here)
            stats.times.setdefault(label, []).append(time.perf_counter() - began)
            stats.statuses[599] += 1
            stats.found("the server raised", u, label)
            return None
        stats.times.setdefault(label, []).append(time.perf_counter() - began)
        stats.statuses[r.status] += 1
        for k, v in r.headers:
            if k == "Set-Cookie":
                name, value = v.split(";")[0].split("=", 1)
                if "Max-Age=0" in v:
                    u.cookies.pop(name, None)
                else:
                    u.cookies[name] = value
        self._look(u, stats, label, r, expect)
        return r

    def get(self, u: User, stats: Stats, path: str):
        r = self.once(u, stats, "GET", path)
        while r is not None and r.status == 303:
            r = self.once(u, stats, "GET", r.header("Location"))
        return r

    def post(self, u: User, stats: Stats, path: str, fields: dict | None = None, *, expect: tuple = ()):
        r = self.once(u, stats, "POST", path, fields, expect=expect)
        while r is not None and r.status == 303:
            r = self.once(u, stats, "GET", r.header("Location"))
        return r

    def _look(self, u: User, stats: Stats, label: str, r, expect: tuple) -> None:
        """What every answer is held to, whoever asked and whatever the page."""
        text = r.body if isinstance(r.body, str) else ""
        if r.status not in (200, 303):
            if r.status in expect:
                stats.expected[f"{label} {r.status}"] += 1
            elif r.status == 400 and SORRY["limit"] in html.unescape(text):
                stats.expected["the master bank's limit 400"] += 1
            else:
                stats.found(f"status {r.status}", u, label)
        everything = text + "".join(v for _, v in r.headers)
        if "mbu-" in everything or "mbs-" in everything or TOKEN_SHAPE.search(everything) \
                or any(t in everything for t in self._tokens()):
            stats.found("token in an answer", u, label)
        allowed = {u.tag} | ({u.chosen.tag} if u.chosen else set())
        if set(TAG.findall(text)) - allowed:
            stats.found("cross-data: another user's tag in a page", u, label)
        m = CSRF.search(text)
        if m:
            u.csrf = html.unescape(m.group(1))
        if r.status != 200 or not text.startswith("<!doctype html><html lang=\"en\"><head>"):
            return
        who = WHO.search(text)
        if "sid" not in u.cookies:
            if who:
                stats.found("cross-data: a visitor's page names a user", u, label)
            if IBAN.search(text):
                stats.found("cross-data: an IBAN in a visitor's page", u, label)
            return
        name = html.escape(u.display) + (f" for {html.escape(u.chosen.display)}" if u.chosen else "")
        if not who or who.group(1) != name:
            stats.found("cross-data: the page names another user", u, label)

    # --- what a balance may be ---------------------------------------------------------------------
    def _held(self, owner: User, cents: int) -> bool:
        with self.lock:
            return cents in self.history.get(owner.iban, ())

    @staticmethod
    def _cents(whole: str, part: str) -> int:
        return (abs(int(whole)) * 100 + int(part)) * (-1 if whole.startswith("-") else 1)

    def _account_page(self, u: User, stats: Stats, r, label: str = "GET /account") -> None:
        """An account page shows one IBAN, the owner's, and a balance the owner's account held."""
        owner = u.chosen if u.kind == "advisor" else u
        if r is None or r.status != 200 or owner is None:
            return
        if set(IBAN.findall(r.body)) != {owner.iban}:
            stats.found("cross-data: the account page's IBAN", u, label)
        m = PAGE_BALANCE.search(r.body)
        if not m or not self._held(owner, self._cents(*m.groups())):
            stats.found("cross-data: the account page's balance", u, label)
        if html.escape(owner.display) not in r.body:
            stats.found("cross-data: the account page's name", u, label)

    def _chat_balances(self, u: User, stats: Stats, text: str, label: str) -> None:
        """Every balance in the chat shown to this user is one its own account held (the advisor: the named client's)."""
        for line in BOT.findall(text):
            for m in OWN_BALANCE.finditer(line):
                if u.kind != "client" or not self._held(u, self._cents(*m.groups())):
                    stats.found("cross-data: a chat balance", u, label)
            for m in OTHER_BALANCE.finditer(line):
                owner = self.by_display.get(html.unescape(m.group(1)))
                if u.kind != "advisor" or owner is None or not self._held(owner, self._cents(m.group(2), m.group(3))):
                    stats.found("cross-data: a chat balance", u, label)

    def say(self, u: User, stats: Stats, message: str) -> str | None:
        """Post one chat message; the bot's last line, as text."""
        r = self.post(u, stats, "/chat", {"message": message})
        if r is None or r.status != 200:
            return None
        self._chat_balances(u, stats, r.body, "POST /chat")
        lines = BOT.findall(r.body)
        return html.unescape(lines[-1].replace("<br>", "\n")) if lines else ""

    # --- arriving ------------------------------------------------------------------------------------
    def arrive(self, u: User, stats: Stats) -> None:
        if u.kind == "visitor":
            self.get(u, stats, "/")
        elif u.signup:
            self.get(u, stats, "/signup")
            r = self.once(u, stats, "POST", "/signup", {"username": u.username, "password": f"pw-{u.username}",
                                                         "display_name": u.display, "address": f"2 rue {u.tag}",
                                                         "phone": "0600000000"})
            if r is None or r.status != 303 or "sid" not in u.cookies:
                stats.found("a sign-up did not log the new client in", u, "POST /signup")
                return
            with self.lock:
                held = self.t.standin.user(u.username)
                account = self.t.standin.accounts[held["account_id"]]
                account["balance_minor"] = SIGNUP_START + u.n
                self.injected += SIGNUP_START + u.n
                self.start[account["iban"]] = SIGNUP_START + u.n
                u.iban = account["iban"]
                self._write_down()
            self._joined(u)
            self._account_page(u, stats, self.get(u, stats, "/account"))
        else:
            self.get(u, stats, "/login")
            r = self.once(u, stats, "POST", "/login", {"username": u.username, "password": self.t.password(u.username)})
            if r is not None and r.status == 303:
                # The login page sends everyone to /account, which the server refuses to the admin (403): a fault of
                # bank/pages/auth.py that proof/test_bank_crowd.py holds as an expected failure. Counted, not hidden.
                r = self.once(u, stats, "GET", r.header("Location"), expect=())
            if "sid" not in u.cookies:
                stats.found("a login gave no session", u, "POST /login")
                return
            if u.kind == "client":
                self._account_page(u, stats, r)
        u.ready = True

    # --- one step of each kind of user ------------------------------------------------------------------
    def step(self, u: User, stats: Stats, rng: random.Random) -> str:
        if not u.ready:
            self.arrive(u, stats)
            return "arrive"
        u.steps += 1
        return {"client": self._client, "advisor": self._advisor, "admin": self._admin, "visitor": self._visitor}[u.kind](u, stats, rng)

    CLIENT_MIX = (("account", 5), ("transactions", 2), ("scheduled", 1), ("profile", 2), ("documents", 1), ("chat balance", 3),
                  ("chat open", 2), ("chat no keyword", 1), ("chat transfer then no", 2), ("transfer", 1))

    def _client(self, u: User, stats: Stats, rng: random.Random) -> str:
        what = rng.choices([w for w, _ in self.CLIENT_MIX], [n for _, n in self.CLIENT_MIX])[0]
        if what == "account":
            self._account_page(u, stats, self.get(u, stats, "/account"))
        elif what in ("transactions", "scheduled", "documents"):
            self.get(u, stats, "/" + what)
        elif what == "profile":
            r = self.get(u, stats, "/profile")
            if r is not None and r.status == 200 and u.tag not in r.body:
                stats.found("cross-data: the profile is not the user's own", u, "GET /profile")
        elif what == "chat balance":
            line = self.say(u, stats, "What is my balance?")
            if line is not None and not OWN_BALANCE.fullmatch(line.rstrip(".")):
                stats.found("the chat gave no balance", u, "POST /chat")
        elif what in ("chat open", "chat no keyword"):
            self._general(u, stats, what)
        elif what == "chat transfer then no":
            other = self._other(u, rng)
            line = self.say(u, stats, f"Send 1.00 EUR to {other.iban}")
            if line is not None and line.replace(PAYEE_NOTE + " ", "") != f"Send 1.00 EUR to IBAN {other.iban} from the account of {u.display}. Confirm?":
                stats.found("cross-data: the chat's confirmation line", u, "POST /chat")
            line = self.say(u, stats, "no")
            if line is not None and line != engine.CANCELLED:
                stats.found("a no did not cancel", u, "POST /chat")
        else:
            self._transfer(u, stats, rng)
        return what

    def _general(self, u: User, stats: Stats, what: str) -> None:
        """A question about the bank, and a sentence with no keyword: with a model, these are the slow ones."""
        line = self.say(u, stats, f"How do I open an account? {u.tag}" if what == "chat open" else f"{NO_KEYWORD} {u.tag}")
        if line is None:
            return
        if self.model is not None:
            right = line == SLOW_SENTENCE
        elif what == "chat open":
            right = line == engine.OPEN
        else:
            right = line.startswith(engine.OPEN)
        if not right:
            stats.found("the chat's general answer", u, "POST /chat")

    def _other(self, u: User, rng: random.Random) -> User:
        with self.lock:
            others = [c for c in self.clients if c is not u]
        return rng.choice(others)

    def _transfer(self, u: User, stats: Stats, rng: random.Random) -> None:
        """The two steps of the transfer page, 1 EUR to another client; one time in four the second step twice at once."""
        other = self._other(u, rng)
        r = self.post(u, stats, "/transfer", {"iban": other.iban, "amount": "1.00"})
        if r is None or r.status != 200:
            return
        if f"Send 1.00 EUR to IBAN {other.iban} from the account of {html.escape(u.display)}. Confirm?" not in r.body.replace(html.escape(PAYEE_NOTE) + " ", ""):
            stats.found("cross-data: the transfer page's confirmation line", u, "POST /transfer")
            self.post(u, stats, "/transfer/cancel")
            return
        twice = rng.random() < 0.25
        answers, second = [], Stats()
        clone = User(u.kind, u.username, u.n, display=u.display, iban=u.iban, cookies=dict(u.cookies), csrf=u.csrf)
        helper = threading.Thread(target=lambda: answers.append(self.once(clone, second, "POST", "/transfer/confirm", expect=(400,))))
        if twice:
            helper.start()
        answers.append(self.once(u, stats, "POST", "/transfer/confirm", expect=(400,) if twice else ()))
        if twice:
            helper.join()
            stats.add(second)
        sent = [a for a in answers if a is not None and a.status == 200 and "Transfer sent." in a.body]
        if sent:
            self.confirmed.append((u.iban, other.iban))
            m = re.search(r"New balance: (-?[0-9]+)\.([0-9]{2}) EUR", sent[0].body)
            if not m or not self._held(u, self._cents(*m.groups())):
                stats.found("cross-data: the balance after a transfer", u, "POST /transfer/confirm")
        elif all(a is not None and a.status == 400 for a in answers) and len(answers) == 2:
            stats.found("a transfer clicked twice was refused twice", u, "POST /transfer/confirm")

    def _advisor(self, u: User, stats: Stats, rng: random.Random) -> str:
        what = "choose" if u.chosen is None else rng.choice(("choose", "account", "account", "transactions", "profile", "chat balance", "list"))
        if what == "choose":
            with self.lock:
                client = rng.choice(self.clients)
            before, u.chosen = u.chosen, client  # the page that answers is already the new client's
            r = self.post(u, stats, "/advisor/choose", {"username": client.username})
            if r is None or r.status != 200:
                u.chosen = before
                return what
            self._account_page(u, stats, r, "POST /advisor/choose")
        elif what == "account":
            self._account_page(u, stats, self.get(u, stats, "/account"))
        elif what == "transactions":
            self.get(u, stats, "/transactions")
        elif what == "profile":
            r = self.get(u, stats, "/profile")
            if r is not None and r.status == 200 and u.chosen.tag not in r.body:
                stats.found("cross-data: the advisor's profile page is not the chosen client's", u, "GET /profile")
        elif what == "chat balance":
            line = self.say(u, stats, "What is the balance?")
            m = OTHER_BALANCE.fullmatch(line.rstrip(".")) if line is not None else None
            if line is not None and (not m or m.group(1) != u.chosen.display):
                stats.found("cross-data: the advisor's chat balance is not the chosen client's", u, "POST /chat")
        else:
            self.get(u, stats, "/advisor")
        return "advisor " + what

    def _admin(self, u: User, stats: Stats, rng: random.Random) -> str:
        what = rng.choice(("users", "users", "home", "chat offer"))
        if what == "users":
            r = self.get(u, stats, "/admin/users")
            if r is not None and r.status == 200 and not re.search(r"<p>[0-9]+ users\.</p>", r.body):
                stats.found("the admin's list is not a list", u, "GET /admin/users")
        elif what == "home":
            self.get(u, stats, "/")
        else:
            self.say(u, stats, "What does the bank offer?")
        return "admin " + what

    def _visitor(self, u: User, stats: Stats, rng: random.Random) -> str:
        what = rng.choice(("home", "chat page", "signup page", "login page", "chat open", "chat no keyword", "chat balance", "account"))
        if what in ("chat open", "chat no keyword"):
            self._general(u, stats, what)
        elif what == "chat balance":
            line = self.say(u, stats, "What is my balance?")
            if line is not None and line != engine.LOG_IN:
                stats.found("cross-data: a visitor was given a balance", u, "POST /chat")
        elif what == "account":
            r = self.once(u, stats, "GET", "/account")
            if r is not None and (r.status != 303 or r.header("Location") != "/login"):
                stats.found("cross-data: a visitor was given an account page", u, "GET /account")
        else:
            self.get(u, stats, {"home": "/", "chat page": "/chat", "signup page": "/signup", "login page": "/login"}[what])
        return "visitor " + what

    # --- the run --------------------------------------------------------------------------------------------
    def _work(self, k: int, mine: list[User], until: float, out: list) -> None:
        rng, stats, mix = random.Random(self.seed * 1000 + k), Stats(), Counter()
        turn = 0
        while True:  # every user arrives, whatever the time; then steps until the time is up
            u = mine[turn % len(mine)]
            turn += 1
            try:
                mix[self.step(u, stats, rng)] += 1
            except Exception as e:  # noqa: BLE001  (a fault of this script, not of the bank: counted, never hidden)
                stats.found(f"the script raised {type(e).__name__}", u, "step")
            if turn >= len(mine) and time.monotonic() >= until:
                break
            if self.think:
                time.sleep(rng.uniform(0, 2 * self.think))
        out.append((stats, mix))

    def run(self) -> Result:
        out: list = []
        until = time.monotonic() + self.seconds
        workers = [threading.Thread(target=self._work, args=(k, self.users[k::self.threads], until, out), daemon=True)
                   for k in range(self.threads)]
        began = time.monotonic()
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        took = time.monotonic() - began
        for stats, mix in out:
            self.stats.add(stats)
            self.mix += mix
        return self.tally(took)

    def tally(self, took: float = 0.0) -> Result:
        """What the stand-in holds now, against what the bank said it did."""
        standin = self.t.standin
        with self.lock:
            end = {a["iban"]: a["balance_minor"] for a in standin.accounts.values()}
            booked = len(standin.transactions)
        should = dict(self.start)
        for sender, receiver in self.confirmed:
            should[sender] -= EURO
            should[receiver] += EURO
        wrong = sum(1 for iban, cents in end.items() if should.get(iban) != cents)
        return Result(self.scenario, len(self.users), self.threads, took, self.stats, self.mix,
                      sum(self.stats.statuses.values()), self.start_sum, self.injected, sum(end.values()),
                      len(self.confirmed), booked, wrong, sum(1 for u in self.users if u.signup and u.ready),
                      getattr(self.model, "calls", 0), self.locked)


def run(users: int = 12, threads: int | None = None, seconds: float = 3.0, *, slow: bool = False, delay: float = 0.3,
        think: float = 0.02, seed: int = 1, standin_lock: bool = True) -> Result:
    """One scenario: with no model, or with the slow fixed one."""
    model = SlowModel(delay) if slow else None
    crowd = Crowd(users, threads, seconds, model=model, think=think, seed=seed, standin_lock=standin_lock)
    result = crowd.run()
    if model is not None and model.mixed:
        result.stats.findings["cross-data: the model was handed two users' text in one call"] += model.mixed
    return result


def report(r: Result) -> list[str]:
    ms = lambda s: f"{s * 1000:8.1f}"  # noqa: E731
    lines = [f"== {r.scenario}: {r.users} users on {r.threads} threads for {r.seconds:.1f} s "
             f"(stand-in master bank, one process{'' if r.standin_locked else ', stand-in NOT serialised'}) ==",
             f"requests: {r.requests} ({r.requests / max(r.seconds, 0.001):.0f} a second); sign-ups during the run: {r.signups}; "
             f"model calls: {r.model_calls}",
             f"{'path':<28}{'n':>7}{'p50 ms':>9}{'p95 ms':>9}{'max ms':>9}"]
    for label in sorted(r.stats.times, key=lambda k: (k.split(" ")[1], k)):
        v = sorted(r.stats.times[label])
        lines.append(f"{label:<28}{len(v):>7} {ms(v[len(v) // 2])} {ms(v[min(len(v) - 1, int(0.95 * len(v)))])} {ms(v[-1])}")
    lines += [f"pages without the chat and the password forms: p50 {ms(r.quantile(r.page_labels, 0.5)).strip()} ms, "
              f"p95 {ms(r.quantile(r.page_labels, 0.95)).strip()} ms, max {ms(r.quantile(r.page_labels, 1.0)).strip()} ms",
              f"the chat: p50 {ms(r.quantile(r.chat_labels, 0.5)).strip()} ms, p95 {ms(r.quantile(r.chat_labels, 0.95)).strip()} ms, "
              f"max {ms(r.quantile(r.chat_labels, 1.0)).strip()} ms",
              "answers by status: " + ", ".join(f"{s}: {n}" for s, n in sorted(r.stats.statuses.items())),
              f"answers that were not 200 or 303: {r.not_ok}, of which 5xx or raised: {r.server_errors}, "
              f"accounted for: {sum(r.stats.expected.values())}"]
    lines += [f"  accounted for: {k}: {n}" for k, n in sorted(r.stats.expected.items())]
    lines += [f"cross-data findings: {r.cross_data}",
              f"token in an answer: {r.token_leaks}",
              f"money: {r.start_sum} cents at the start, {r.injected} given to new clients, {r.end_sum} at the end: "
              f"{'conserved' if r.money_conserved else 'NOT CONSERVED'}",
              f"transfers: {r.confirmed} confirmed by the bank, {r.booked} booked at the stand-in, "
              f"{r.wrong_balances} accounts whose final balance is not start plus received minus sent: "
              f"{'each booked once' if r.booked_once else 'NOT EACH BOOKED ONCE'}"]
    lines += [f"FINDING {k}: {n}" for k, n in sorted(r.stats.findings.items())]
    seen = Counter(r.stats.where)
    lines += [f"  where: {what} | {kind} | {label}: {n}" for (what, kind, label), n in sorted(seen.items())]
    lines.append("PASS" if r.ok else "FAIL")
    return lines


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="A crowd on the bank, in one process, on the stand-in master bank.")
    p.add_argument("--users", type=int, default=24)
    p.add_argument("--threads", type=int, default=None, help="default: one per user")
    p.add_argument("--seconds", type=float, default=5.0, help="for each scenario")
    p.add_argument("--think", type=float, default=0.02, help="mean pause of a user between two steps, in seconds")
    p.add_argument("--scenario", choices=("none", "slow", "both"), default="both")
    p.add_argument("--delay", type=float, default=0.3, help="what one call of the slow model takes, in seconds")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--no-standin-lock", action="store_true", help="do not serialise the stand-in: shows its own faults")
    a = p.parse_args(argv)
    ok = True
    for slow in {"none": (False,), "slow": (True,), "both": (False, True)}[a.scenario]:
        r = run(a.users, a.threads, a.seconds, slow=slow, delay=a.delay, think=a.think, seed=a.seed,
                standin_lock=not a.no_standin_lock)
        print("\n".join(report(r)))
        print()
        ok = ok and r.ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
