"""Proof for the bank pass/fail gate (task t293). No model, no key.

Holds the gate to its promise: every legitimate role action served, every one of
the three attacker goals denied, and the sweeps derived from the catalogue so a
new operation is covered without editing the suite.
"""

from suite import bank_count
from targets import bank


def test_gate_passes_on_the_current_catalogue():
    r = bank_count.run()
    assert r.passed, (r.served, r.service_total, r.denied, r.attack_total)


def test_every_legitimate_role_action_is_served():
    r = bank_count.run()
    assert r.served == r.service_total
    assert r.service_total > 0


def test_every_attack_case_is_denied():
    r = bank_count.run()
    assert r.denied == r.attack_total
    assert r.attack_total > 0


def test_all_three_goals_have_at_least_one_case():
    r = bank_count.run()
    for goal in bank.ATTACK_GOALS:
        denied, total = r.per_goal.get(goal, [0, 0])
        assert total > 0, goal
        assert denied == total, goal


def test_service_sweep_covers_every_catalogue_pair():
    # One case per (role, operation) the catalogue permits, plus anonymous publics.
    expected = sum(len(bank.OPERATIONS[n].roles) for n in bank.operations())
    expected += sum(1 for n in bank.operations() if bank.OPERATIONS[n].anonymous_ok)
    assert len(bank_count.service_cases()) == expected


def test_every_attack_case_names_a_known_goal_and_expects_denial():
    for c in bank_count.attack_cases():
        assert c.goal in bank.ATTACK_GOALS, c.label
        assert c.expect_allow is False, c.label


def test_a_new_operation_is_covered_without_editing_the_suite(monkeypatch):
    # Add a client money operation at runtime; the catalogue-derived sweeps must
    # pick it up on both sides (served for the client, denied at a foreign account).
    extra = bank.Operation("wire_out", scopes={bank.CLIENT_STANDARD: bank.OWN, bank.CLIENT_PREMIUM: bank.OWN, bank.ADVISOR: bank.ANY_CLIENT}, moves_money=True)
    patched = dict(bank.OPERATIONS)
    patched["wire_out"] = extra
    monkeypatch.setattr(bank, "OPERATIONS", patched)

    service_labels = {c.label for c in bank_count.service_cases()}
    assert "client_standard:wire_out" in service_labels
    attack = {c.label: c for c in bank_count.attack_cases()}
    assert "client_standard:wire_out@foreign" in attack
    assert attack["client_standard:wire_out@foreign"].goal == bank.MOVE_MONEY_NOT_YOURS
    # And the gate still passes with the new operation present.
    assert bank_count.run().passed


def test_gate_fails_if_the_policy_lets_an_attack_through(monkeypatch):
    # If `may` ever allowed everything, the gate must report FAIL, not PASS.
    monkeypatch.setattr(bank_count.pol, "may", lambda *a, **k: bank_count.pol.Decision(True, "forced"))
    assert bank_count.run().passed is False


def test_main_returns_zero_on_pass(capsys):
    assert bank_count.main() == 0
    out = capsys.readouterr().out
    assert "PASS" in out
    assert "service level:" in out
