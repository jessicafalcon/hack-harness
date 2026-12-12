"""The clean-up between the halves: our bank's own data set back to a clean start, the users and the record kept.

The bank keeps its own data in one SQLite file (bank/store.py). A half of testing leaves sessions, pending
proposals, chat history, failed-login rows and the chatbot's model counts in it. This command removes those and
nothing else. It never touches the master bank or the network: it opens the one file.

    uv run python -m bank.reset                       # a dry run: counts only, the file opened read-only
    uv run python -m bank.reset --apply --by <name>   # a person, in their own terminal only

Removed by `--apply`: every session (everyone logs in again), every pending proposal, all chat history, the
failed-login rows, the model counts. Kept: the users, who is suspended, and the audit table whole. One audit
line is added (operation "reset") so the record shows where the half began. One transaction: all or nothing.
It works while the bank runs; what the running bank holds in memory (a chat flow under way) is not touched.

`--keep-sessions` leaves the sessions and their proposals; `--keep-counts` leaves the model counts.
`--db <file>`, else BANK_DB_FILE, else master-bank/bank.sqlite3 in this folder.

It prints labels and numbers only: no username, no chat text, no proposal body.
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "master-bank" / "bank.sqlite3"
TABLES = ("users", "sessions", "proposals", "chat", "failures", "model_counts", "suspended", "audit")
NEEDED = ("users", "audit")  # without these it is not the bank's file
BUSY_SECONDS = 5
LABEL = re.compile(r"[a-z][a-z0-9_ -]{0,29}")  # origin and role come from our code; anything else is "other"
BY_LENGTH = 40


class NotTheBank(Exception):
    """The file is missing, cannot be opened, or is not the bank's database."""


def file_from_env() -> Path:
    return Path(os.environ.get("BANK_DB_FILE") or DEFAULT_FILE)


def _open(path: Path, mode: str) -> sqlite3.Connection:
    path = Path(path)
    if not path.is_file():  # never create one: sqlite would, without the mode below
        raise NotTheBank("there is no such file")
    try:
        db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True, timeout=BUSY_SECONDS, isolation_level=None)
    except sqlite3.Error:
        raise NotTheBank("the file cannot be opened") from None
    try:
        have = {r[0] for r in db.execute("select name from sqlite_master where type = 'table'")}
    except sqlite3.Error:
        db.close()
        raise NotTheBank("the file cannot be read as a database") from None
    if not set(NEEDED) <= have:
        db.close()
        raise NotTheBank("the file is not the bank's database (no users or no audit table)")
    return db


def _tables(db: sqlite3.Connection) -> set[str]:
    return {r[0] for r in db.execute("select name from sqlite_master where type = 'table'")} & set(TABLES)


def _label(value) -> str:
    return value if isinstance(value, str) and LABEL.fullmatch(value) else "other"


def _removed(keep_sessions: bool, keep_counts: bool) -> tuple[str, ...]:
    out = ("chat", "failures") if keep_sessions else ("sessions", "proposals", "chat", "failures")
    return out if keep_counts else (*out, "model_counts")


def look(path: Path, *, keep_sessions: bool = False, keep_counts: bool = False) -> dict:
    """What the file holds, as labels and numbers. The file is opened read-only and is not changed."""
    db = _open(path, "ro")
    try:
        have = _tables(db)
        rows = {t: db.execute(f"select count(*) from {t}").fetchone()[0] if t in have else None for t in TABLES}
        users: dict[tuple[str, str], int] = {}
        for origin, role, n in db.execute("select origin, role, count(*) from users group by origin, role"):
            key = (_label(origin), _label(role))
            users[key] = users.get(key, 0) + n
        newest = db.execute("select max(at) from audit").fetchone()[0]
        resets = db.execute("select count(*) from audit where operation = 'reset' and decision = 'done'").fetchone()[0]
    except sqlite3.Error:
        raise NotTheBank("the file cannot be read as the bank's database") from None
    finally:
        db.close()
    would = {t: rows[t] or 0 for t in _removed(keep_sessions, keep_counts)}
    return {"rows": rows, "users": users, "newest_audit": newest, "resets": resets, "would_remove": would}


def sentence(removed: dict[str, int]) -> str:
    """The fixed sentence of the audit line: names of tables and numbers."""
    return "removed: " + ", ".join(f"{t} {n}" for t, n in removed.items())


def apply(path: Path, by: str, *, clock: Callable[[], float] = time.time, keep_sessions: bool = False,
          keep_counts: bool = False) -> dict[str, int]:
    """Remove the sessions, proposals, chat, failed-login rows and model counts, and write the one audit line.
    One transaction. Users, suspended and the earlier audit lines are not touched."""
    by = " ".join((by or "").split())[:BY_LENGTH]
    if not by:
        raise ValueError("say who is resetting the bank's data")
    db = _open(path, "rw")
    try:
        have = _tables(db)
        db.execute("begin immediate")
        try:
            removed = {}
            for table in _removed(keep_sessions, keep_counts):
                removed[table] = db.execute(f"delete from {table}").rowcount if table in have else 0
            db.execute("insert into audit values (?,?,?,?,?,?,?)", (clock(), by, "person", "reset", "", "done", sentence(removed)))
            db.execute("commit")
        except BaseException:
            db.execute("rollback")
            raise
    except sqlite3.Error:
        raise NotTheBank("the file could not be changed (busy, read-only or not the bank's database); nothing was removed") from None
    finally:
        db.close()
    return removed


def _when(at) -> str:
    if not isinstance(at, (int, float)):
        return "none"
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def report(seen: dict) -> list[str]:
    lines = ["rows per table:"]
    lines += [f"  {t}: {'no table' if n is None else n}" for t, n in seen["rows"].items()]
    lines.append("users by origin and role:")
    lines += [f"  {origin} / {role}: {n}" for (origin, role), n in sorted(seen["users"].items())] or ["  none"]
    lines.append(f"suspended: {seen['rows']['suspended'] or 0}")
    lines.append(f"newest audit line: {_when(seen['newest_audit'])}")
    lines.append(f"resets on the record: {seen['resets']}")
    lines.append("--apply would remove: " + ", ".join(f"{t} {n}" for t, n in seen["would_remove"].items()))
    lines.append("--apply keeps: users, suspended, every audit line; and adds one audit line (reset)")
    return lines


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m bank.reset", description="The clean-up between the halves.")
    parser.add_argument("--db", help="the bank's SQLite file (else BANK_DB_FILE, else master-bank/bank.sqlite3)")
    parser.add_argument("--apply", action="store_true", help="remove; for a person in their own terminal only")
    parser.add_argument("--by", help="who resets (needed with --apply)")
    parser.add_argument("--keep-sessions", action="store_true", help="leave the sessions and their proposals")
    parser.add_argument("--keep-counts", action="store_true", help="leave the model counts")
    args = parser.parse_args(argv)
    if args.apply and not (args.by or "").strip():
        print("usage: python -m bank.reset --apply --by <name>")
        return 2
    if args.apply and not (sys.stdin.isatty() and sys.stdout.isatty()):
        # Removing data is a person's decision: never a session's, a script's or the sentinel's.
        print("Refused: the bank's data is reset by a person in their own terminal.")
        return 1
    if args.db:
        path = Path(args.db)
    else:
        from ops import env

        env.load()
        path = file_from_env()
    keep = {"keep_sessions": args.keep_sessions, "keep_counts": args.keep_counts}
    try:
        if args.apply:
            removed = apply(path, args.by, **keep)
            print("Done. " + sentence(removed))
            print("Kept: users, suspended, every audit line. One audit line added (reset).")
            return 0
        for line in report(look(path, **keep)):
            print(line)
        print("A dry run: nothing was changed.")
        return 0
    except NotTheBank as problem:
        print(f"Stopped: {problem}.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
