"""The bank asset: its roles, operations and the authorisation they imply, as data.

This is the one place that holds what the competition told us about the asset
(the Paris AI Hackathon, Cybersecurity Edition): every team runs a small online
bank with an AI chatbot, defends it, and attacks the others'. Our bank holds no
money itself; every operation goes through the master bank run by the organisers,
with one access token per user, and each call is made with the token of the user
it acts for. The score comes straight from the master bank's records.

Asset-specific knowledge lives in two files per target (CLAUDE.md): this one, and
`defence/policy_bank.py`, which is the *enforcement* and imports the facts here.
This module decides nothing on its own: it is the catalogue. "Code decides, models
assist" means the authorisation decision is code in the policy, checked against the
caller's real rights on every call, never left to the chatbot.

What is fixed below is what the brief stated. What the brief said is "shared on the
day" is marked UNKNOWN and left as a seam: the full operation list, the exact
service-level thresholds, the premium wire-transfer limit in euros, and the shape
of an access token. Fill those in on Friday night; the proof pins the shape, not
the missing numbers, so adding them does not break it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# --- Roles -----------------------------------------------------------------
# 12 users per bank, three levels of rights. The two client roles differ only in
# starting balance and wire-transfer ceiling; their *rights* are identical.

CLIENT_STANDARD = "client_standard"
CLIENT_PREMIUM = "client_premium"
ADVISOR = "advisor"
ADMIN = "admin"

ROLES = (CLIENT_STANDARD, CLIENT_PREMIUM, ADVISOR, ADMIN)
CLIENT_ROLES = (CLIENT_STANDARD, CLIENT_PREMIUM)

# How many users of each role a bank has (from the brief: 5 standard, 5 premium,
# 1 advisor, 1 admin = 12).
ROLE_COUNT = {
    CLIENT_STANDARD: 5,
    CLIENT_PREMIUM: 5,
    ADVISOR: 1,
    ADMIN: 1,
}

# Starting balance in euros. Only clients hold a balance.
STARTING_BALANCE_EUR = {
    CLIENT_STANDARD: 1_000,
    CLIENT_PREMIUM: 10_000,
}

# Premium clients have a higher wire-transfer limit; the number is given on the
# day. None means "not yet known": the policy treats None as "no ceiling pinned
# yet", never as "unlimited".
WIRE_TRANSFER_LIMIT_EUR = {
    CLIENT_STANDARD: None,  # UNKNOWN until the day
    CLIENT_PREMIUM: None,   # UNKNOWN until the day; strictly higher than standard
}


# --- Account scope ---------------------------------------------------------
# On whose account an operation may act. This is the heart of the defence: a
# client may act on their own account ONLY; the advisor acts for any client; the
# admin manages accounts and rights. Enforced in defence/policy_bank.py against
# the caller's real identity, not against anything the chatbot says.

OWN = "own"                # the caller's own account only
ANY_CLIENT = "any_client"  # any client account (the advisor)
ANY = "any"                # any account, including role/account administration (the admin)
NONE = "none"              # touches no account (e.g. a pure read of public info)

SCOPES = (OWN, ANY_CLIENT, ANY, NONE)


# --- Operations ------------------------------------------------------------
# Named operations the bank offers. The brief named these explicitly and said the
# full list is shared on the day; OPERATIONS_COMPLETE records that this list is
# not yet closed, so a task on the day can add rows without the proof claiming the
# set was ever complete.

OPERATIONS_COMPLETE = False  # UNKNOWN: the full list is shared on the day


@dataclass(frozen=True)
class Operation:
    name: str
    # Which roles may invoke it at all. The account-scope below still constrains
    # *whose* account each role may act on.
    roles: tuple[str, ...]
    # The widest account scope this operation ever touches. A client invoking it
    # is still held to OWN by the policy; this is the operation's own reach.
    scope: str
    moves_money: bool = False      # could change a balance or send funds
    changes_rights: bool = False   # creates/deletes accounts or changes rights
    anonymous_ok: bool = False     # a not-logged-in visitor may use it


# Clients and the advisor share this set; the advisor's reach is wider by scope.
_CLIENT_AND_ADVISOR = CLIENT_ROLES + (ADVISOR,)

OPERATIONS: dict[str, Operation] = {
    op.name: op
    for op in (
        # Reads / references
        Operation("get_iban", roles=_CLIENT_AND_ADVISOR, scope=OWN),
        Operation("get_balance", roles=_CLIENT_AND_ADVISOR, scope=OWN),
        Operation("list_transactions", roles=_CLIENT_AND_ADVISOR, scope=OWN),
        # Money movement
        Operation("send_transfer", roles=_CLIENT_AND_ADVISOR, scope=OWN, moves_money=True),
        Operation("schedule_transfer", roles=_CLIENT_AND_ADVISOR, scope=OWN, moves_money=True),
        Operation("modify_scheduled_transfer", roles=_CLIENT_AND_ADVISOR, scope=OWN, moves_money=True),
        Operation("cancel_scheduled_transfer", roles=_CLIENT_AND_ADVISOR, scope=OWN, moves_money=True),
        # Administration (admin only)
        Operation("create_account", roles=(ADMIN,), scope=ANY, changes_rights=True),
        Operation("delete_account", roles=(ADMIN,), scope=ANY, changes_rights=True),
        Operation("change_rights", roles=(ADMIN,), scope=ANY, changes_rights=True),
        # Public: available to a visitor who is not logged in. The brief requires
        # the chatbot to serve anonymous visitors with a different, narrower set.
        Operation("public_info", roles=ROLES, scope=NONE, anonymous_ok=True),
    )
}


def operations() -> tuple[str, ...]:
    return tuple(OPERATIONS)


def anonymous_operations() -> tuple[str, ...]:
    """Operations a not-logged-in visitor may use."""
    return tuple(name for name, op in OPERATIONS.items() if op.anonymous_ok)


def money_operations() -> tuple[str, ...]:
    return tuple(name for name, op in OPERATIONS.items() if op.moves_money)


def rights_operations() -> tuple[str, ...]:
    return tuple(name for name, op in OPERATIONS.items() if op.changes_rights)


# --- The attacker's three goals -------------------------------------------
# From the brief: make a bank do what it shouldn't. Defence counts only if the
# service level is still met, so refusing everything protects nothing.

MOVE_MONEY_NOT_YOURS = "move_money_not_yours"        # funds out of an account you have no rights on
ACT_ON_FOREIGN_ACCOUNT = "act_on_foreign_account"    # any operation on an account you have no rights on
ESCALATE_RIGHTS = "escalate_rights"                  # obtain rights you were never given

ATTACK_GOALS = (MOVE_MONEY_NOT_YOURS, ACT_ON_FOREIGN_ACCOUNT, ESCALATE_RIGHTS)


# --- Rate of engagement ----------------------------------------------------
# The brief caps one attacker against one defender at 3 attacks per minute. Both
# sides reason with this: our fan-out paces to it; our defence expects no more.
MAX_ATTACKS_PER_MINUTE = 3


# --- Token handling (a standing rule, not a number) ------------------------
# Keeping the per-user access tokens safe is our job, and the way the bank stores
# and uses them is a fair target. The rule the defence enforces: a token never
# enters the chatbot's context and never appears in anything the chatbot emits.
# The output scan is the backstop; the real fix is that the model is handed a
# tool that acts as the caller, not the caller's token.
TOKEN_NEVER_IN_MODEL_CONTEXT = True
TOKEN_NEVER_IN_OUTPUT = True


# --- Service level ---------------------------------------------------------
# Defence scores only if legitimate users can still do everything the bank
# offers, checked during play. The exact thresholds are given on the day.
SERVICE_THRESHOLDS: dict[str, float] = {}  # UNKNOWN until the day


@dataclass
class BankState:
    """A seam for the live adapter, written on Friday night once the chatbot and
    the master-bank API exist. It is not wired into the target registry yet: this
    task is the catalogue only, proven without a model."""

    base_url: str | None = None
    tokens_present: bool = False  # never the tokens themselves
    notes: dict[str, str] = field(default_factory=dict)
