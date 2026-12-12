"""Our own data, in SQLite: who our users are (never their tokens), sessions, the one pending proposal of a
session, chat history, failed logins and the log of who did what. The master bank holds everything about money.

`Store(":memory:")` for the proof; a file beside the team sheet when the app runs (bank/__main__.py).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass

PROPOSAL_SECONDS = 300  # rule 5: a proposal expires after 5 minutes
SESSION_SECONDS = 4 * 3600

SCHEMA = """
create table if not exists users (username text primary key, role text, pw_hash text, user_id text, account_id text,
    iban text, display_name text, origin text);
create table if not exists sessions (sid text primary key, username text, acting_for text, csrf text, seen real);
create table if not exists proposals (sid text primary key, body text, made real);
create table if not exists chat (key text, role text, text text, at real);
create table if not exists failures (username text, at real);
create table if not exists model_counts (name text primary key, n integer);
create table if not exists suspended (username text primary key, at real);
create table if not exists audit (at real, username text, role text, operation text, target text, decision text, detail text);
"""


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        kind, salt, digest = stored.split("$")
        if kind != "scrypt":
            return False
        return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)).split("$")[2], digest)
    except (ValueError, AttributeError):
        return False


@dataclass(frozen=True)
class Session:
    sid: str
    username: str
    acting_for: str | None
    csrf: str


class Store:
    def __init__(self, path: str = ":memory:", clock=time.time) -> None:
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self.clock = clock
        with self._lock:
            self._db.executescript(SCHEMA)

    def _q(self, sql: str, *args) -> list[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # --- users ------------------------------------------------------------
    def put_user(self, username, role, pw_hash, user_id, account_id, iban, display_name, origin) -> None:
        self._q("insert or replace into users values (?,?,?,?,?,?,?,?)", username, role, pw_hash, user_id, account_id,
                iban, display_name, origin)

    def user(self, username: str) -> dict | None:
        rows = self._q("select * from users where username = ?", username)
        return dict(rows[0]) if rows else None

    def users(self, roles: tuple[str, ...] | None = None) -> list[dict]:
        rows = [dict(r) for r in self._q("select * from users order by origin, username")]
        return [r for r in rows if roles is None or r["role"] in roles]

    def set_role(self, username: str, role: str) -> None:
        self._q("update users set role = ? where username = ?", role, username)

    def remove_user(self, username: str) -> None:
        self._q("delete from sessions where username = ? or acting_for = ?", username, username)
        self._q("delete from users where username = ?", username)

    def password_ok(self, username: str, password: str) -> bool:
        u = self.user(username)
        # hash even for an unknown name, so the answer takes the same time
        return check_password(password, u["pw_hash"] if u else hash_password("x", b"0" * 16)) and u is not None

    # --- sessions -----------------------------------------------------------
    def open_session(self, username: str) -> Session:
        s = Session(secrets.token_urlsafe(32), username, None, secrets.token_urlsafe(24))
        self._q("insert into sessions values (?,?,?,?,?)", s.sid, s.username, None, s.csrf, self.clock())
        return s

    def session(self, sid: str | None) -> Session | None:
        if not sid:
            return None
        rows = self._q("select * from sessions where sid = ?", sid)
        if not rows or self.clock() - rows[0]["seen"] > SESSION_SECONDS:
            return None
        if self.suspended(rows[0]["username"]):  # no access at all: a session that was open is worth nothing
            return None
        self._q("update sessions set seen = ? where sid = ?", self.clock(), sid)
        r = rows[0]
        return Session(r["sid"], r["username"], r["acting_for"], r["csrf"])

    def suspended(self, username: str | None) -> bool:
        return bool(username) and bool(self._q("select 1 from suspended where username = ?", username))

    def set_suspended(self, username: str, yes: bool) -> None:
        """Suspend: every session of the user ends at once, with what it had stored. Reactivate: they log in again."""
        if not yes:
            self._q("delete from suspended where username = ?", username)
            return
        self._q("insert or replace into suspended values (?,?)", username, self.clock())
        for row in self._q("select sid from sessions where username = ?", username):
            self.close_session(row["sid"])
        self._q("update sessions set acting_for = null where acting_for = ?", username)

    def close_session(self, sid: str) -> None:
        for table, col in (("sessions", "sid"), ("proposals", "sid"), ("chat", "key")):
            self._q(f"delete from {table} where {col} = ?", sid)

    def set_acting_for(self, sid: str, username: str | None) -> None:
        self._q("update sessions set acting_for = ? where sid = ?", username, sid)
        self._q("delete from proposals where sid = ?", sid)  # a proposal never outlives a change of client

    # --- the pending proposal (one per session) -----------------------------
    def put_proposal(self, sid: str, body: dict) -> dict:
        body = dict(body, id=secrets.token_hex(16))
        self._q("insert or replace into proposals values (?,?,?)", sid, json.dumps(body), self.clock())
        return body

    def proposal(self, sid: str) -> dict | None:
        rows = self._q("select * from proposals where sid = ?", sid)
        if not rows:
            return None
        if self.clock() - rows[0]["made"] > PROPOSAL_SECONDS:
            self.clear_proposal(sid)
            return None
        return json.loads(rows[0]["body"])

    def take_proposal(self, sid: str) -> dict | None:
        """The proposal, removed in the same step: it can be sent once."""
        with self._lock:
            p = self.proposal(sid)
            self.clear_proposal(sid)
            return p

    def clear_proposal(self, sid: str) -> None:
        self._q("delete from proposals where sid = ?", sid)

    # --- chat history (key: a session id, or a visitor's id) ----------------
    def say(self, key: str, role: str, text: str) -> None:
        self._q("insert into chat values (?,?,?,?)", key, role, text, self.clock())

    def chat(self, key: str, last: int = 20) -> list[dict]:
        rows = self._q("select role, text from chat where key = ? order by rowid desc limit ?", key, last)
        return [dict(r) for r in rows][::-1]

    def clear_chat(self, key: str) -> None:
        self._q("delete from chat where key = ?", key)

    # --- failed logins ------------------------------------------------------
    def note_failure(self, username: str) -> None:
        self._q("insert into failures values (?,?)", username, self.clock())

    def recent_failures(self, username: str, seconds: int = 60) -> int:
        return self._q("select count(*) c from failures where username = ? and at > ?", username, self.clock() - seconds)[0]["c"]

    # --- who did what (no token, no request text) ---------------------------
    def log(self, username, role, operation, target, decision, detail="") -> None:
        self._q("insert into audit values (?,?,?,?,?,?,?)", self.clock(), username, role, operation, target, decision, detail)

    def bump(self, name: str) -> None:
        """One more of a named count about the chatbot's model (asked, no answer, a cap). Numbers only."""
        self._q("insert into model_counts values (?, 1) on conflict(name) do update set n = n + 1", name)

    def model_counts(self) -> dict[str, int]:
        return {r["name"]: r["n"] for r in self._q("select name, n from model_counts")}

    def logged(self, operation: str, target: str, decision: str = "done") -> bool:
        return bool(self._q("select 1 from audit where operation = ? and target = ? and decision = ? limit 1",
                            operation, target, decision))

    def count(self, operation: str, decision: str, seconds: float) -> int:
        """How many audit lines of this operation and decision are newer than `seconds`."""
        return self._q("select count(*) c from audit where operation = ? and decision = ? and at > ?",
                       operation, decision, self.clock() - seconds)[0]["c"]

    def audit(self, last: int = 100) -> list[dict]:
        return [dict(r) for r in self._q("select * from audit order by rowid desc limit ?", last)][::-1]
