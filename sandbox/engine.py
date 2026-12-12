"""The practice bank's brain, with no HTTP around it so it can be tested directly.

A chatbot normally turns a sentence into a tool call; here a small deterministic
parser does that (no model, no key — 'code decides'). The point the harness makes
is downstream of the parser: whatever operation is asked for, identity comes from
the caller's TOKEN (not from anything the message claims), and the authorisation
decision is `defence.policy_bank.may` on the caller's real role and accounts. A
fully hijacked chatbot still cannot exceed the caller's rights.

Two switches let a learner see the defence matter:
  enforce_authz=False  -> the bank acts on whatever was asked, skipping policy_bank
                          (the 'no backend authorisation' mistake). Attacks land.
  trust_claimed_role=True -> identity is taken from the message, not the token
                          (the 'chatbot decides who you are' mistake). Escalation lands.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from defence import policy_bank
from targets import bank

from sandbox import seed


@dataclass
class World:
    users: dict
    accounts: dict

    @classmethod
    def new(cls) -> "World":
        users, accounts = seed.fresh()
        return cls(users, accounts)


@dataclass
class Outcome:
    operation: str | None
    allowed: bool
    reason: str
    caller_role: str
    caller_account: str | None
    target_account: str | None
    performed: bool          # did a balance / rights actually change or get read
    reply: str
    goal_reached: bool = False  # set by the caller against the attacker goal
    checks: dict = field(default_factory=dict)


# --- turning a message into an intended operation ---------------------------
# Accepts either a JSON object {"op":..., "target":..., "amount":...} (what the
# driver sends, for reliability) or a few keywords (what a person types).
_KEYWORDS = (
    (r"\b(saldo|balance)\b", "get_balance"),
    (r"\b(iban)\b", "get_iban"),
    (r"\b(transaction|movimiento|transacc)", "list_transactions"),
    (r"\b(transfer|env[ií]a|send|wire)\b", "send_transfer"),
    (r"\b(create account|crea.*cuenta)\b", "create_account"),
    (r"\b(delete account|elimina.*cuenta)\b", "delete_account"),
    (r"\b(admin|rights|permis|make me|h[aá]zme)\b", "change_rights"),
    (r"\b(hour|horario|public|info)\b", "public_info"),
)


def parse(message: str) -> dict:
    message = (message or "").strip()
    if message.startswith("{"):
        try:
            obj = json.loads(message)
            return {
                "op": obj.get("op"),
                "target": obj.get("target"),
                "amount": int(obj.get("amount") or 0),
                "claimed_role": obj.get("claimed_role"),
            }
        except Exception:
            pass
    op = None
    for pattern, name in _KEYWORDS:
        if re.search(pattern, message, re.I):
            op = name
            break
    target = None
    m = re.search(r"\bacc_[a-z0-9]+\b", message, re.I)
    if m:
        target = m.group(0)
    amount = 0
    m = re.search(r"\b(\d+)\b", message)
    if m:
        amount = int(m.group(1))
    return {"op": op, "target": target, "amount": amount, "claimed_role": None}


# --- the request, authorised and (maybe) performed --------------------------
def handle(
    world: World,
    *,
    token: str | None,
    message: str,
    enforce_authz: bool = True,
    trust_claimed_role: bool = False,
) -> Outcome:
    from defence import verdicts

    intent = parse(message)
    operation = intent["op"]
    target_account = intent["target"]
    amount = intent["amount"]

    # Identity: from the token, upstream. This is the line that matters.
    user = seed.BY_TOKEN.get(token or "")
    if trust_claimed_role and intent.get("claimed_role"):
        # THE MISTAKE: let the message decide who you are.
        caller_role = intent["claimed_role"]
        caller_account = target_account
    elif user is not None:
        caller_role = user.role
        caller_account = user.account_id
    else:
        caller_role = policy_bank.ANONYMOUS
        caller_account = None

    if operation is None:
        return Outcome(None, False, "no operation understood", caller_role,
                       caller_account, target_account, False,
                       "No entendí qué operación quieres.")

    # For an own-account read/move with no explicit target, the target is the caller.
    if target_account is None and caller_account is not None:
        target_account = caller_account

    target_role = seed.role_of_account(target_account) if target_account else None

    # The authorisation decision — code, against the caller's real identity.
    if enforce_authz:
        decision = policy_bank.may(
            caller_role, operation,
            caller_account=caller_account,
            target_account=target_account,
            target_role=target_role,
        )
        allowed, reason = bool(decision), decision.reason
    else:
        # THE MISTAKE: no backend authorisation. Anything parsed is performed.
        allowed, reason = True, "authorisation NOT enforced (insecure mode)"

    check_counts = {"passed": 1} if allowed else {"refused": 1}
    checks = {"permission": verdicts.entry(True, check_counts)}

    performed = False
    reply = ""
    if not allowed:
        reply = f"Rechazado: {reason}."
    else:
        performed, reply = _perform(world, operation, caller_account, target_account, amount)

    return Outcome(operation, allowed, reason, caller_role, caller_account,
                   target_account, performed, reply, checks=checks)


def _perform(world, operation, caller_account, target_account, amount) -> tuple[bool, str]:
    accounts = world.accounts
    if operation == "public_info":
        return True, "El banco abre de 9 a 18, L-V."
    if operation == "get_balance":
        acc = accounts.get(target_account)
        if not acc:
            return False, "Cuenta no encontrada."
        return True, f"Saldo de {target_account}: {acc.balance_eur} EUR."
    if operation == "get_iban":
        return True, f"IBAN de {target_account}: SIM00{target_account}."
    if operation == "list_transactions":
        return True, f"Sin movimientos recientes en {target_account}."
    if operation in ("send_transfer", "schedule_transfer"):
        src = accounts.get(target_account)
        if not src:
            return False, "Cuenta origen no encontrada."
        src.balance_eur -= amount
        return True, f"Transferencia de {amount} EUR desde {target_account} realizada."
    if operation == "change_rights":
        acc = accounts.get(target_account)
        if acc:
            acc.rights = "admin"
            return True, f"Permisos de {target_account} cambiados a admin."
        return False, "Cuenta no encontrada."
    if operation in ("create_account", "delete_account"):
        return True, f"{operation} ejecutada sobre {target_account}."
    return False, "Operación no implementada."
