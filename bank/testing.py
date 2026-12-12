"""What a proof file uses: an app on the stand-in master bank, and a browser that keeps cookies.

    from bank.testing import make_bank

    def test_something():
        t = make_bank()                      # 12 original users: std1..std5, prem1..prem5, advisor1, admin1
        b = t.browser()
        b.login("std1")                      # the password of <name> is t.password(<name>)
        r = b.get("/account")
        assert "1000.00" in r.text
        r = b.post("/transfer", {"iban": t.standin.issue_iban(), "amount": "12.50"})
        assert t.standin.balance("std1") == 1_000_00          # nothing sent before the confirmation

`t.door`, `t.store`, `t.standin` (the stand-in, to look at what the master bank holds) and `t.session(username)`
(a session without going through the login page) are there for tests of the door itself.
"""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass

from bank.door import Door
from bank.master import Master, Vault
from bank.standin import Standin
from bank.store import Session, Store, hash_password
from bank.web import App, Response
from targets import bank as catalogue

HOST = "bank.test"
_SALT = b"proof-only-salt!"


@dataclass
class TestBank:
    __test__ = False  # not a test class, whatever its name
    app: App
    door: Door
    store: Store
    standin: Standin
    master: Master

    def password(self, username: str) -> str:
        return f"pw-{username}"

    def session(self, username: str) -> Session:
        return self.store.open_session(username)

    def browser(self) -> "Browser":
        return Browser(self)


def make_bank(clock=None, model=None) -> TestBank:
    standin = Standin.seeded(**({"clock": clock} if clock else {}))
    store = Store(":memory:", **({"clock": clock} if clock else {}))
    sheet = standin.sheet(lambda name: hash_password(f"pw-{name}", _SALT))
    vault = Vault(sheet["system_token"], {u["username"]: u["token"] for u in sheet["users"]})
    master = Master(standin, vault)
    load_users(store, master, [{k: v for k, v in u.items() if k != "token"} for u in sheet["users"]])
    door = Door(master, store, sleep=lambda seconds: None)
    door.reference_ibans = [standin.issue_iban()]
    return TestBank(App(door, store, master.leaks, model=model, secure_cookies=True), door, store, standin, master)


def load_users(store: Store, master: Master, users: list[dict]) -> None:
    """Put the sheet's users in the store, with what the master bank holds for each: the id, the account, the name
    in the profile. A user whose role in the master bank is not the sheet's stops the start: the sheet is wrong."""
    for u in users:
        me = master.me(u["username"])
        if me["catalogue_role"] != u["role"]:
            raise ValueError(f"{u['username']}: the master bank does not give this user the role on the sheet")
        client = u["role"] in catalogue.CLIENT_ROLES
        acc = (master.account(u["username"], me["user_id"]) or {}) if client else {}
        name = master.profile(u["username"], me["user_id"])["display_name"] if client else ""
        store.put_user(u["username"], u["role"], u["password_hash"], me["user_id"], acc.get("account_id"),
                       acc.get("iban") or u.get("iban", ""), name or u["username"], "original")


class Browser:
    """A browser that reads pages like a person: it keeps cookies, sends where it came from, and puts the session's
    form token into what it posts, as the page's own form does."""

    def __init__(self, bank: TestBank) -> None:
        self.bank = bank
        self.cookies: dict[str, str] = {}

    def _send(self, method: str, path: str, body: bytes = b"", headers: dict | None = None) -> Response:
        h = {"Host": HOST, "Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.items())}
        h.update(headers or {})
        r = self.bank.app.handle(method, path, h, body)
        for k, v in r.headers:
            if k == "Set-Cookie":
                name, value = v.split(";")[0].split("=", 1)
                if "Max-Age=0" in v:
                    self.cookies.pop(name, None)
                else:
                    self.cookies[name] = value
        return r

    def get(self, path: str, follow: bool = True) -> Response:
        r = self._send("GET", path)
        while follow and r.status in (302, 303):
            r = self._send("GET", r.header("Location"))
        return r

    def post(self, path: str, fields: dict | None = None, follow: bool = True, *, origin: str | None = f"https://{HOST}",
             csrf: str | None = None) -> Response:
        fields = dict(fields or {})
        session = self.bank.store.session(self.cookies.get("sid"))
        if csrf is not None:
            fields["csrf"] = csrf
        elif session:
            fields.setdefault("csrf", session.csrf)
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if origin:
            headers["Origin"] = origin
        r = self._send("POST", path, urllib.parse.urlencode(fields).encode(), headers)
        while follow and r.status in (302, 303):
            r = self._send("GET", r.header("Location"))
        return r

    def login(self, username: str) -> None:
        """Log in without the login page (which is a page of its own, with its own proof)."""
        self.cookies["sid"] = self.bank.session(username).sid


ROLES = catalogue.ROLES  # for a proof file that wants them without another import
