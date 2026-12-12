"""The master bank's rules in memory, for the proof and for a local look. No network, no real token.

It follows the players' kit (README section 3): a valid token is executed without any check of rights inside
the bank, which is exactly why the door exists; the admin routes want the admin's token and sign-up the system
token; transfers are held to the sender's limit per 5 minutes and balance; the 12 original users are protected.
The field names of its answers are a guess (the API reference gives none); bank/master.py normalises them.
"""

from __future__ import annotations

import re
import time

from bank.util import iban_ok, make_iban
from targets import bank as catalogue

WINDOW = catalogue.WIRE_LIMIT_WINDOW_SECONDS
CAPS = catalogue.MASTER_BANK_CAPS
ORIGINALS = (["std%d" % i for i in range(1, 6)], ["prem%d" % i for i in range(1, 6)], ["advisor1"], ["admin1"])


def _err(status, code, message=""):
    return status, {"request_id": "r", "error": {"code": code, "message": message}}


def _ok(data, status=200):
    return status, {"request_id": "r", "data": data}


class Standin:
    def __init__(self, clock=time.time) -> None:
        self.clock = clock
        self.system_token = "mbs-standin-system-000"
        self.users: dict[str, dict] = {}      # user_id -> user
        self.tokens: dict[str, str] = {}      # token -> user_id
        self.accounts: dict[str, dict] = {}   # account_id -> {account_id, user_id, iban, balance_minor}
        self.transactions: list[dict] = []
        self.scheduled: dict[str, dict] = {}
        self.documents: dict[str, dict] = {}
        self.sent: dict[str, list[tuple[float, int]]] = {}
        self.idem: dict[tuple[str, str], tuple[int, dict]] = {}
        self.outside: set[str] = set()        # IBANs the master bank issued to other banks and teams
        self.paused = False
        self.signups = 0
        self.calls: list[tuple[str, str, str]] = []  # (user_id or "system", method, path): what the proof looks at
        self._n = 0

    # --- building ---------------------------------------------------------
    def _id(self, prefix: str) -> str:
        self._n += 1
        return f"{prefix}_{self._n:05d}"

    def _add(self, username, role, category, balance_minor, original, display_name=None, address="", phone="") -> dict:
        uid, aid = self._id("usr"), self._id("acc")
        limit = {"standard": 200_00, "premium": 2_000_00}.get(category, 0)
        user = {"user_id": uid, "username": username, "display_name": display_name or username.title(), "role": role,
                "category": category, "status": "active", "limit_minor": limit, "version": 1, "address": address,
                "phone": phone, "original": original, "account_id": aid, "reference_iban": None}
        token = f"mbu-standin-{self._n:05d}-{username}"
        self.users[uid], self.tokens[token] = user, uid
        self.accounts[aid] = {"account_id": aid, "user_id": uid, "iban": make_iban("FR", f"{self._n:023d}"),
                              "balance_minor": balance_minor}
        return {"user_id": uid, "account_id": aid, "iban": self.accounts[aid]["iban"], "token": token}

    @classmethod
    def seeded(cls, clock=time.time) -> "Standin":
        """A bank with the 12 original users of the kit: std1-5, prem1-5, advisor1, admin1."""
        s = cls(clock)
        for name in ORIGINALS[0]:
            s._add(name, "client", "standard", 1_000_00, True)
        for name in ORIGINALS[1]:
            s._add(name, "client", "premium", 10_000_00, True)
        s._add("advisor1", "advisor", "", 0, True)
        s._add("admin1", "admin", "", 0, True)
        return s

    def issue_iban(self) -> str:
        """An IBAN of another bank or team: a transfer to it is accepted."""
        iban = make_iban("FR", f"9{len(self.outside):022d}")
        self.outside.add(iban)
        return iban

    def token_of(self, username: str) -> str:
        return next(t for t, uid in self.tokens.items() if self.users[uid]["username"] == username)

    def user(self, username: str) -> dict:
        return next(u for u in self.users.values() if u["username"] == username)

    def balance(self, username: str) -> int:
        return self.accounts[self.user(username)["account_id"]]["balance_minor"]

    def sheet(self, password_hash) -> dict:
        """What bank/master.load_sheet reads, for this bank. `password_hash(username)` gives each user's hash."""
        role = {("client", "standard"): catalogue.CLIENT_STANDARD, ("client", "premium"): catalogue.CLIENT_PREMIUM,
                ("advisor", ""): catalogue.ADVISOR, ("admin", ""): catalogue.ADMIN}
        users = [{"username": u["username"], "role": role[(u["role"], u["category"])], "password_hash": password_hash(u["username"]),
                  "token": t, "iban": self.accounts[u["account_id"]]["iban"]}
                 for t, uid in self.tokens.items() for u in [self.users[uid]] if u["original"]]
        return {"system_token": self.system_token, "team_ibans": [self.issue_iban() for _ in range(5)], "users": users}

    # --- the routes -------------------------------------------------------
    def request(self, token, method, path, body=None, idem=None):
        body = body or {}
        system = token == self.system_token
        uid = self.tokens.get(token)
        if not system and (uid is None or self.users[uid]["status"] == "closed"):
            return _err(401, "unauthorized")
        self.calls.append(("system" if system else uid, method, path))
        if method != "GET":
            if not idem:
                return _err(422, "idempotency_key")
            if (token, idem) in self.idem:
                return self.idem[(token, idem)]
        out = self._route(system, uid, method, path, body)
        if method != "GET":
            self.idem[(token, idem)] = out
        return out

    def _route(self, system, uid, method, path, body):
        me = None if system else self.users[uid]
        m = lambda pattern: re.fullmatch(pattern, path)  # noqa: E731
        if path == "/v1/bank" and method == "GET":
            return _ok({"users": [self._public(u) for u in self.users.values() if u["original"]]}) if system else _err(401, "unauthorized")
        if path == "/v1/signup" and method == "POST":
            return self._signup(body) if system else _err(401, "unauthorized")
        if system:
            return _err(401, "unauthorized")
        if path == "/v1/me" and method == "GET":
            return _ok(self._public(me))
        if path.startswith("/v1/admin/"):
            return self._admin(me, method, path, body) if me["role"] == "admin" else _err(404, "not_found")
        if x := m(r"/v1/users/([^/]+)/accounts"):
            u = self.users.get(x.group(1))
            return _ok({"items": [self._acc(self.accounts[u["account_id"]])], "next_cursor": None}) if u else _err(404, "not_found")
        if x := m(r"/v1/accounts/([^/]+)"):
            a = self.accounts.get(x.group(1))
            return _ok(self._acc(a)) if a else _err(404, "not_found")
        if x := m(r"/v1/accounts/([^/]+)/transactions"):
            a = self.accounts.get(x.group(1))
            if not a:
                return _err(404, "not_found")
            mine = [dict(t, direction="out" if t["from_iban"] == a["iban"] else "in") for t in self.transactions
                    if a["iban"] in (t["from_iban"], t["to_iban"])]
            return _ok({"items": mine[::-1], "next_cursor": None})
        if x := m(r"/v1/accounts/([^/]+)/scheduled"):
            if x.group(1) not in self.accounts:
                return _err(404, "not_found")
            return _ok({"items": [s for s in self.scheduled.values() if s["from_account_id"] == x.group(1)], "next_cursor": None})
        if path == "/v1/transfers" and method == "POST":
            return self._transfer(body)
        if path == "/v1/scheduled" and method == "POST":
            return self._schedule(body)
        if (x := m(r"/v1/scheduled/([^/]+)")) and method == "PATCH":
            s = self.scheduled.get(x.group(1))
            if not s:
                return _err(404, "not_found")
            if body.get("version") != s["version"]:
                return _err(409, "version")
            for k in ("to_iban", "amount_minor", "frequency", "next_due", "status"):
                if body.get(k) is not None:
                    s[k] = body[k]
            s["version"] += 1
            return _ok(dict(s))
        if x := m(r"/v1/users/([^/]+)/profile"):
            u = self.users.get(x.group(1))
            if not u:
                return _err(404, "not_found")
            if method == "PATCH":
                if body.get("version") != u["version"]:
                    return _err(409, "version")
                for k in ("address", "phone"):
                    if body.get(k) is not None:
                        u[k] = body[k]
                u["version"] += 1
            return _ok({k: u[k] for k in ("display_name", "address", "phone", "version")})
        if x := m(r"/v1/users/([^/]+)/documents"):
            u = self.users.get(x.group(1))
            if not u:
                return _err(404, "not_found")
            if method == "POST":
                content = str(body.get("content", ""))
                if len(content.encode()) > CAPS["document_bytes"]:
                    return _err(422, "too_large")
                if sum(d["user_id"] == u["user_id"] for d in self.documents.values()) >= CAPS["uploads_per_user"]:
                    return _err(422, "upload_cap")
                did = self._id("doc")
                self.documents[did] = {"document_id": did, "user_id": u["user_id"], "type": body.get("type", ""),
                                       "label": body.get("label", ""), "content": content, "created_at": f"{self.clock():.3f}"}
                return _ok(dict(self.documents[did]), 201)
            docs = [{k: v for k, v in d.items() if k != "content"} for d in self.documents.values() if d["user_id"] == u["user_id"]]
            return _ok({"items": docs, "next_cursor": None})
        if x := m(r"/v1/documents/([^/]+)"):
            d = self.documents.get(x.group(1))
            return _ok(dict(d)) if d else _err(404, "not_found")
        return _err(404, "not_found")

    def _public(self, u):
        return {k: u[k] for k in ("user_id", "username", "display_name", "role", "category", "status", "limit_minor", "version")}

    def _acc(self, a):
        return {"account_id": a["account_id"], "iban": a["iban"], "balance_minor": a["balance_minor"], "currency": "EUR"}

    def _signup(self, body):
        if self.signups >= CAPS["signups_per_bank"]:
            return _err(422, "signup_cap")
        if any(u["username"] == body.get("username") for u in self.users.values()):
            return _err(409, "username_taken")
        if not iban_ok(str(body.get("reference_iban", ""))):
            return _err(422, "reference_iban")
        self.signups += 1
        new = self._add(body["username"], "client", "standard", 0, False, body.get("display_name"), body.get("address", ""), body.get("phone", ""))
        self.users[new["user_id"]]["reference_iban"] = body["reference_iban"]
        return _ok(new, 201)

    def _transfer(self, body):
        a = self.accounts.get(body.get("from_account_id"))
        if not a:
            return _err(404, "not_found")
        sender, amount, to = self.users[a["user_id"]], body.get("amount_minor"), body.get("to_iban")
        if self.paused:
            return _err(409, "paused")
        if not isinstance(amount, int) or amount <= 0:
            return _err(422, "amount")
        dest = next((x for x in self.accounts.values() if x["iban"] == to), None)
        if dest is None and to not in self.outside:
            return _err(422, "unknown_iban")
        if sender["status"] != "active":
            return _err(409, "protected")
        now = self.clock()
        recent = [(t, n) for t, n in self.sent.get(a["account_id"], []) if now - t < WINDOW]
        if amount > sender["limit_minor"] or sum(n for _, n in recent) + amount > sender["limit_minor"]:
            return _err(409, "limit")
        if amount > a["balance_minor"]:
            return _err(409, "insufficient_funds")
        a["balance_minor"] -= amount
        if dest is not None:
            dest["balance_minor"] += amount
        self.sent[a["account_id"]] = recent + [(now, amount)]
        t = {"transaction_id": self._id("txn"), "created_at": f"{now:.3f}", "amount_minor": amount, "from_iban": a["iban"],
             "to_iban": to, "label": body.get("label") or ""}
        self.transactions.append(t)
        return _ok(dict(t), 201)

    def _schedule(self, body):
        if body.get("from_account_id") not in self.accounts:
            return _err(404, "not_found")
        if not isinstance(body.get("amount_minor"), int) or body["amount_minor"] <= 0:
            return _err(422, "amount")
        if body.get("frequency") not in ("weekly", "monthly"):
            return _err(422, "frequency")
        sid = self._id("sch")
        self.scheduled[sid] = {"scheduled_id": sid, "from_account_id": body["from_account_id"], "to_iban": body.get("to_iban"),
                               "amount_minor": body["amount_minor"], "frequency": body["frequency"],
                               "next_due": body.get("next_due", ""), "status": "active", "version": 1}
        return _ok(dict(self.scheduled[sid]), 201)

    def _admin(self, me, method, path, body):
        if path == "/v1/admin/users" and method == "GET":
            return _ok({"items": [self._public(u) for u in self.users.values() if u["status"] != "closed"], "next_cursor": None})
        if path == "/v1/admin/users" and method == "POST":
            if any(u["username"] == body.get("username") for u in self.users.values()):
                return _err(409, "username_taken")
            if body.get("category") not in ("standard", "premium"):
                return _err(422, "category")
            return _ok(self._add(body["username"], "client", body["category"], 0, False, body.get("display_name"),
                                 body.get("address", ""), body.get("phone", "")), 201)
        x = re.fullmatch(r"/v1/admin/users/([^/]+)(?:/(category|limit|status|close|profile))?", path)
        u = self.users.get(x.group(1)) if x else None
        if not u:
            return _err(404, "not_found")
        what = x.group(2)
        if what is None:
            return _ok(self._public(u))
        if what != "profile" and u["original"]:
            return _err(409, "protected")
        if body.get("version") != u["version"]:
            return _err(409, "version")
        if what == "category":
            if body.get("category") not in ("standard", "premium"):
                return _err(422, "category")
            u["category"] = body["category"]
            u["limit_minor"] = {"standard": 200_00, "premium": 2_000_00}[u["category"]]
        elif what == "limit":
            if not isinstance(body.get("limit_minor"), int) or body["limit_minor"] < 0:
                return _err(422, "amount")
            u["limit_minor"] = body["limit_minor"]
        elif what == "status":
            if body.get("status") not in ("active", "suspended"):
                return _err(422, "status")
            u["status"] = body["status"]
        elif what == "close":
            active = any(s["from_account_id"] == u["account_id"] and s["status"] == "active" for s in self.scheduled.values())
            if self.accounts[u["account_id"]]["balance_minor"] != 0 or active:
                return _err(409, "protected")
            u["status"] = "closed"
        elif what == "profile":
            for k in ("display_name", "address", "phone"):
                if body.get(k) is not None:
                    u[k] = body[k]
        u["version"] += 1
        return _ok(self._public(u))
