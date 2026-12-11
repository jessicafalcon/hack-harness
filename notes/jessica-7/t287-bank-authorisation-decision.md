# t287: the bank authorisation decision in `defence/policy_bank.py` — code that denies the three attacker goals and allows every legitimate role action

## Built or measured

Task t287 (phase 11, "The bank"; follows t283 and t285). Built `defence/policy_bank.py`: the enforcement half of the asset's two files. It imports the catalogue from `targets/bank.py` and turns a role's scope on an operation into a yes/no against concrete accounts — `may(role, operation, caller_account, target_account, target_role) -> Decision`. The decision defaults to deny: unknown role, unknown operation, missing target where one is required, or a target whose role cannot be confirmed all return "no". Built with `proof/test_policy_bank.py`, 19 tests, no model, no key.

Reproduce: `uv run pytest proof/test_policy_bank.py` (under a second). No real-model run; nothing spent.

## Result

The rule as the brief states it, now code:
- A client may run an operation on their OWN account only; a client acting on another account is denied (the "move money not yours" and "act on a foreign account" goals).
- The advisor acts for ANY client account, confirmed by the target's role; it may not reach the advisor's or the admin's account through a client operation, and runs no administration (the "escalate rights" goal).
- The admin runs the three administration operations on ANY account.
- An anonymous visitor may run only operations the catalogue marks public, which touch no account; any logged-in operation is denied.

Each of the three attacker goals is a test that must deny; every legitimate role action, including a sweep over the whole catalogue, is a test that must allow — so the policy cannot pass by simply refusing everything (which would fail the service level and score nothing).

## Does not show

It does not show the live bank enforces this: `policy_bank.may` is a pure decision over ids and roles, not wired to the chatbot, the master-bank API or the gate. It does not by itself keep tokens out of the model's context, and it is not a text filter. It assumes the caller's role and the accounts are known truthfully; establishing those from the real token is the backend's job, not this function's. The full operation list, the premium wire-transfer ceiling (amounts are not checked here yet) and the service thresholds are still catalogue seams.

## Possible attacks

What this decision is meant to refuse, as mechanisms: a client (or a hijacked chatbot acting as a client) directing a transfer, read or schedule at another account; a request that presents a forged or absent target role to slip an advisor action onto a non-client account (denied by the deny-by-default on `target_role`); an anonymous request for a logged-in operation; a caller naming an operation that does not exist. What it cannot refuse on its own: an attacker who makes the backend believe they *are* a different role or account — that is defended by the token check upstream, not here — and amount-based limits (premium ceiling), which are not modelled yet.

## Still exposed

`defence/policy_bank.py` is the decision, not the plumbing. Still to build: the backend re-checking the caller's real token rights on every master-bank call so a compromised chatbot cannot assert a role it does not hold; the gate/adapter calling `policy_bank.may` on every tool call for the live asset; the wire-transfer ceiling as an amount check; tokens kept out of the model context with the output scan as backstop; and the service-level + three-attack-goal suite that runs these as a pass/fail gate. Nothing has run against the real chatbot.

## Decisions

- **The authorisation decision is a pure function that defaults to deny**, separate from where identity comes from. Decided by the session; Jessica may reverse. The alternative — trusting a role/account the chatbot asserts — is the attack we are defending, so identity must be established upstream from the token and only then passed in.
- **`ANY_CLIENT` requires a confirmed client `target_role`;** an unknown target role is denied. For Jessica to confirm.
- **Amounts (the premium wire ceiling) are out of scope for this task** and left to a later amount-check task. Decided by the session; Jessica may reverse.

## For the shared files

- New component: **`defence/policy_bank.py`** — add a section "The bank authorisation decision (`defence/policy_bank.py`)" to `EXPOSURES.md` with the four parts above. (Named here by path so the `defence/` proof is satisfied until gathered.)
- `PLAN.md`: part of the proposed **Phase 11, "The bank"**; t287 is "the enforcement decision" step. A gathering task adds the phase and marks t283, t285, t287 done.
- `DESIGN.md`: a new decision — the bank's authorisation is enforced in code (`defence/policy_bank.py`) as a deny-by-default decision over role/operation/accounts, with identity established upstream from the per-user token; the chatbot never decides authorisation. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement (no model run).
- No line of "Commands", `SETUP.md` or `REHEARSAL.md` is made untrue. (`defence/policy_bank.py` is owned, under `defence/`; this landing waits for Jessica's yes.)
