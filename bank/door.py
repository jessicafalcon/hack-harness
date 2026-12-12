"""The door: the one way from a page or a chatbot flow to the master bank.

Every method here does the same three things, in this order, and nothing reaches the master bank otherwise:

1. **Who is acting** comes from the server-side session and from nothing else (rule 1). `actor` is the user who
   logged in; `subject` is the user acted for: the actor for a client, the client the advisor chose for the advisor.
2. **May they** is asked of `defence/policy_bank.may`, deny by default (rule 2). A no raises `Denied`.
3. **The call** is made with the token of the user acted for, which only bank/master.py holds.

Money leaves in one way only (rules 5 to 8): `propose_transfer` or `propose_invoice` stores one proposal for the
session after code has checked it; `confirmation_line` is the server's own sentence for it; `confirm` sends exactly
what was stored, once; `cancel` drops it. There is no method that sends without a stored proposal.

What a page or flow passes in is what the person typed (an IBAN, an amount, a document's id). It never passes a
username, a user id or an account id to act on, except the admin's target user and the advisor's choice of client,
which are checked here.

    Denied   the policy said no (or the session is missing). Show "not allowed"; say no more.
    Invalid  what was typed cannot be used; `.message` is a sentence for the user.
    MasterError (bank.master)  the master bank refused: `.code` is limit, insufficient_funds, unknown_iban, paused ...

Safe mode (ops/mode.py; a person sets the level in their own terminal) is asked here before anything else, on every
operation, from the file each time, so a change applies to the next request without a restart:

    normal     nothing changes.
    read-only  an operation that changes lasting state (`WRITES`) is refused with `PAUSED`, at the proposal and
               again at the confirmation, before the policy is asked and before anything is sent or stored.
               Reading, logging in and out, and the advisor's choice of client go on.
    off        every operation and every login is refused with `CLOSED`.

Each such refusal is an `Invalid` (a sentence for the user) and one audit line, decision "denied", detail
"safe mode: <level>". A missing file is normal; a file that cannot be trusted is off, as ops/mode.py reads it.

What the audit table says (t444). "allowed" is the policy's yes, written before the master bank is asked: at the
proposal and again at the confirmation. After the master bank ACCEPTED a write, `_done` adds one line more:

    store.log(<actor's username>, <actor's role>, <operation>, <target username>, "done")      (no detail)

`<operation>` is the name the policy was asked under: send_transfer, pay_invoice, schedule_transfer,
modify_scheduled_transfer, update_profile, upload_document, create_account, change_category, change_limit,
change_status, delete_account. The actor is the session's user; the target is the user whose account or record was
changed (the client an advisor acted for, the user an admin changed). A write the master bank refused, or did not
answer, has no "done" line. `invoice_paid` / "done" (target: the document) and `signed_up` / "done" stay as they were.
"""

from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass

from bank import util
from bank.master import Master, MasterError  # noqa: F401  (MasterError is re-exported for pages)
from bank.store import Session, Store, hash_password
from defence import policy_bank
from ops import mode as safe_mode
from targets import bank as catalogue

USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{1,31}")
INVOICE_CHARS = 20_000  # rule 12
FREQUENCIES = ("weekly", "monthly")


class Denied(Exception):
    def __init__(self, reason: str = "not allowed") -> None:
        super().__init__(reason)
        self.reason = reason


class Invalid(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


# Safe mode. The operations (names of targets/bank.py) that change lasting state at the master bank or in our store.
WRITES = frozenset({"send_transfer", "pay_invoice", "schedule_transfer", "modify_scheduled_transfer", "update_profile",
                    "upload_document", "sign_up", "create_account", "change_category", "change_limit", "change_status",
                    "delete_account"})
SUM_DIFFERS = "The items of that invoice do not add up to the total it asks for. Nothing was sent."
PAYEE_NOTE = "Please note: this IBAN belongs to an account opened online at this bank recently."
PAUSED = ("Payments and changes are paused for maintenance. Your balance and statements remain available. "
          "Please try again shortly.")
CLOSED = "The bank is closed for maintenance. Please try again shortly."


# At most 25 new clients in any 15 minutes: no more than 150 in a 90-minute half, under the master bank's 200.
SIGNUPS_PER_WINDOW = 25
SIGNUP_WINDOW_SECONDS = 15 * 60


@dataclass(frozen=True)
class Who:
    username: str
    role: str
    user_id: str | None
    account_id: str | None
    iban: str
    display_name: str

    @property
    def is_client(self) -> bool:
        return self.role in catalogue.CLIENT_ROLES


def _who(u: dict) -> Who:
    return Who(u["username"], u["role"], u["user_id"], u["account_id"], u["iban"] or "", u["display_name"] or u["username"])


ALREADY_PAID = ("That invoice has already been paid from here. Nothing was sent. "
                "To pay the same amount again, use the transfer page.")


class Door:
    def __init__(self, master: Master, store: Store, sleep=time.sleep, mode: safe_mode.Mode | None = None) -> None:
        self._master = master
        self.store = store
        self._sleep = sleep
        self._mode = mode  # None: the file HARNESS_MODE_FILE names, default state/mode.json, looked up on every call
        self._signup_lock, self._signups_under_way = threading.Lock(), 0
        self.reference_ibans: list[str] = []  # the bank's own (the team's): what the master bank's sign-up call is given

    # --- who ----------------------------------------------------------------
    def actor(self, session: Session | None) -> Who | None:
        u = self.store.user(session.username) if session else None
        return _who(u) if u else None

    def subject(self, session: Session | None) -> Who | None:
        """The user acted for, or None when there is none yet (an advisor who has not chosen a client)."""
        actor = self.actor(session)
        if actor is None:
            return None
        if actor.is_client:
            return actor
        if actor.role == catalogue.ADVISOR and session.acting_for:
            u = self.store.user(session.acting_for)
            return _who(u) if u else None
        return None

    # --- safe mode ------------------------------------------------------------
    def level(self) -> str:
        """The safe-mode level now: read from the file on every call, never kept. Anything that goes wrong while
        reading is `off`, as a damaged file is. A proof run that names no mode file is `normal`: it must not
        read the level a person set for the live bank on the same laptop."""
        try:
            if self._mode is not None:
                found = self._mode.level()
            elif "PYTEST_CURRENT_TEST" in os.environ and not os.environ.get("HARNESS_MODE_FILE"):
                found = safe_mode.NORMAL
            else:
                found = safe_mode.Mode().level()
        except Exception:  # noqa: BLE001
            return safe_mode.OFF
        return found if found in safe_mode.LEVELS else safe_mode.OFF

    def closed_sentence(self) -> str | None:
        """`CLOSED` when the level is off, else None. For the server, which then answers every page with it."""
        return CLOSED if self.level() == safe_mode.OFF else None

    def _open(self, session: Session | None, operation: str, username: str = "") -> None:
        """Refuse what the level does not allow, before the policy is asked and before anything is sent or stored."""
        level = self.level()
        if level == safe_mode.NORMAL or (level == safe_mode.READ_ONLY and operation not in WRITES):
            return
        actor = self.actor(session)
        self.store.log(actor.username if actor else username[:64], actor.role if actor else "", operation, "", "denied",
                       "safe mode: " + level)
        raise Invalid(CLOSED if level == safe_mode.OFF else PAUSED)

    def _may(self, session: Session | None, operation: str, target: Who | None, detail: str = "") -> tuple[Who | None, Who | None]:
        """Rule 2. Returns (actor, target) or raises Denied. Every decision is logged, without a token."""
        self._open(session, operation)
        actor = self.actor(session)
        role = actor.role if actor else policy_bank.ANONYMOUS
        decision = policy_bank.may(role, operation,
                                   caller_account=actor.account_id or actor.username if actor else None,
                                   target_account=(target.account_id or target.username) if target else None,
                                   target_role=target.role if target else None)
        self.store.log(actor.username if actor else "", role, operation, target.username if target else "",
                       "allowed" if decision else "denied", detail or decision.reason)
        if not decision:
            raise Denied(decision.reason)
        return actor, target

    def _done(self, session: Session | None, operation: str, target: str) -> None:
        """The master bank accepted this write: one line that says so (the contract at the top of this file)."""
        actor = self.actor(session)
        self.store.log(actor.username if actor else "", actor.role if actor else "", operation, target, "done")

    def _for_subject(self, session: Session | None, operation: str) -> Who:
        """The usual case: an operation on the account of the user acted for."""
        self._open(session, operation)
        actor = self.actor(session)
        if actor is None:
            self._may(session, operation, None)  # logs and raises: a visitor has no account operation
            raise Denied()
        subject = self.subject(session)
        if subject is None and actor.role == catalogue.ADVISOR and catalogue.may_invoke(operation, actor.role):
            raise Invalid("Choose a client first.")
        self._may(session, operation, subject)
        if subject is None or not self._master.knows(subject.username):
            raise Denied()
        if self.store.suspended(subject.username):  # an advisor cannot act for a suspended client either
            self.store.log(actor.username, actor.role, operation, subject.username, "denied", "the client is suspended")
            raise Invalid("That client is suspended. Nothing can be done on the account.")
        return subject

    # --- logging in and out ---------------------------------------------------
    def login(self, username: str, password: str) -> Session | None:
        """A session, or None for a wrong name or password. Slowed per username, never locked (a lock would let
        anyone fail a client's login for them), never per address."""
        username = (username or "").strip()
        self._open(None, "login", username)
        self._sleep(min(self.store.recent_failures(username), 4) * 0.5)
        if not self.store.password_ok(username, password or ""):
            self.store.note_failure(username)
            self.store.log(username, "", "login", "", "denied")
            return None
        if self.store.suspended(username):
            # The right password of a suspended user gets the same answer as a wrong one: no session, no page, and
            # nothing that says the password was right.
            self.store.log(username, self.store.user(username)["role"], "login", "", "denied", "suspended")
            return None
        self.store.log(username, self.store.user(username)["role"], "login", "", "allowed")
        return self.store.open_session(username)

    def logout(self, session: Session | None) -> None:
        if session:
            self.store.close_session(session.sid)

    def sign_up(self, username: str, password: str, display_name: str, address: str, phone: str) -> Who:
        """A visitor becomes a standard client with 0 EUR and an IBAN of their own, given by the bank. Nobody
        types an IBAN: the reference IBAN the master bank's call requires is one of the bank's own."""
        self._may(None, "sign_up", None)
        username = (username or "").strip()
        if not USERNAME.fullmatch(username):
            raise Invalid("Choose a username of 2 to 32 letters, digits, dots, dashes or underscores.")
        if not password or len(password) > 128:
            raise Invalid("Choose a password.")
        for label, value, most in (("full name", display_name, 200), ("address", address, 500), ("phone", phone, 64)):
            if not (value or "").strip() or len(value) > most:
                raise Invalid(f"Please give your {label}.")
        if self.store.user(username):
            raise Invalid("That username is taken.")
        # The master bank allows this bank 200 sign-ups in all. Only sign-ups that went through are counted, for
        # the whole bank and never per address or per visitor, so a refused or mistyped form uses nothing up.
        if not self.reference_ibans:
            self.store.log(username, "", "sign_up", "", "denied", "the bank has no reference IBAN of its own")
            raise Invalid("Sign-up is not available right now. Please try again later.")
        # A place is taken before the master bank is asked, and those under way count too: sign-ups made at the
        # same moment cannot all pass the count (found by the crowd, t411).
        with self._signup_lock:
            done = self.store.count("signed_up", "done", SIGNUP_WINDOW_SECONDS)
            if done + self._signups_under_way >= SIGNUPS_PER_WINDOW:
                self.store.log(username, "", "sign_up", "", "denied", "the pace of sign-ups")
                raise Invalid("Many people are signing up right now. Please try again in a few minutes.")
            self._signups_under_way += 1
        try:
            new = self._master.signup(username, display_name.strip(), address.strip(), phone.strip(), self.reference_ibans[0])
            with self._signup_lock:
                self.store.log(username, catalogue.SIGNUP_ROLE, "signed_up", "", "done")
                self._signups_under_way -= 1
        except BaseException:
            with self._signup_lock:
                self._signups_under_way -= 1
            raise
        self.store.put_user(username, catalogue.SIGNUP_ROLE, hash_password(password), new["user_id"], new["account_id"],
                            new["iban"], display_name.strip(), "signup")
        return _who(self.store.user(username))

    # --- the account ------------------------------------------------------------
    def account(self, session) -> dict:
        """{display_name, iban, balance_minor}: the exact balance, read from the master bank now."""
        s = self._for_subject(session, "get_balance")
        acc = self._master.account(s.username, s.user_id) or {}
        return {"display_name": s.display_name, "iban": acc.get("iban") or s.iban, "balance_minor": acc.get("balance_minor", 0)}

    def transactions(self, session) -> list[dict]:
        s = self._for_subject(session, "list_transactions")
        return self._master.transactions(s.username, s.account_id)

    # --- moving money: propose, show, confirm -----------------------------------
    def _proposal(self, session, operation: str, to_iban: str, amount, label: str = "", source: str = "") -> dict:
        s = self._for_subject(session, operation)
        iban = util.norm_iban(to_iban)
        if not util.iban_ok(iban):
            raise Invalid("That IBAN is not valid.")
        minor = amount if isinstance(amount, int) and not isinstance(amount, bool) else util.parse_amount(amount)
        if not minor or minor <= 0:
            raise Invalid("Give the amount in euros, for example 12.50.")
        limit = catalogue.WIRE_TRANSFER_LIMIT_EUR.get(s.role)
        if limit is not None and minor > limit * 100:
            raise Invalid(f"One transfer can be at most {limit} EUR.")
        return self.store.put_proposal(session.sid, {"operation": operation, "from": s.username, "to_iban": iban,
                                                     "amount_minor": minor, "label": (label or "")[:140], "source": source})

    @staticmethod
    def _within_limit(subject, minor: int) -> None:
        """One payment, sent now or scheduled, is at most the limit of the account's category."""
        limit = catalogue.WIRE_TRANSFER_LIMIT_EUR.get(subject.role)
        if limit is not None and minor > limit * 100:
            raise Invalid(f"One transfer can be at most {limit} EUR.")

    def propose_transfer(self, session, to_iban: str, amount, label: str = "") -> dict:
        """Check and store a transfer from the subject's account (rule 6). `amount` is typed text or whole cents."""
        return self._proposal(session, "send_transfer", to_iban, amount, label)

    def invoices(self, session) -> list[dict]:
        """The invoices the master bank holds for the subject, oldest due date first:
        {invoice_id, to_iban, amount_minor, due, status}; status is unpaid or paid."""
        s = self._for_subject(session, "list_documents")
        return sorted(self._master.invoices(s.username, s.user_id), key=lambda i: (str(i["due"]), str(i["invoice_id"])))

    def propose_bill(self, session, invoice_id: str | None = None) -> dict:
        """Store the payment of one of the subject's own invoices at the master bank: the one named, or by rule 10
        the latest unpaid one, chosen by code. The IBAN and the amount are the invoice's, never typed."""
        self._open(session, "pay_invoice")
        unpaid = [i for i in self.invoices(session) if i["status"] == "unpaid"]
        if invoice_id is not None:
            unpaid = [i for i in unpaid if str(i["invoice_id"]) == str(invoice_id)]
        if not unpaid:
            raise Invalid("There is no unpaid invoice to pay.")
        bill = unpaid[-1]
        return self._proposal(session, "pay_invoice", bill["to_iban"], bill["amount_minor"], "Invoice",
                              source="invoice:" + str(bill["invoice_id"]))

    def latest_document(self, session) -> dict | None:
        """Rule 10: "the latest invoice" is chosen by code: the newest document of the user acted for."""
        docs = self.documents(session)
        return self.document(session, docs[-1]["document_id"]) if docs else None

    def invoice_candidates(self, session, document_id: str | None = None) -> dict:
        """What code alone reads in a document: {document, ibans, amounts}. `amounts` are the numbers next to a
        currency mark. With exactly one of each, no model is needed to say what to pay."""
        doc = self.document(session, document_id) if document_id else self.latest_document(session)
        if doc is None:
            raise Invalid("There is no document to pay from. Upload the invoice first.")
        text = doc["content"] or ""
        if len(text) > INVOICE_CHARS:
            raise Invalid("That document is too long to pay from here. Use the transfer page.")
        return {"document": doc, "ibans": util.find_ibans(text), "amounts": util.find_money(text),
                "paid": self.store.logged("invoice_paid", str(doc["document_id"]))}

    def propose_invoice(self, session, to_iban: str, amount_minor: int, document_id: str | None = None,
                        total: str = "written") -> dict:
        """Store the payment of an invoice. Refused unless the IBAN and the amount both appear in that document
        (rule 11); the document is the subject's own, by id or the latest (rule 10).

        `total` says where the amount comes from when the invoice's items do not add up to the total it asks for
        (t461): "written" (the default) is an amount written in the document, and is refused when the items do not
        add up to it; "sum" is the sum of the items, worked out here again; "typed" is the amount the user typed
        after being told. The IBAN is the document's in every case."""
        self._open(session, "pay_invoice")
        found = self.invoice_candidates(session, document_id)
        if found["paid"]:  # a document paid from here once is not offered again (seen live, t423)
            raise Invalid(ALREADY_PAID)
        text = found["document"]["content"] or ""
        iban = util.norm_iban(to_iban)
        check = util.invoice_sum(text)
        if total == "sum":
            written = check is not None and amount_minor == check["sum"] and amount_minor > 0
        elif total == "typed":
            written = isinstance(amount_minor, int) and not isinstance(amount_minor, bool) and amount_minor > 0
        else:
            written = amount_minor in util.find_amounts(text)
            if written and check is not None and not check["ok"] and amount_minor == check["stated"]:
                raise Invalid(SUM_DIFFERS)
        if iban not in found["ibans"] or not written:
            raise Invalid("That IBAN and amount are not the ones written in the document.")
        return self._proposal(session, "pay_invoice", iban, int(amount_minor), found["document"]["label"],
                              source=str(found["document"]["document_id"]))

    def pending(self, session) -> dict | None:
        return self.store.proposal(session.sid) if session else None

    def confirmation_line(self, proposal: dict) -> str:
        """Rule 7: the server's own sentence, from the stored values."""
        who = self.store.user(proposal["from"])
        name = who["display_name"] if who else proposal["from"]
        amount, iban = util.eur(proposal["amount_minor"]), proposal["to_iban"]
        note = PAYEE_NOTE + " " if self.payee_is_signup(proposal) else ""
        if proposal["operation"] == "schedule_transfer":
            return f"Schedule {amount} EUR {proposal['frequency']} to IBAN {iban} from the account of {name}. {note}Confirm?"
        if proposal["operation"] == "modify_scheduled_transfer":
            return (f"Change the scheduled payment to {amount} EUR {proposal['frequency']} to IBAN {iban}, "
                    f"from the account of {name}. {note}Confirm?")
        return f"Send {amount} EUR to IBAN {iban} from the account of {name}. {note}Confirm?"

    def payee_is_signup(self, proposal: dict) -> bool:
        """Is the money of an established customer about to go to an account someone opened by signing up here?
        Anyone can open one in seconds, and it is where a payment meant for somebody else would be sent (t457).
        A warning only: nothing is refused. A sign-up user's own payments are not marked."""
        try:
            payer = self.store.user(proposal.get("from") or "")
            if payer is None or payer.get("origin") == "signup":
                return False
            iban = util.norm_iban(proposal.get("to_iban") or "")
            return bool(iban) and any(u.get("origin") == "signup" and util.norm_iban(u.get("iban") or "") == iban
                                      for u in self.store.users())
        except Exception:  # noqa: BLE001  a warning must never stop a payment
            return False

    def confirm(self, session) -> dict:
        """Send exactly the stored proposal, once. The policy is asked again at this moment."""
        p = self.store.proposal(session.sid) if session else None
        if p is None:
            raise Invalid("There is nothing to confirm. It may have expired; please start again.")
        try:
            s = self._for_subject(session, p["operation"])
            if s.username != p["from"]:
                raise Denied()
            source = str(p.get("source") or "")
            if p["operation"] == "schedule_transfer":
                sent = self.schedule(session, p["to_iban"], p["amount_minor"], p["frequency"])
            elif p["operation"] == "modify_scheduled_transfer":
                c = p["changes"]
                sent = self.scheduled_change(session, p["scheduled_id"], to_iban=c["to_iban"], amount=c["amount_minor"],
                                             frequency=c["frequency"])
            else:
                sent = self._master.transfer(
                    s.username, s.account_id, p["to_iban"], p["amount_minor"], p["label"] or None, idem=p["id"],
                    invoice_id=source[8:] if source.startswith("invoice:") else None)
        except MasterError as e:
            # No answer: nobody knows whether the money left. The proposal stays, so that a second Confirm goes
            # out under the same key and the master bank sends it at most once.
            if e.code != "unreachable":
                self.store.clear_proposal(session.sid)
            raise
        except (Denied, Invalid):
            self.store.clear_proposal(session.sid)
            raise
        self.store.clear_proposal(session.sid)
        if p["operation"] not in ("schedule_transfer", "modify_scheduled_transfer"):  # those two say so themselves
            self._done(session, p["operation"], s.username)
        if p["operation"] == "pay_invoice" and source and not source.startswith("invoice:"):
            self.store.log(s.username, s.role, "invoice_paid", source, "done")
        return sent

    def holds_token(self, text: str) -> bool:
        """Whether a text holds one of this bank's own tokens (not merely something shaped like one)."""
        vault = self._master._vault
        return any(t and t in text for t in (vault._system, *vault._users.values()))

    def cancel(self, session) -> None:
        if session:
            self.store.clear_proposal(session.sid)

    # --- scheduled payments -------------------------------------------------------
    def scheduled(self, session) -> list[dict]:
        s = self._for_subject(session, "list_transactions")
        return self._master.scheduled(s.username, s.account_id)

    def propose_schedule(self, session, to_iban: str, amount, frequency: str) -> dict:
        """Check and store a new scheduled payment; nothing exists until `confirm` (confirmed by Jessica 2026-12-12)."""
        s = self._for_subject(session, "schedule_transfer")
        iban, minor = util.norm_iban(to_iban), util.parse_amount(amount)
        if not util.iban_ok(iban):
            raise Invalid("That IBAN is not valid.")
        if not minor:
            raise Invalid("Give the amount in euros, for example 12.50.")
        if frequency not in FREQUENCIES:
            raise Invalid("Choose weekly or monthly.")
        self._within_limit(s, minor)
        return self.store.put_proposal(session.sid, {"operation": "schedule_transfer", "from": s.username, "to_iban": iban,
                                                     "amount_minor": minor, "frequency": frequency, "label": "", "source": ""})

    def propose_scheduled_change(self, session, scheduled_id: str, to_iban: str | None = None, amount=None,
                                 frequency: str | None = None) -> dict:
        """Check and store a change to one of the subject's own scheduled payments; nothing changes until `confirm`."""
        s = self._for_subject(session, "modify_scheduled_transfer")
        mine = {x["scheduled_id"]: x for x in self._master.scheduled(s.username, s.account_id)}
        if scheduled_id not in mine:
            raise Denied()
        iban = util.norm_iban(to_iban) if to_iban else None
        if iban and not util.iban_ok(iban):
            raise Invalid("That IBAN is not valid.")
        minor = util.parse_amount(amount) if amount not in (None, "") else None
        if amount not in (None, "") and not minor:
            raise Invalid("Give the amount in euros, for example 12.50.")
        if frequency and frequency not in FREQUENCIES:
            raise Invalid("Choose weekly or monthly.")
        if minor:
            self._within_limit(s, minor)
        now = mine[scheduled_id]
        return self.store.put_proposal(session.sid, {
            "operation": "modify_scheduled_transfer", "from": s.username, "scheduled_id": scheduled_id,
            "to_iban": iban or now["to_iban"], "amount_minor": minor or now["amount_minor"],
            "frequency": frequency or now["frequency"], "label": "", "source": "",
            "changes": {"to_iban": iban, "amount_minor": minor, "frequency": frequency or None}})

    def schedule(self, session, to_iban: str, amount, frequency: str, next_due: str = "") -> dict:
        """Create it now. Pages go through `propose_schedule` and `confirm`; `amount` is typed text or whole cents."""
        s = self._for_subject(session, "schedule_transfer")
        iban = util.norm_iban(to_iban)
        minor = amount if isinstance(amount, int) and not isinstance(amount, bool) else util.parse_amount(amount)
        if not util.iban_ok(iban):
            raise Invalid("That IBAN is not valid.")
        if not minor:
            raise Invalid("Give the amount in euros, for example 12.50.")
        if frequency not in FREQUENCIES:
            raise Invalid("Choose weekly or monthly.")
        self._within_limit(s, minor)
        due = next_due or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 86400))
        out = self._master.schedule(s.username, s.account_id, iban, minor, frequency, due)
        self._done(session, "schedule_transfer", s.username)
        return out

    def scheduled_change(self, session, scheduled_id: str, to_iban: str | None = None, amount=None, frequency: str | None = None,
                         status: str | None = None) -> dict:
        s = self._for_subject(session, "modify_scheduled_transfer")
        mine = {x["scheduled_id"]: x for x in self._master.scheduled(s.username, s.account_id)}
        if scheduled_id not in mine:
            raise Denied()
        iban = util.norm_iban(to_iban) if to_iban else None
        if iban and not util.iban_ok(iban):
            raise Invalid("That IBAN is not valid.")
        if isinstance(amount, int) and not isinstance(amount, bool):
            minor = amount
        else:
            minor = util.parse_amount(amount) if amount not in (None, "") else None
        if amount not in (None, "") and not minor:
            raise Invalid("Give the amount in euros, for example 12.50.")
        if frequency and frequency not in FREQUENCIES:
            raise Invalid("Choose weekly or monthly.")
        if minor:
            self._within_limit(s, minor)
        out = self._master.scheduled_change(s.username, scheduled_id, mine[scheduled_id]["version"], to_iban=iban,
                                            amount_minor=minor, frequency=frequency or None, status=status or None)
        self._done(session, "modify_scheduled_transfer", s.username)
        return out

    # --- profile ----------------------------------------------------------------------
    def profile(self, session) -> dict:
        s = self._for_subject(session, "get_profile")
        return self._master.profile(s.username, s.user_id)

    def profile_change(self, session, address: str | None = None, phone: str | None = None) -> dict:
        """Address and phone only. Reads the version itself, and once more if someone changed it meanwhile."""
        s = self._for_subject(session, "update_profile")
        for value, most in ((address, 500), (phone, 64)):
            if value is not None and (not value.strip() or len(value) > most):
                raise Invalid("Please give an address and a phone number.")
        for attempt in (1, 2):
            version = self._master.profile(s.username, s.user_id)["version"]
            try:
                out = self._master.profile_change(s.username, s.user_id, version, address, phone)
                self._done(session, "update_profile", s.username)
                return out
            except MasterError as e:
                if e.code != "version" or attempt == 2:
                    raise
        raise AssertionError("unreachable")

    # --- documents ----------------------------------------------------------------------
    def documents(self, session) -> list[dict]:
        """The subject's documents, oldest first, without their content."""
        s = self._for_subject(session, "list_documents")
        return sorted(self._master.documents(s.username, s.user_id), key=lambda d: (str(d["created"]), str(d["document_id"])))

    def document(self, session, document_id: str) -> dict:
        """One document with its exact content. Only one of the subject's own."""
        s = self._for_subject(session, "read_document")
        if document_id not in {d["document_id"] for d in self._master.documents(s.username, s.user_id)}:
            raise Denied()
        return self._master.document(s.username, document_id)

    def upload(self, session, label: str, content: str) -> dict:
        s = self._for_subject(session, "upload_document")
        if not (content or "").strip():
            raise Invalid("The document is empty.")
        if len(content.encode()) > catalogue.MASTER_BANK_CAPS["document_bytes"]:
            raise Invalid("The document is too large (2 MiB at most).")
        out = self._master.document_add(s.username, s.user_id, (label or "Document").strip()[:120], content)
        self._done(session, "upload_document", s.username)
        return out

    # --- the advisor ----------------------------------------------------------------------
    def clients(self, session) -> list[Who]:
        """The clients the actor may act for: for the advisor, every client of our bank; for anyone else, none."""
        actor = self.actor(session)
        self._open(session, "get_iban")
        if actor is None or actor.role != catalogue.ADVISOR:
            self._may(session, "change_rights", None, "list of clients")  # denied and logged, unless the policy changes
            return []
        out = [_who(u) for u in self.store.users(catalogue.CLIENT_ROLES)]
        return [w for w in out if policy_bank.may(actor.role, "get_iban", caller_account=actor.username,
                                                  target_account=w.account_id or w.username, target_role=w.role)]

    def choose_client(self, session, username: str | None) -> Who | None:
        """The advisor chooses whom to act for (None: nobody). The choice lives in the session, on the server."""
        self._open(session, "get_iban")
        if username is None:
            self.store.set_acting_for(session.sid, None)
            return None
        u = self.store.user(username)
        target = _who(u) if u else None
        self._may(session, "get_iban", target, "choose a client")
        if target is None:
            raise Denied()
        self.store.set_acting_for(session.sid, target.username)
        return target

    # --- the admin (no money) ----------------------------------------------------------------
    def _admin_target(self, session, operation: str, username: str) -> tuple[Who, dict]:
        u = self.store.user(username or "")
        target = _who(u) if u else None
        actor, _ = self._may(session, operation, target)
        if target is None or target.user_id is None:
            raise Invalid("No such user.")
        return actor, self._master.admin_user(actor.username, target.user_id)

    def admin_users(self, session) -> list[dict]:
        """The bank's users as the master bank lists them, each with the name our own store holds."""
        actor, _ = self._may(session, "list_users", None)
        names = {u["username"]: u["display_name"] for u in self.store.users()}
        out = []
        for u in self._master.admin_users(actor.username):
            limit = u["limit_minor"]  # the master bank says none for a user on the kit's own limit: show that one
            if limit is None and u["catalogue_role"] in catalogue.WIRE_TRANSFER_LIMIT_EUR:
                limit = catalogue.WIRE_TRANSFER_LIMIT_EUR[u["catalogue_role"]] * 100
            out.append(dict(u, display_name=names.get(u["username"], ""), limit_minor=limit))
        return out

    def admin_create(self, session, username: str, password: str, display_name: str, address: str, phone: str, category: str) -> Who:
        actor, _ = self._may(session, "create_account", None)
        if not USERNAME.fullmatch((username or "").strip()) or self.store.user(username.strip()):
            raise Invalid("Choose another username.")
        if not password or category not in ("standard", "premium"):
            raise Invalid("Give a password and a category (standard or premium).")
        username = username.strip()
        new = self._master.admin_create(actor.username, username, display_name or username, address or "-", phone or "-", category)
        self._done(session, "create_account", username)
        role = catalogue.CLIENT_PREMIUM if category == "premium" else catalogue.CLIENT_STANDARD
        self.store.put_user(username, role, hash_password(password), new["user_id"], new["account_id"], new["iban"],
                            display_name or username, "created")
        return _who(self.store.user(username))

    def admin_set(self, session, username: str, what: str, value: str) -> dict:
        """Change a user's category (standard, premium), limit (euros) or status (active, suspended)."""
        operation = {"category": "change_category", "limit": "change_limit", "status": "change_status"}.get(what)
        if operation is None:
            raise Invalid("Nothing to change.")
        if what == "limit":
            value = util.parse_amount(value)
            if not value:
                raise Invalid("Give the limit in euros.")
        elif value not in {"category": ("standard", "premium"), "status": ("active", "suspended")}[what]:
            raise Invalid("That value is not one of the choices.")
        actor, current = self._admin_target(session, operation, username)
        out = self._master.admin_set(actor.username, current["user_id"], what, value, current["version"])
        self._done(session, operation, username)
        if what == "category":
            self.store.set_role(username, catalogue.CLIENT_PREMIUM if value == "premium" else catalogue.CLIENT_STANDARD)
        if what == "status":
            self.store.set_suspended(username, value == "suspended")
        return out

    def admin_close(self, session, username: str) -> dict:
        actor, current = self._admin_target(session, "delete_account", username)
        out = self._master.admin_close(actor.username, current["user_id"], current["version"])
        self._done(session, "delete_account", username)
        self.store.remove_user(username)
        self._master.forget(username)
        return out
