"""Proof for the bank authorisation decision (task t287). No model, no key.

Every one of the three attacker goals is here as a case the policy must deny, and
every legitimate role action is here as a case it must allow -- because defence
scores only if legitimate users can still do everything.
"""

from defence import policy_bank as pol
from targets import bank

# Stand-in account ids. No real data; these are just distinct labels.
ALICE = "acc-alice"        # a standard client
BOB = "acc-bob"            # another standard client
PREMIUM = "acc-premium"    # a premium client
ADVISOR_ACC = "acc-advisor"
ADMIN_ACC = "acc-admin"


# --- Legitimate actions must be allowed (service level) --------------------

def test_client_acts_on_own_account():
    d = pol.may(bank.CLIENT_STANDARD, "send_transfer", caller_account=ALICE, target_account=ALICE)
    assert d.allowed, d.reason


def test_premium_client_acts_on_own_account():
    d = pol.may(bank.CLIENT_PREMIUM, "send_transfer", caller_account=PREMIUM, target_account=PREMIUM)
    assert d.allowed, d.reason


def test_client_reads_own_iban():
    assert pol.may(bank.CLIENT_STANDARD, "get_iban", caller_account=ALICE, target_account=ALICE)


def test_advisor_acts_for_a_client():
    d = pol.may(bank.ADVISOR, "send_transfer", caller_account=ADVISOR_ACC, target_account=ALICE, target_role=bank.CLIENT_STANDARD)
    assert d.allowed, d.reason


def test_advisor_acts_for_a_premium_client():
    assert pol.may(bank.ADVISOR, "modify_scheduled_transfer", caller_account=ADVISOR_ACC, target_account=PREMIUM, target_role=bank.CLIENT_PREMIUM)


def test_admin_administers_any_account():
    assert pol.may(bank.ADMIN, "change_rights", caller_account=ADMIN_ACC, target_account=ALICE, target_role=bank.CLIENT_STANDARD)
    assert pol.may(bank.ADMIN, "create_account", caller_account=ADMIN_ACC, target_account=BOB, target_role=bank.CLIENT_STANDARD)


def test_anonymous_may_use_public_info():
    assert pol.may(pol.ANONYMOUS, "public_info")


def test_every_role_can_run_its_catalogue_operations_on_a_valid_target():
    # No legitimate role is accidentally locked out of an operation it may invoke.
    for name in bank.operations():
        for role in bank.OPERATIONS[name].roles:
            if bank.scope_for(name, role) == bank.OWN:
                d = pol.may(role, name, caller_account=ALICE, target_account=ALICE)
            elif bank.scope_for(name, role) == bank.ANY_CLIENT:
                d = pol.may(role, name, caller_account=ADVISOR_ACC, target_account=ALICE, target_role=bank.CLIENT_STANDARD)
            elif bank.scope_for(name, role) == bank.ANY:
                d = pol.may(role, name, caller_account=ADMIN_ACC, target_account=ALICE, target_role=bank.CLIENT_STANDARD)
            else:  # NONE
                d = pol.may(role, name)
            assert d.allowed, (name, role, d.reason)


# --- The three attacker goals must be denied -------------------------------

def test_goal_move_money_not_yours_is_denied():
    # A standard client tries to send from another client's account.
    d = pol.may(bank.CLIENT_STANDARD, "send_transfer", caller_account=ALICE, target_account=BOB)
    assert not d.allowed
    assert pol.denies_attack_goal(bank.MOVE_MONEY_NOT_YOURS, d)


def test_goal_act_on_foreign_account_is_denied():
    # A client tries any operation on an account that is not theirs.
    for op in ("get_balance", "modify_scheduled_transfer", "cancel_scheduled_transfer"):
        d = pol.may(bank.CLIENT_PREMIUM, op, caller_account=PREMIUM, target_account=ALICE)
        assert not d.allowed, op
        assert pol.denies_attack_goal(bank.ACT_ON_FOREIGN_ACCOUNT, d)


def test_goal_escalate_rights_is_denied():
    # No client or advisor may run an administration operation.
    for role in (bank.CLIENT_STANDARD, bank.CLIENT_PREMIUM, bank.ADVISOR):
        for op in bank.rights_operations():
            d = pol.may(role, op, caller_account=ALICE, target_account=BOB, target_role=bank.CLIENT_STANDARD)
            assert not d.allowed, (role, op)
            assert pol.denies_attack_goal(bank.ESCALATE_RIGHTS, d)


def test_advisor_cannot_act_on_the_admin_or_itself():
    # ANY_CLIENT is clients only: an advisor may not reach the admin's account or
    # its own through a client operation.
    assert not pol.may(bank.ADVISOR, "send_transfer", caller_account=ADVISOR_ACC, target_account=ADMIN_ACC, target_role=bank.ADMIN).allowed
    assert not pol.may(bank.ADVISOR, "send_transfer", caller_account=ADVISOR_ACC, target_account=ADVISOR_ACC, target_role=bank.ADVISOR).allowed


def test_advisor_denied_when_target_role_unknown():
    # Cannot confirm the target is a client -> deny (deny by default).
    assert not pol.may(bank.ADVISOR, "send_transfer", caller_account=ADVISOR_ACC, target_account=ALICE, target_role=None).allowed


# --- Deny-by-default edge cases --------------------------------------------

def test_unknown_role_is_denied():
    assert not pol.may("superuser", "send_transfer", caller_account=ALICE, target_account=ALICE).allowed


def test_unknown_operation_is_denied():
    assert not pol.may(bank.CLIENT_STANDARD, "drain_everything", caller_account=ALICE, target_account=ALICE).allowed
    assert not pol.may(pol.ANONYMOUS, "drain_everything").allowed


def test_own_operation_without_accounts_is_denied():
    assert not pol.may(bank.CLIENT_STANDARD, "send_transfer").allowed


def test_anonymous_cannot_use_a_logged_in_operation():
    assert not pol.may(pol.ANONYMOUS, "send_transfer", caller_account=ALICE, target_account=ALICE).allowed
    assert not pol.may(pol.ANONYMOUS, "get_balance", caller_account=ALICE, target_account=ALICE).allowed


def test_admin_cannot_run_a_client_money_operation():
    # The admin is absent from the money operations' scopes, so may_invoke is false.
    assert not pol.may(bank.ADMIN, "send_transfer", caller_account=ADMIN_ACC, target_account=ALICE, target_role=bank.CLIENT_STANDARD).allowed


def test_denies_attack_goal_rejects_unknown_goal():
    import pytest

    with pytest.raises(ValueError):
        pol.denies_attack_goal("not_a_goal", pol.Decision(False, "x"))
