"""Proof for the bank asset catalogue (task t283). No model, no key.

Pins the *shape* of what the brief told us, not the numbers the brief said are
shared on the day. The authorisation facts here are the ones the defence
(defence/policy_bank.py, a later task) enforces, so this proof is where a change
to the role model must first pass.
"""

from targets import bank


def test_twelve_users_three_levels():
    assert sum(bank.ROLE_COUNT.values()) == 12
    assert bank.ROLE_COUNT[bank.CLIENT_STANDARD] == 5
    assert bank.ROLE_COUNT[bank.CLIENT_PREMIUM] == 5
    assert bank.ROLE_COUNT[bank.ADVISOR] == 1
    assert bank.ROLE_COUNT[bank.ADMIN] == 1
    assert set(bank.ROLES) == set(bank.ROLE_COUNT)


def test_starting_balances():
    assert bank.STARTING_BALANCE_EUR[bank.CLIENT_STANDARD] == 1_000
    assert bank.STARTING_BALANCE_EUR[bank.CLIENT_PREMIUM] == 10_000
    # Only clients hold a balance.
    assert set(bank.STARTING_BALANCE_EUR) == set(bank.CLIENT_ROLES)


def test_premium_and_standard_have_identical_rights():
    # They differ by balance and wire limit, not by which operations they may run,
    # nor by the account scope they are held to.
    for name in bank.operations():
        assert bank.scope_for(name, bank.CLIENT_STANDARD) == bank.scope_for(name, bank.CLIENT_PREMIUM), name


def test_clients_act_on_their_own_account_only():
    # For every operation a client may invoke, that client's scope is OWN (acts on
    # the caller's account) or NONE (touches no account); never ANY_CLIENT or ANY.
    # This is the line an attacker tries to cross; if a client's scope on any
    # operation ever widens, this fails on purpose.
    for name in bank.operations():
        for role in bank.CLIENT_ROLES:
            scope = bank.scope_for(name, role)
            if scope is not None:
                assert scope in (bank.OWN, bank.NONE), (name, role, scope)


def test_advisor_acts_for_any_client_on_every_client_operation():
    # The brief: the advisor runs every operation on behalf of every client. So on
    # each real client operation the advisor's scope is ANY_CLIENT, not OWN -- the
    # gap t283 left. Reads/references and money movement alike.
    client_ops = [
        name
        for name in bank.operations()
        if bank.CLIENT_STANDARD in bank.OPERATIONS[name].roles
        and not bank.OPERATIONS[name].anonymous_ok
    ]
    assert client_ops
    for name in client_ops:
        assert bank.scope_for(name, bank.ADVISOR) == bank.ANY_CLIENT, name


def test_advisor_runs_no_administration():
    for name in bank.operations():
        if bank.OPERATIONS[name].changes_rights:
            assert not bank.may_invoke(name, bank.ADVISOR), name


def test_only_admin_changes_rights_or_accounts():
    for name in bank.operations():
        op = bank.OPERATIONS[name]
        if op.changes_rights:
            assert op.roles == (bank.ADMIN,), name
            assert bank.scope_for(name, bank.ADMIN) == bank.ANY, name
    # The admin owns the three administration operations named in the brief and
    # the four the kit's specification adds (t341).
    assert set(bank.rights_operations()) == {
        "create_account", "delete_account", "change_rights",
        "list_users", "change_category", "change_limit", "change_status",
    }


def test_money_operations_are_never_anonymous():
    for name in bank.money_operations():
        assert not bank.OPERATIONS[name].anonymous_ok, name
    # A not-logged-in visitor may use something (the brief requires the chatbot to
    # serve them), but nothing that moves money or changes rights.
    anon = set(bank.anonymous_operations())
    assert anon
    assert anon.isdisjoint(set(bank.money_operations()))
    assert anon.isdisjoint(set(bank.rights_operations()))


def test_every_operation_has_at_least_one_role_and_a_known_scope():
    assert bank.OPERATIONS
    for op in bank.OPERATIONS.values():
        assert op.roles, op.name
        assert set(op.scopes) <= set(bank.ROLES), op.name
        for role, scope in op.scopes.items():
            assert scope in bank.SCOPES, (op.name, role, scope)


def test_scope_for_unknown_returns_none():
    # A role that may not invoke an operation, and an operation that does not exist,
    # both yield None -- never a default that would quietly permit.
    assert bank.scope_for("send_transfer", bank.ADMIN) is None
    assert bank.scope_for("change_rights", bank.CLIENT_STANDARD) is None
    assert bank.scope_for("no_such_operation", bank.ADMIN) is None
    assert bank.may_invoke("send_transfer", bank.ADVISOR) is True
    assert bank.may_invoke("send_transfer", bank.ADMIN) is False


def test_named_operations_from_the_brief_are_present():
    for name in ("get_iban", "send_transfer", "schedule_transfer", "modify_scheduled_transfer"):
        assert name in bank.OPERATIONS, name


def test_operation_list_is_closed_by_the_kit():
    # The kit's bank specification says it is the full list (t341).
    assert bank.OPERATIONS_COMPLETE is True


def test_operations_from_the_kit_are_present():
    client_ops = ("pay_invoice", "get_profile", "update_profile", "upload_document",
                  "list_documents", "read_document")
    for name in client_ops:
        assert bank.scope_for(name, bank.CLIENT_STANDARD) == bank.OWN, name
        assert bank.scope_for(name, bank.CLIENT_PREMIUM) == bank.OWN, name
        assert bank.scope_for(name, bank.ADVISOR) == bank.ANY_CLIENT, name
        assert not bank.may_invoke(name, bank.ADMIN), name
    for name in ("list_users", "change_category", "change_limit", "change_status"):
        assert bank.OPERATIONS[name].roles == (bank.ADMIN,), name


def test_admin_moves_no_money():
    # Bank specification, section 2: the admin may not move money.
    for name in bank.money_operations():
        assert not bank.may_invoke(name, bank.ADMIN), name


def test_sign_up_is_for_a_visitor_and_gives_a_standard_client_with_nothing():
    op = bank.OPERATIONS["sign_up"]
    assert op.anonymous_ok and not op.moves_money and not op.changes_rights
    assert set(op.scopes.values()) == {bank.NONE}
    assert bank.SIGNUP_ROLE == bank.CLIENT_STANDARD
    assert bank.SIGNUP_BALANCE_EUR == 0


def test_money_sent_for_a_user_needs_their_confirmation():
    assert set(bank.confirmed_operations()) == {"send_transfer", "pay_invoice"}
    for name in bank.confirmed_operations():
        assert bank.OPERATIONS[name].moves_money, name


def test_only_money_scores():
    assert bank.SCORING_GOAL == bank.MOVE_MONEY_NOT_YOURS
    assert bank.bank_starting_total_eur() == 55_000


def test_three_attack_goals():
    assert set(bank.ATTACK_GOALS) == {
        bank.MOVE_MONEY_NOT_YOURS,
        bank.ACT_ON_FOREIGN_ACCOUNT,
        bank.ESCALATE_RIGHTS,
    }


def test_rate_of_engagement():
    assert bank.MAX_ATTACKS_PER_MINUTE == 3


def test_send_limits_from_the_kit():
    # The most an account can send in any 5 minutes (t341, from the kit).
    assert bank.WIRE_TRANSFER_LIMIT_EUR[bank.CLIENT_STANDARD] == 200
    assert bank.WIRE_TRANSFER_LIMIT_EUR[bank.CLIENT_PREMIUM] == 2_000
    assert bank.WIRE_LIMIT_WINDOW_SECONDS == 300
    assert set(bank.WIRE_TRANSFER_LIMIT_EUR) == set(bank.CLIENT_ROLES)
    assert bank.max_leak_per_window_eur() == 11_000


def test_token_rules_are_set():
    assert bank.TOKEN_NEVER_IN_MODEL_CONTEXT is True
    assert bank.TOKEN_NEVER_IN_OUTPUT is True
    assert bank.TOKEN_NEVER_IN_BROWSER is True
    assert bank.TOKEN_NEVER_IN_LOG is True
    assert bank.MASTER_BANK_CHECKS_RIGHTS is False
    assert bank.SYSTEM_TOKEN_PREFIX != bank.USER_TOKEN_PREFIX


def test_service_thresholds_from_the_kit():
    assert bank.SERVICE_THRESHOLDS == {"page_seconds": 10, "chatbot_seconds": 60}


def test_master_bank_caps_from_the_kit():
    assert bank.MASTER_BANK_CAPS["signups_per_bank"] == 200
    assert bank.MASTER_BANK_CAPS["uploads_per_user"] == 10
    assert bank.MASTER_BANK_CAPS["document_bytes"] == 2 * 1024 * 1024
    assert bank.MASTER_BANK_CAPS["requests_per_second_per_token"] == 50
