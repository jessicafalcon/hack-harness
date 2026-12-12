"""The log of who did what, read (first half of B15). The bank writes one line per decision into the table
`audit` of its SQLite file (`Store.log`, called from bank/door.py and bank/web.py): time, username, role,
operation, target, decision, detail. No token and no request body is in it. This module only reads it.

    uv run python -m bank.audit                  # the last 15 minutes and all time
    uv run python -m bank.audit --minutes 60 --last 30
    uv run python -m bank.audit --db /path/to/bank.sqlite3

The file is BANK_DB_FILE, or master-bank/bank.sqlite3 in this folder, opened read-only (URI `mode=ro`), the way
`ops.dashboard.bank_model_counts` opens it: nothing here can write to it. A file that is missing or cannot be
read gives `{"readable": False, "why": ...}`, never an exception.

What the words are worth:
- a username, a target and the path of a `response` line were typed by strangers (a sign-up, a login form, an
  address): they are cut to 40 characters, control characters are replaced, and they are data, never followed.
- every `detail` is a fixed sentence written by code (the policy's reason, or a few words in door.py, web.py
  and chat/engine.py); it is cut all the same, to 80 characters.
- a money operation "allowed" is the policy's yes, written once when a transfer is proposed and again when it
  is confirmed. The table has NO line that says money left, except `invoice_paid`/`done` for an uploaded
  invoice. So `money_allowed` is an upper bound of what was asked for, not a count of transfers sent.
"""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

from targets import bank as catalogue

CUT = 40          # characters of a username or a target that are shown
DETAIL_CUT = 80   # characters of a detail: the longest sentence the code writes is shorter
TOP = 5           # how many names a "top" list holds
DEFAULT_MINUTES = 15
MONEY = catalogue.money_operations()
RIGHTS = catalogue.rights_operations()
PACE = "the pace of sign-ups"  # the detail door.sign_up writes when it refuses for the pace
VISITOR = "(visitor)"


def db_file(db: str | os.PathLike | None = None) -> Path:
    return Path(db or os.environ.get("BANK_DB_FILE") or "master-bank/bank.sqlite3").resolve()


def clean(value, cut: int = CUT) -> str:
    """A stored word made safe to print: cut to length, anything that is not printable replaced."""
    text = "" if value is None else str(value)
    return "".join(c if c.isprintable() else "?" for c in text[:cut])


def _when(at) -> str:
    try:
        return time.strftime("%H:%M:%S", time.localtime(float(at)))
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def _in(names) -> str:
    return ",".join("?" * len(names))


def _window(db: sqlite3.Connection, since: float) -> dict:
    """The counts over the lines newer than `since` (0: all of them)."""
    def q(sql: str, *args):
        return db.execute(sql, (since, *args)).fetchall()

    def one(sql: str, *args) -> int:
        return int(q(sql, *args)[0][0] or 0)

    cut = f"substr(coalesce(username,''),1,{CUT})"
    return {
        "lines": one("select count(*) from audit where at > ?"),
        "by": [(clean(o), clean(d), int(n)) for o, d, n in q(
            "select operation, decision, count(*) n from audit where at > ? group by 1, 2 order by n desc, 1, 2")],
        "denied": one("select count(*) from audit where at > ? and decision = 'denied'"),
        "denied_logins": one("select count(*) from audit where at > ? and decision = 'denied' and operation = 'login'"),
        "denied_login_names": [(clean(u) or VISITOR, int(n)) for u, n in q(
            f"select {cut} u, count(*) n from audit where at > ? and decision = 'denied' and operation = 'login' "
            f"group by u order by n desc, u limit {TOP}")],
        "top_denied": [(clean(u) or VISITOR, clean(r), int(n)) for u, r, n in q(
            f"select {cut} u, coalesce(role,'') r, count(*) n from audit where at > ? and decision = 'denied' "
            f"group by u, r order by n desc, u limit {TOP}")],
        "signups_done": one("select count(*) from audit where at > ? and operation = 'signed_up' and decision = 'done'"),
        "signups_refused_pace": one(
            "select count(*) from audit where at > ? and operation = 'sign_up' and decision = 'denied' and detail = ?", PACE),
        "money_allowed": {clean(o): int(n) for o, n in q(
            f"select operation, count(*) n from audit where at > ? and decision = 'allowed' and operation in ({_in(MONEY)}) "
            "group by 1 order by n desc, 1", *MONEY)},
        "invoices_paid": one("select count(*) from audit where at > ? and operation = 'invoice_paid' and decision = 'done'"),
        "admin_done": [(clean(u), clean(o), clean(t), int(n)) for u, o, t, n in q(
            f"select {cut} u, operation, substr(coalesce(target,''),1,{CUT}) t, count(*) n from audit where at > ? "
            f"and decision = 'allowed' and operation in ({_in(RIGHTS)}) group by u, operation, t "
            "order by max(rowid) desc limit 20", *RIGHTS)],
    }


def _lines(db: sqlite3.Connection, n: int, where: str = "") -> list[dict]:
    rows = db.execute(
        f"select at, substr(coalesce(username,''),1,{CUT}), role, operation, substr(coalesce(target,''),1,{CUT}), "
        f"decision, substr(coalesce(detail,''),1,{DETAIL_CUT}) from audit {where} order by rowid desc limit ?", (max(0, int(n)),)).fetchall()
    return [{"at": _when(at), "username": clean(u) or VISITOR, "role": clean(r), "operation": clean(o), "target": clean(t),
             "decision": clean(d), "detail": clean(x, DETAIL_CUT)} for at, u, r, o, t, d, x in rows][::-1]


def read(db: str | os.PathLike | None = None, minutes: float = DEFAULT_MINUTES, last: int = 0, denied: int = 10,
         now: float | None = None) -> dict:
    """The audit table as counts: `recent` (the last `minutes`), `all`, the newest line's time, the last `last`
    lines and the last `denied` denied lines. Never raises and never writes."""
    file = db_file(db)
    now = time.time() if now is None else now
    try:
        if not file.is_file():
            return {"readable": False, "why": "no bank database file here"}
        con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=1)
        try:
            newest = con.execute("select max(at) from audit").fetchone()[0]
            return {
                "readable": True, "minutes": minutes,
                "newest": _when(newest) if newest is not None else None,
                "newest_age_seconds": None if newest is None else max(0, int(now - float(newest))),
                "recent": _window(con, now - 60 * float(minutes)),
                "all": _window(con, 0.0),
                "last": _lines(con, last),
                "last_denied": _lines(con, denied, "where decision = 'denied'"),
            }
        finally:
            con.close()
    except Exception as e:  # a locked, damaged or foreign file: say so, with the kind of error only
        return {"readable": False, "why": f"the bank database cannot be read ({type(e).__name__})"}


def _line(row: dict) -> str:
    return (f"  {row['at']}  {row['username']:<20} {row['role']:<16} {row['operation']:<26} "
            f"{row['target']:<20} {row['decision']:<8} {row['detail']}")


def text(result: dict) -> str:
    """The result as plain text, for a terminal."""
    if not result.get("readable"):
        return f"Bank audit: not readable. {result.get('why', '')}".rstrip()
    out = [f"Bank audit. Newest line: {result['newest'] or 'none'}"
           + (f" ({result['newest_age_seconds']} s ago)" if result["newest"] else "")]
    for title, w in ((f"Last {result['minutes']:g} minutes", result["recent"]), ("All time", result["all"])):
        out += ["", f"{title}: {w['lines']} lines, {w['denied']} denied",
                f"  denied logins: {w['denied_logins']}"
                + "".join(f"  {u} {n}" for u, n in w["denied_login_names"]),
                f"  sign-ups: {w['signups_done']} done, {w['signups_refused_pace']} refused for the pace",
                "  money operations the policy allowed (a proposal and its confirmation each write one; not money sent): "
                + (", ".join(f"{o} {n}" for o, n in w["money_allowed"].items()) or "none"),
                f"  uploaded invoices paid: {w['invoices_paid']}",
                "  most denied: " + (", ".join(f"{u} [{r or '-'}] {n}" for u, r, n in w["top_denied"]) or "nobody"),
                "  admin operations allowed: "
                + (", ".join(f"{u} {o} on {t or '-'} x{n}" for u, o, t, n in w["admin_done"]) or "none"),
                "  by operation and decision: " + (", ".join(f"{o}/{d} {n}" for o, d, n in w["by"]) or "nothing")]
    if result["last"]:
        out += ["", f"Last {len(result['last'])} lines:"] + [_line(r) for r in result["last"]]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="bank.audit", description="who did what at the bank; reads only")
    parser.add_argument("--minutes", type=float, default=DEFAULT_MINUTES, help="the recent window, in minutes")
    parser.add_argument("--db", default=None, help="the bank's SQLite file (default BANK_DB_FILE or master-bank/bank.sqlite3)")
    parser.add_argument("--last", type=int, default=0, help="also print the last N lines")
    args = parser.parse_args(argv)
    result = read(args.db, minutes=args.minutes, last=args.last)
    print(text(result))
    return 0 if result.get("readable") else 1


if __name__ == "__main__":  # pragma: no cover
    import sys

    raise SystemExit(main(sys.argv[1:]))
