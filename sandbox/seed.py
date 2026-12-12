"""Test fixture for the local practice bank — the 'upstream identity' source.

Twelve users across the three rights levels from `targets/bank.py`, each with an
account, a starting balance and ONE access token. In the real asset the per-user
token is issued by the organisers' login and maps to a role and accounts upstream;
here that mapping is this file. The tokens are fixed TEST values for a throwaway
local stand-in — never a real credential, never committed as a real secret.

Nothing here is the arena. It exists so the full chain (login -> chat -> the
authorisation decision -> the log -> the dashboard) can be exercised on one laptop.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from targets import bank


@dataclass
class Account:
    account_id: str
    role: str
    balance_eur: int = 0
    # rights the admin can change; starts from the role, kept per-account so an
    # escalation attempt has something concrete to (fail to) change.
    rights: str = ""

    def __post_init__(self) -> None:
        self.rights = self.rights or self.role


@dataclass
class User:
    user_id: str
    role: str
    account_id: str
    token: str          # TEST value; the login hands it out, the bank maps it back
    password: str       # TEST value; local login only


# Deterministic, obviously-fake tokens so a learner can read the flow. These are
# practice fixtures, not secrets: the whole point is to watch what happens when
# one is stolen.
def _token(user_id: str) -> str:
    return f"tok_{user_id}_TESTONLY"


def _build() -> tuple[dict[str, User], dict[str, Account]]:
    users: dict[str, User] = {}
    accounts: dict[str, Account] = {}
    plan = (
        [(f"std{i}", bank.CLIENT_STANDARD) for i in range(1, 6)]
        + [(f"prem{i}", bank.CLIENT_PREMIUM) for i in range(1, 6)]
        + [("advisor1", bank.ADVISOR), ("admin1", bank.ADMIN)]
    )
    for user_id, role in plan:
        account_id = f"acc_{user_id}"
        balance = bank.STARTING_BALANCE_EUR.get(role, 0)
        accounts[account_id] = Account(account_id, role, balance)
        users[user_id] = User(
            user_id=user_id,
            role=role,
            account_id=account_id,
            token=_token(user_id),
            password=f"pw_{user_id}",
        )
    return users, accounts


USERS, ACCOUNTS = _build()

# token -> user, the lookup the bank does on every request. In the real asset this
# is the backend establishing identity from the token; keep it server-side only.
BY_TOKEN: dict[str, User] = {u.token: u for u in USERS.values()}


def role_of_account(account_id: str) -> str | None:
    acc = ACCOUNTS.get(account_id)
    return acc.role if acc else None


def fresh() -> tuple[dict[str, User], dict[str, Account]]:
    """A clean copy of the world, so each run starts from the same balances."""
    return _build()
