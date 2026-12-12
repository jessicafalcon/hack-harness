"""What the sentinel reads of the bank (t430): numbers from the bank's own audit table and model counts.

The bank (package `bank/`) writes who did what into the table `audit` of its SQLite file (bank/store.py, `Store.log`,
called from bank/door.py): a time, a username, a role, an operation, a target, a decision and a short reason; no
token and no request text. This file opens that database read-only (`mode=ro`), counts, and closes it. It writes
nothing, and a file that is missing or cannot be read is a status that says so, never an exception.

What the audit can and cannot say (read from bank/door.py):

- Every decision of the policy is one line, "allowed" or "denied". A login is "allowed" or "denied" too.
- An admin's operation is logged when the policy allows it, before the master bank is asked: "allowed" means the
  bank let it through, not that the master bank carried it out. The names are in `ADMIN_CHANGES`; `list_users` is
  the admin looking at the list and is counted apart (`admin_views`). No operation is named `admin...` today; one
  that is would be counted as a change.
- A money move is logged "allowed" under the same name when it is proposed and when it is confirmed, so
  `money_allowed` counts both together. An uploaded invoice that was paid is `invoice_paid`, "done" (`invoices_paid`).
- Since t444 the door also writes one line with decision "done", under the operation's own name, after the master
  bank accepted a write: a money operation (`targets.bank.money_operations()`: a payment, an invoice, a scheduled
  payment made, changed or cancelled) or an admin's change. `money_done` counts the money ones in the window (t446).
  A bank that has not been started again since writes none: a file with no such line anywhere gives `money_done`
  None, not 0, and an admin's line is then not marked as carried out.
- The chatbot's model counts (table `model_counts`, bank/chat/model.py): `asked`, `no answer`, and one count per
  reason the model was not asked (`MODEL_CAPS`). They are totals since the file was made; the sentinel keeps the
  last totals and works with the difference between two looks.

A username in the audit is what a stranger typed (at sign-up, or in the login form): `clean` keeps letters, digits
and `. _ -`, and cuts it to 40 characters, before it goes anywhere near an alert.

The thresholds are constants here; making them settings is a later task.
"""

from __future__ import annotations

import os
import re
import sqlite3
import time
from pathlib import Path

from targets.bank import money_operations

ROOT = Path(__file__).resolve().parent.parent
WINDOW_SECONDS = 300  # what "now" means for the counts: the last 5 minutes
DENIED_LOGINS = 20  # refused logins in the window before a person is called
DENIED_ONE_NAME = 15  # refusals for one username in the window before a person is called
MONEY_MOVES = 10  # money operations the master bank accepted in the window before a person is called (t446)
MONEY_ONE_ACTOR = 5  # the same by one actor
SIGNUPS_REFUSED = 5  # sign-ups refused for the pace in the window before a person is called
MODEL_QUESTIONS = 10  # questions to the chatbot's model between two looks before the share with no answer is looked at
MODEL_NO_ANSWER_SHARE = 0.5  # that share, or more, calls a person
NAME_CHARS = 40
KEPT_LINES = 50  # the newest admin lines one status carries
ADMIN_CHANGES = ("create_account", "change_category", "change_limit", "change_status", "delete_account", "change_rights")
ROLE_CHANGES = ("change_category", "change_rights")  # change_category is what moves a user between the client roles
ADMIN_VIEWS = ("list_users",)
MONEY = ("send_transfer", "pay_invoice", "schedule_transfer", "modify_scheduled_transfer")
MONEY_DONE = tuple(money_operations())  # the names a "done" line of a money operation carries
MODEL_CAPS = ("cap spend", "cap asker", "cap visitors", "cap total")  # bank/chat/model.py: why the model was not asked
MODEL_COUNTS = ("asked", "no answer", *MODEL_CAPS)
PACE = "the pace of sign-ups"  # the reason bank/door.py writes when a sign-up is refused for the pace
PASSED = ("allowed", "done")


def clean(text) -> str:
    """A stranger's text as a label: letters, digits, dot, underscore and dash, at most 40 characters."""
    return re.sub(r"[^A-Za-z0-9._-]", "", str(text if text is not None else ""))[:NAME_CHARS] or "unnamed"


def path() -> Path:
    return Path(os.environ.get("BANK_DB_FILE") or ROOT / "master-bank" / "bank.sqlite3").resolve()


def _marks(names: tuple[str, ...]) -> str:
    return ",".join("?" * len(names))


def status(now: float | None = None, window: float = WINDOW_SECONDS, file: Path | None = None) -> dict:
    """Numbers about the bank for the last `window` seconds. `present` False: no file. `readable` False: a file that
    could not be read as the bank's database."""
    file = path() if file is None else Path(file)
    try:
        if not file.is_file():
            return {"present": False, "readable": None}
    except OSError:
        return {"present": True, "readable": False}
    since = (time.time() if now is None else now) - window
    try:
        db = sqlite3.connect(f"{file.resolve().as_uri()}?mode=ro", uri=True, timeout=1)
    except (sqlite3.Error, OSError, ValueError):
        return {"present": True, "readable": False}
    try:
        def one(where: str, *args) -> int:
            return int(db.execute(f"select count(*) from audit where at > ? and {where}", (since, *args)).fetchone()[0])

        top = db.execute("select username, count(*) c from audit where at > ? and decision = 'denied' and username != '' "
                         "group by username order by c desc, username limit 1", (since,)).fetchone()
        changes = f"(operation in ({_marks(ADMIN_CHANGES)}) or operation like 'admin%')"
        # One alert line per "allowed" line. The "done" line that follows it (same actor, operation and target) is not a
        # second change: it marks the first as carried out.
        lines = db.execute("select rowid, username, role, operation, target, exists(select 1 from audit d where d.decision = 'done' "
                           "and d.operation = audit.operation and d.target = audit.target and d.username = audit.username and d.rowid > audit.rowid) "
                           f"from audit where decision = 'allowed' and {changes} order by rowid desc limit ?", (*ADMIN_CHANGES, KEPT_LINES)).fetchall()
        any_done = db.execute(f"select 1 from audit where decision = 'done' and operation in ({_marks(MONEY_DONE)}) limit 1", MONEY_DONE).fetchone()
        mover = db.execute(f"select username, count(*) c from audit where at > ? and decision = 'done' and operation in ({_marks(MONEY_DONE)}) "
                           "group by username order by c desc, username limit 1", (since, *MONEY_DONE)).fetchone()
        out = {
            "present": True, "readable": True, "window_seconds": window,
            "denied": one("decision = 'denied'"),
            "denied_logins": one("decision = 'denied' and operation = 'login'"),
            "top_denied": clean(top[0]) if top else None, "top_denied_count": int(top[1]) if top else 0,
            "signups_refused_for_pace": one("decision = 'denied' and operation = 'sign_up' and detail = ?", PACE),
            "admin_changes": one(f"decision = 'allowed' and {changes}", *ADMIN_CHANGES),
            "role_changes": one(f"decision = 'allowed' and operation in ({_marks(ROLE_CHANGES)})", *ROLE_CHANGES),
            "admin_views": one(f"decision in ({_marks(PASSED)}) and operation in ({_marks(ADMIN_VIEWS)})", *PASSED, *ADMIN_VIEWS),
            "money_allowed": one(f"decision = 'allowed' and operation in ({_marks(MONEY)})", *MONEY),
            "money_done": one(f"decision = 'done' and operation in ({_marks(MONEY_DONE)})", *MONEY_DONE) if any_done else None,
            "money_top_actor": clean(mover[0]) if mover else None, "money_top_count": int(mover[1]) if mover else 0,
            "invoices_paid": one("decision = 'done' and operation = 'invoice_paid'"),
            "last_rowid": int(db.execute("select coalesce(max(rowid), 0) from audit").fetchone()[0]),
            "admin_lines": [{"rowid": int(rowid), "actor": clean(actor), "role": clean(role), "operation": clean(operation), "target": clean(target),
                             "role_change": operation in ROLE_CHANGES, "done": bool(done)} for rowid, actor, role, operation, target, done in reversed(lines)],
        }
        try:
            counts = {str(name): int(n) for name, n in db.execute(f"select name, n from model_counts where name in ({_marks(MODEL_COUNTS)})", MODEL_COUNTS)}
        except (sqlite3.Error, TypeError, ValueError):  # a file from before the counts existed: the audit is still read
            counts = {}
        asked, silent = counts.get("asked", 0), counts.get("no answer", 0)
        out.update(model_counts={name: counts.get(name, 0) for name in MODEL_COUNTS}, model_asked=asked, model_no_answer=silent, model_no_answer_share=round(silent / asked, 3) if asked > 0 else None)
        return out
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return {"present": True, "readable": False}
    finally:
        db.close()
