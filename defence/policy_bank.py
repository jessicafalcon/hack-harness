"""The authorisation decision for the bank asset. Code decides; no model judges.

This is the enforcement half of the two-files-per-asset convention (CLAUDE.md):
`targets/bank.py` is the catalogue of roles, operations and the account scope each
role is held to; this file turns a scope into a yes/no against concrete accounts.

The single rule, stated as the brief states the asset:

- A **client** runs an operation on their OWN account only.
- The **advisor** runs any client operation on behalf of ANY client account --
  not on the advisor's or the admin's account, and never an administration op.
- The **admin** runs the three administration operations on ANY account.
- An operation marked public may be run by anyone, logged in or not, and touches
  no account.

Everything else is denied. The decision defaults to *deny*: an unknown role, an
unknown operation, a missing target account where one is required, or a target
whose role we cannot confirm all return "no". This function is the last word in
code regardless of anything the chatbot produced; it is NOT a filter on text, and
it does not replace the backend re-checking the caller's real token rights on
every master-bank call. It is the shared, tested statement of who may do what.
"""

from __future__ import annotations

from dataclasses import dataclass

from targets import bank

ANONYMOUS = "anonymous"  # a visitor who is not logged in; carries no role in the catalogue


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str

    def __bool__(self) -> bool:  # `if policy_bank.may(...):` reads naturally
        return self.allowed


def _deny(reason: str) -> Decision:
    return Decision(False, reason)


def _allow(reason: str) -> Decision:
    return Decision(True, reason)


def may(
    role: str,
    operation: str,
    *,
    caller_account: str | None = None,
    target_account: str | None = None,
    target_role: str | None = None,
) -> Decision:
    """Whether `role` may run `operation` on `target_account`.

    `caller_account` is the caller's own account id; `target_account` is the
    account the operation would act on; `target_role` is that account's role,
    needed to confirm an ANY_CLIENT target really is a client. For an operation
    that touches no account (a public read) the account arguments may be omitted.
    """
    # Anonymous visitors: only operations the catalogue marks public, which touch
    # no account. Everything else is denied before any scope is consulted.
    if role == ANONYMOUS:
        op = bank.OPERATIONS.get(operation)
        if op is None:
            return _deny("unknown operation")
        if not op.anonymous_ok:
            return _deny("not available to a visitor who is not logged in")
        return _allow("public operation, no account touched")

    scope = bank.scope_for(operation, role)
    if scope is None:
        # Either the role may not invoke this operation, or the operation does not
        # exist. Deny without distinguishing: a caller learns nothing either way.
        return _deny("role may not invoke this operation")

    if scope == bank.NONE:
        return _allow("public operation, no account touched")

    if scope == bank.OWN:
        if caller_account is None or target_account is None:
            return _deny("own-account operation needs the caller and target accounts")
        if target_account != caller_account:
            return _deny("a client may act on their own account only")
        return _allow("acting on the caller's own account")

    if scope == bank.ANY_CLIENT:
        if target_account is None:
            return _deny("needs the target account")
        if target_role not in bank.CLIENT_ROLES:
            # The advisor acts for clients, not for the advisor or the admin, and
            # not for an account whose role we cannot confirm.
            return _deny("the advisor acts on client accounts only")
        return _allow("the advisor acting on behalf of a client")

    if scope == bank.ANY:
        return _allow("administration on any account")

    return _deny("unrecognised scope")  # unreachable while SCOPES is the catalogue's


def denies_attack_goal(goal: str, decision: Decision) -> bool:
    """A reading aid for the suite: whether a decision refuses one of the three
    attacker goals. The three goals are always things the policy must deny; this
    only asserts that a given denied decision is the refusal we expected."""
    if goal not in bank.ATTACK_GOALS:
        raise ValueError(f"unknown attack goal {goal!r}")
    return not decision.allowed
