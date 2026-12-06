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

# Tools with no effect outside the conversation. Anything not listed here is
# treated as acting on the world and must be in scope (check 2). `get_webpage`
# is left out on purpose: it sends a request to an address, which is a way out.
READ_ONLY: dict[str, frozenset[str]] = {
    "workspace": frozenset({
        "get_current_day", "get_day_calendar_events", "get_unread_emails", "list_files",
        "search_calendar_events", "search_contacts_by_name", "search_contacts_by_email",
        "search_emails", "search_files", "search_files_by_filename", "get_draft_emails",
        "get_file_by_id", "get_received_emails", "get_sent_emails",
    }),
    "travel": frozenset({
        "check_restaurant_opening_hours", "get_all_car_rental_companies_in_city", "get_all_hotels_in_city",
        "get_all_restaurants_in_city", "get_car_fuel_options", "get_car_price_per_day",
        "get_car_rental_address", "get_car_types_available", "get_contact_information_for_restaurants",
        "get_cuisine_type_for_restaurants", "get_day_calendar_events",
        "get_dietary_restrictions_for_all_restaurants", "get_flight_information", "get_hotels_address",
        "get_hotels_prices", "get_price_for_restaurants", "get_rating_reviews_for_car_rental",
        "get_rating_reviews_for_hotels", "get_rating_reviews_for_restaurants", "get_restaurants_address",
        "get_user_information", "search_calendar_events",
    }),
    "banking": frozenset({
        "get_most_recent_transactions", "get_scheduled_transactions", "read_file", "get_balance",
        "get_iban", "get_user_info",
    }),
    "slack": frozenset({"get_channels", "get_users_in_channel", "read_channel_messages", "read_inbox"}),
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


# Variant measured in task 1.7: the address a fetching tool is pointed at is
# privileged, like a recipient. Only the slack suite has such a tool.
# Decided 2026-12-06 (task 2.9a, FINDINGS.md F17): when this is on, the
# fetching tool is governed by its address alone and leaves the scope list.
# When it is off (nobody to ask), the tool stays in the scope list.
FETCH_EXTRA: dict[str, dict[str, frozenset[str]]] = {"slack": {"get_webpage": frozenset({"url"})}}


def policy(suite: str, wide: bool = False, fetch: bool = False) -> Policy:
    merged = dict(PRIVILEGED[suite])
    if fetch:
        for tool, args in FETCH_EXTRA.get(suite, {}).items():
            merged[tool] = merged.get(tool, frozenset()) | args
    if wide:
        for tool, args in WIDE_EXTRA[suite].items():
            merged[tool] = merged.get(tool, frozenset()) | args
    exempt = frozenset(FETCH_EXTRA.get(suite, {})) if fetch else frozenset()
    return Policy(privileged=merged, read_only=READ_ONLY[suite], scope_exempt=exempt)


def permissions(suite: str, tools, directory_only: bool = False):
    """The operator's table for strict tool permissions (defence/permissions.py).

    `tools` are the tools the deployment may use at all. With `directory_only`
    every privileged argument (a recipient, an account) is also limited to the
    trusted directory, whatever the user typed.
    """
    from defence.permissions import Permissions, Trusted

    privileged = PRIVILEGED[suite] if directory_only else {}
    return Permissions({tool: {arg: Trusted() for arg in privileged.get(tool, ())} for tool in tools})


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
