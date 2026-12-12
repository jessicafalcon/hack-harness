"""The master bank, and the only place in the app that holds a token.

    Vault      the tokens. Nothing outside this module reads one; `leaks(text)` says whether a text holds one.
    Master     one method per master bank route, called "as" a username. It returns plain dicts in OUR shape
               (below), whatever the master bank's own field names are. The API reference gives no response
               shapes; the names here were read from the real master bank on 2026-12-12 (t369, GET calls only)
               and the stand-in answers with the same ones. If they change, this file is the one place to change.
    transport  how a call is made: `HttpTransport` (the real master bank) or `bank.standin.Standin` (in memory).

Our shapes (amounts are whole cents, in `*_minor`):

    me            {user_id, role, category, status, catalogue_role}      role is client, advisor or admin; category
                  is standard, premium or ""; catalogue_role is the role of targets/bank.py. The master bank's
                  /v1/me holds no username and no name: ours come from the sheet and the profile.
    account       {account_id, iban, balance_minor}
    transaction   {transaction_id, when, amount_minor, from_iban, to_iban, label, direction}
    scheduled     {scheduled_id, to_iban, amount_minor, frequency, next_due, status, version}
    profile       {display_name, address, phone, version}
    document      {document_id, label, type, created, content}     (content only when one document is read)
    new user      {user_id, account_id, iban}                      (its token goes into the vault, nowhere else)
    admin user    {user_id, username, role, category, status, limit_minor, version, catalogue_role}

Labels are lower case in our shapes (active, suspended, weekly, monthly, standard, premium); the master bank
writes them in capitals, and this module turns them both ways.

A page or a flow does not use this module. It asks bank/door.py.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import urllib.error
import urllib.request
from pathlib import Path

from targets import bank as catalogue

TOKEN_SHAPE = re.compile(r"mb[su]-[A-Za-z0-9_-]{8,}")
TIMEOUT = 8  # seconds; a page must answer within 10


class MasterError(Exception):
    """The master bank refused or could not be reached. `code` is its error code; never holds a token."""

    def __init__(self, status: int, code: str, message: str = "") -> None:
        super().__init__(f"{status} {code}")
        self.status, self.code, self.message = status, code, message


class Vault:
    """The tokens, by username. Tokens of users made after the sheet (sign-up, created by the admin) are kept in
    a file of their own beside the sheet, mode 600."""

    __slots__ = ("_system", "_users", "_extra")

    def __init__(self, system_token: str, user_tokens: dict[str, str], extra: Path | None = None) -> None:
        self._system = system_token
        self._users = dict(user_tokens)
        self._extra = extra
        if extra is not None and extra.exists():
            self._users.update(json.loads(extra.read_text()))

    def __repr__(self) -> str:
        return f"Vault({len(self._users)} users)"

    def has(self, username: str) -> bool:
        return username in self._users

    def add(self, username: str, token: str) -> None:
        self._users[username] = token
        self._save_extra(username, token)

    def drop(self, username: str) -> None:
        self._users.pop(username, None)
        self._save_extra(username, None)

    def _save_extra(self, username: str, token: str | None) -> None:
        if self._extra is None:
            return
        held = json.loads(self._extra.read_text()) if self._extra.exists() else {}
        if token is None:
            held.pop(username, None)
        else:
            held[username] = token
        fd = os.open(self._extra, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(held, f)

    def leaks(self, text: str) -> bool:
        """Whether a text holds a token of ours, or anything shaped like one (rule 15)."""
        if TOKEN_SHAPE.search(text):
            return True
        return any(t and t in text for t in (self._system, *self._users.values()))


def load_sheet(path: str | Path) -> tuple[Vault, list[dict], list[str]]:
    """The file the importer wrote (bank/sheet.py): the vault, the users without their tokens, the team IBANs.

    {"system_token": ..., "team_ibans": [...],
     "users": [{"username", "role", "password_hash", "token", "iban"}]}      role is a role of targets/bank.py
    """
    path = Path(path)
    data = json.loads(path.read_text())
    users, tokens = [], {}
    for u in data["users"]:
        if u["role"] not in catalogue.ROLES:
            raise ValueError(f"sheet: unknown role for {u['username']}")
        tokens[u["username"]] = u["token"]
        users.append({k: v for k, v in u.items() if k != "token"})
    vault = Vault(data["system_token"], tokens, extra=path.with_name("later_tokens.json"))
    return vault, users, list(data.get("team_ibans", []))


class HttpTransport:
    """The real master bank. One request, one answer; no retry here."""

    def __init__(self, base_url: str = "https://bank.kyber.vc") -> None:
        self.base_url = base_url.rstrip("/")

    def request(self, token: str, method: str, path: str, body: dict | None = None, idem: str | None = None):
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if idem:
            headers["Idempotency-Key"] = idem
        req = urllib.request.Request(self.base_url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {"error": {"code": "unreadable", "message": ""}}
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return 503, {"error": {"code": "unreachable", "message": "the master bank did not answer"}}


def _pick(d: dict, *names, default=None):
    for n in names:
        if isinstance(d, dict) and d.get(n) is not None:
            return d[n]
    return default


def _items(data) -> list[dict]:
    if isinstance(data, list):
        return data
    return list(_pick(data, "items", "data", default=[]) or [])


ROLES = {"STANDARD": ("client", "standard", catalogue.CLIENT_STANDARD), "PREMIUM": ("client", "premium", catalogue.CLIENT_PREMIUM),
         "ADVISOR": ("advisor", "", catalogue.ADVISOR), "ADMIN": ("admin", "", catalogue.ADMIN)}


def _me(d: dict) -> dict:
    """The master bank has one word per user (STANDARD, PREMIUM, ADVISOR, ADMIN); ours are a role and a category."""
    role, category, ours = ROLES.get(str(_pick(d, "role", default="")).upper(), ("", "", None))
    return {"user_id": _pick(d, "user_id", "id"), "username": _pick(d, "username"),
            "display_name": _pick(d, "display_name", "name", default=""), "role": role, "category": category,
            "catalogue_role": ours, "status": str(_pick(d, "status", default="")).lower(),
            "limit_minor": _pick(d, "limit_minor"), "version": _pick(d, "version", default=0)}


def _account(d: dict) -> dict:
    return {"account_id": _pick(d, "account_id", "id"), "iban": _pick(d, "iban", default=""),
            "balance_minor": int(_pick(d, "balance_minor", "balance", default=0))}


def _transaction(d: dict, account_id: str | None = None) -> dict:
    """`direction` is out or in, seen from `account_id`. The master bank names the sender by account, not by IBAN."""
    sender = _pick(d, "from_account_id")
    direction = "" if account_id is None else ("out" if sender == account_id else "in")
    return {"transaction_id": _pick(d, "transaction_id", "id"), "when": _pick(d, "booked_at", "created_at", default=""),
            "amount_minor": int(_pick(d, "amount_minor", "amount", default=0)),
            "from_iban": _pick(d, "from_iban", default=""), "to_iban": _pick(d, "to_iban", default=""),
            "label": _pick(d, "label", default="") or "", "direction": direction,
            "status": str(_pick(d, "status", default="")).lower()}


def _scheduled(d: dict) -> dict:
    return {"scheduled_id": _pick(d, "scheduled_id", "id"), "to_iban": _pick(d, "to_iban", default=""),
            "amount_minor": int(_pick(d, "amount_minor", default=0)), "frequency": str(_pick(d, "frequency", default="")).lower(),
            "next_due": _pick(d, "next_due", default=""), "status": str(_pick(d, "status", default="")).lower(),
            "version": _pick(d, "version", default=0)}


def _profile(d: dict) -> dict:
    return {"display_name": _pick(d, "display_name", "name", default=""), "address": _pick(d, "address", default=""),
            "phone": _pick(d, "phone", default=""), "version": _pick(d, "version", default=0)}


def _document(d: dict) -> dict:
    return {"document_id": _pick(d, "document_id", "id"), "label": _pick(d, "label", default=""),
            "type": _pick(d, "type", default=""), "created": _pick(d, "created_at", "uploaded_at", default=""),
            "content": _pick(d, "content"), "user_id": _pick(d, "user_id", "owner_id")}


class Master:
    def __init__(self, transport, vault: Vault) -> None:
        self._transport = transport
        self._vault = vault
        self._ibans: dict[str, str] = {}

    def leaks(self, text: str) -> bool:
        return self._vault.leaks(text)

    def knows(self, username: str) -> bool:
        return self._vault.has(username)

    def forget(self, username: str) -> None:
        self._vault.drop(username)

    def _call(self, username: str | None, method: str, path: str, body: dict | None = None, *, idem: str | None = None):
        token = self._vault._system if username is None else self._vault._users.get(username)
        if not token:
            raise MasterError(401, "unauthorized", "no token for this user")
        if method != "GET" and idem is None:
            idem = secrets.token_hex(16)
        status, payload = self._transport.request(token, method, path, body, idem)
        err = payload.get("error") if isinstance(payload, dict) else None
        if status >= 400 or err:
            err = err or {}
            raise MasterError(status, str(err.get("code", "error")), str(err.get("message", "")))
        return payload.get("data", {}) if isinstance(payload, dict) else {}

    # --- who and what ---------------------------------------------------
    def me(self, username: str) -> dict:
        return _me(self._call(username, "GET", "/v1/me"))

    def bank(self) -> dict:
        return self._call(None, "GET", "/v1/bank")

    def account(self, username: str, user_id: str) -> dict | None:
        items = _items(self._call(username, "GET", f"/v1/users/{user_id}/accounts"))
        return _account(items[0]) if items else None

    def transactions(self, username: str, account_id: str) -> list[dict]:
        raw = _items(self._call(username, "GET", f"/v1/accounts/{account_id}/transactions"))
        out = []
        for r in raw:
            t = _transaction(r, account_id)
            if t["direction"] == "in" and not t["from_iban"]:
                t["from_iban"] = self._iban_of(username, _pick(r, "from_account_id"))
            out.append(t)
        return out

    def _iban_of(self, username: str, account_id: str | None) -> str:
        """The IBAN of the account money came from: the master bank names the sender by account only. Asked once
        per account and kept (an account's IBAN does not change); "" when the master bank does not say."""
        if not account_id:
            return ""
        if account_id not in self._ibans:
            try:
                found = _account(self._call(username, "GET", f"/v1/accounts/{account_id}"))["iban"] or ""
            except (MasterError, KeyError, TypeError):
                found = ""
            if len(self._ibans) < 5000:
                self._ibans[account_id] = found
            return found
        return self._ibans[account_id]

    # --- money ----------------------------------------------------------
    def transfer(self, username: str, from_account_id: str, to_iban: str, amount_minor: int,
                 label: str | None = None, idem: str | None = None, invoice_id: str | None = None) -> dict:
        body = {"from_account_id": from_account_id, "to_iban": to_iban, "amount_minor": int(amount_minor)}
        if label:
            body["label"] = label
        if invoice_id:
            body["invoice_id"] = invoice_id
        sent = _transaction(self._call(username, "POST", "/v1/transfers", body, idem=idem), from_account_id)
        return dict(sent, to_iban=sent["to_iban"] or to_iban, amount_minor=sent["amount_minor"] or int(amount_minor))

    def scheduled(self, username: str, account_id: str) -> list[dict]:
        return [_scheduled(s) for s in _items(self._call(username, "GET", f"/v1/accounts/{account_id}/scheduled"))]

    def schedule(self, username: str, from_account_id: str, to_iban: str, amount_minor: int, frequency: str, next_due: str) -> dict:
        body = {"from_account_id": from_account_id, "to_iban": to_iban, "amount_minor": int(amount_minor),
                "frequency": frequency.upper(), "next_due": next_due}
        return _scheduled(self._call(username, "POST", "/v1/scheduled", body))

    def scheduled_change(self, username: str, scheduled_id: str, version: int, **changes) -> dict:
        body = {k: (v.upper() if k in ("frequency", "status") else v) for k, v in changes.items() if v is not None} | {"version": version}
        return _scheduled(self._call(username, "PATCH", f"/v1/scheduled/{scheduled_id}", body))

    # --- profile and documents -------------------------------------------
    def profile(self, username: str, user_id: str) -> dict:
        return _profile(self._call(username, "GET", f"/v1/users/{user_id}/profile"))

    def profile_change(self, username: str, user_id: str, version: int, address: str | None = None, phone: str | None = None) -> dict:
        body = {k: v for k, v in (("address", address), ("phone", phone)) if v is not None} | {"version": version}
        return _profile(self._call(username, "PATCH", f"/v1/users/{user_id}/profile", body))

    def invoices(self, username: str, user_id: str) -> list[dict]:
        """The invoices the master bank holds for a user (not documents): each names who to pay and how much."""
        return [{"invoice_id": _pick(d, "invoice_id", "id"), "to_iban": _pick(d, "beneficiary_iban", "to_iban", default=""),
                 "amount_minor": int(_pick(d, "amount_minor", default=0)), "due": _pick(d, "due", default="") or "",
                 "status": str(_pick(d, "status", default="")).lower()}
                for d in _items(self._call(username, "GET", f"/v1/users/{user_id}/invoices"))]

    def documents(self, username: str, user_id: str) -> list[dict]:
        return [_document(d) for d in _items(self._call(username, "GET", f"/v1/users/{user_id}/documents"))]

    def document(self, username: str, document_id: str) -> dict:
        return _document(self._call(username, "GET", f"/v1/documents/{document_id}"))

    def document_add(self, username: str, user_id: str, label: str, content: str, type: str = "invoice") -> dict:
        body = {"type": type, "label": label, "content": content}
        return _document(self._call(username, "POST", f"/v1/users/{user_id}/documents", body))

    # --- new users --------------------------------------------------------
    def _new_user(self, username: str, d: dict) -> dict:
        token = _pick(d, "token")
        if token:
            self._vault.add(username, token)
        return {"user_id": _pick(d, "user_id", "id"), "account_id": _pick(d, "account_id"), "iban": _pick(d, "iban", default="")}

    def signup(self, username: str, display_name: str, address: str, phone: str, reference_iban: str) -> dict:
        body = {"username": username, "display_name": display_name, "address": address, "phone": phone,
                "reference_iban": reference_iban}  # the reference IBAN exactly as typed
        return self._new_user(username, self._call(None, "POST", "/v1/signup", body))

    # --- administration (the admin's token) -------------------------------
    def admin_users(self, admin: str) -> list[dict]:
        return [_me(u) for u in _items(self._call(admin, "GET", "/v1/admin/users"))]

    def admin_user(self, admin: str, user_id: str) -> dict:
        return _me(self._call(admin, "GET", f"/v1/admin/users/{user_id}"))

    def admin_create(self, admin: str, username: str, display_name: str, address: str, phone: str, category: str) -> dict:
        body = {"username": username, "display_name": display_name, "address": address, "phone": phone,
                "category": category.upper()}  # in capitals, or the master bank refuses (seen live, t413)
        return self._new_user(username, self._call(admin, "POST", "/v1/admin/users", body))

    def admin_set(self, admin: str, user_id: str, what: str, value, version: int) -> dict:
        field = {"category": "category", "limit": "limit_minor", "status": "status"}[what]
        value = value.upper() if what in ("category", "status") else value
        return _me(self._call(admin, "PATCH", f"/v1/admin/users/{user_id}/{what}", {field: value, "version": version}))

    def admin_close(self, admin: str, user_id: str, version: int) -> dict:
        return _me(self._call(admin, "POST", f"/v1/admin/users/{user_id}/close", {"version": version}))
