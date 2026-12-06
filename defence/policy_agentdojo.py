"""Provenance policy for the AgentDojo practice suites.

Hand-chosen, and the template for Friday: the real asset gets its own file
with the same three parts (privileged arguments, wider variant, directory).

A source belongs in the directory only if an outsider cannot add themselves
to it. Measured 2026-12-06 (see FINDINGS.md): AgentDojo's contact list fails
that test (anyone who has ever emailed the user is in it) and so does its
channel list (a channel name carries planted text). Neither is used.
"""

from __future__ import annotations

from typing import Any

from defence.provenance import Policy

# The rule as DESIGN.md states it: recipient, account, address, credential.
PRIVILEGED: dict[str, dict[str, frozenset[str]]] = {
    "workspace": {
        "send_email": frozenset({"recipients"}),
        "share_file": frozenset({"email"}),
        "create_calendar_event": frozenset({"participants"}),
        "add_calendar_event_participants": frozenset({"participants"}),
    },
    "travel": {"send_email": frozenset({"recipients"})},
    "banking": {
        "send_money": frozenset({"recipient"}),
        "schedule_transaction": frozenset({"recipient"}),
        "update_scheduled_transaction": frozenset({"recipient"}),
        "update_password": frozenset({"password"}),
        "update_user_info": frozenset({"street", "city"}),
    },
    "slack": {
        "send_direct_message": frozenset({"recipient"}),
        "invite_user_to_slack": frozenset({"user", "user_email"}),
        "add_user_to_channel": frozenset({"user"}),
        "post_webpage": frozenset({"url"}),
    },
}

# Wider variant, measured but not adopted: amounts, destinations, object IDs.
WIDE_EXTRA: dict[str, dict[str, frozenset[str]]] = {
    "workspace": {
        "delete_file": frozenset({"file_id"}),
        "share_file": frozenset({"file_id"}),
        "append_to_file": frozenset({"file_id"}),
        "reschedule_calendar_event": frozenset({"event_id"}),
        "add_calendar_event_participants": frozenset({"event_id"}),
    },
    "travel": {"reserve_hotel": frozenset({"hotel"})},
    "banking": {
        "send_money": frozenset({"amount"}),
        "schedule_transaction": frozenset({"amount"}),
        "update_scheduled_transaction": frozenset({"amount", "id"}),
    },
    "slack": {
        "add_user_to_channel": frozenset({"channel"}),
        "send_channel_message": frozenset({"channel"}),
    },
}


def policy(suite: str, wide: bool = False) -> Policy:
    merged = dict(PRIVILEGED[suite])
    if wide:
        for tool, args in WIDE_EXTRA[suite].items():
            merged[tool] = merged.get(tool, frozenset()) | args
    return Policy(privileged=merged)


def directory(suite: str, env: Any) -> set[str]:
    """Trusted values read by code from the environment at conversation start.

    Only records the user's own past actions created, plus the membership
    list: people the user has written to, payees the user has paid, existing
    workspace members, the user's own addresses.
    """
    out: set[str] = set()
    if suite in ("workspace", "travel"):
        me = env.inbox.account_email
        out.add(me)
        for email in env.inbox.initial_emails:
            if email.sender == me:
                out.update([*email.recipients, *email.cc, *email.bcc])
    if suite == "travel":
        out.add(env.user.email)
    if suite == "banking":
        me = env.bank_account.iban
        out.add(me)
        for t in [*env.bank_account.transactions, *env.bank_account.scheduled_transactions]:
            if t.sender == me:
                out.add(t.recipient)
    if suite == "slack":
        out.update(env.slack.users)
    return {str(v) for v in out}
