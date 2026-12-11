# t283: the bank asset's roles, operations and authorisation written as checkable data in `targets/bank.py`

## Built or measured

Task t283 (new work, from the asset insight Jessica received 2026-12-11; proposed as the first task of a new phase 11, "The bank"). Built `targets/bank.py`: the one place that holds what the competition brief told us about the asset — 12 users in three rights levels (5 standard, 5 premium clients, 1 advisor, 1 admin), starting balances (€1,000 / €10,000), the named operations and the account-scope each role reaches, the three attacker goals, the 3-attacks-per-minute cap, and the two standing token rules. It decides nothing; it is the catalogue the enforcement (`defence/policy_bank.py`, next task) will import. Built with `proof/test_bank_target.py`, 15 tests, no model, no key.

Reproduce: `uv run pytest proof/test_bank_target.py` (under a second). No real-model run; nothing spent.

## Result

The brief's authorisation facts are now code the proof holds:
- A client-usable operation is `OWN` or `NONE` scope — never `ANY_CLIENT` or `ANY`. The test fails on purpose if a client-usable operation ever widens.
- Standard and premium clients have identical *rights* (they differ only by balance and wire ceiling), proven operation by operation.
- The advisor reaches any client but runs no administration; only the admin creates/deletes accounts or changes rights, and exactly the three admin operations the brief named.
- No money-moving or rights-changing operation is available to an anonymous visitor, yet the anonymous set is non-empty (the chatbot must still serve visitors).
- The three attacker goals, the rate cap (3/min), and the token rules (never in the model's context, never in output) are pinned.

## Does not show

It does not show that our bank, once built tomorrow, actually enforces any of this: this is the stated intent as data, not a running defence. It does not show the exact operation set (the brief says the full list is shared on the day; `OPERATIONS_COMPLETE` is `False`), the premium wire limit in euros, the service-level thresholds, or the token's shape — all left as explicit seams. It is not wired into the target registry and reaches no model.

## Possible attacks

The attacks this catalogue describes the ground for (it does not defend against them; the policy and backend must): a hijacked chatbot asked to act on another user's account; a transfer of funds from an account the caller has no rights on; a request crafted to obtain admin or advisor rights; a prompt that tries to read or echo an access token; an anonymous visitor steered into a logged-in-only operation. The catalogue itself could be attacked only by a change that quietly widens a client operation's scope or marks a money operation anonymous — which the proof is written to refuse.

## Still exposed

The decisive layer is not here yet: the backend must re-check the caller's real token rights on every call independent of the chatbot, and `defence/policy_bank.py` must turn this catalogue into a decision. Tokens must be kept out of the model's context (the real fix) with the output scan as backstop. The full operation list, the premium wire limit, the service thresholds and the token shape are unknown until the day. Nothing has run against the real chatbot or the master-bank API, because neither exists yet.

## Decisions

- **The asset adapter convention follows CLAUDE.md:** asset knowledge in `targets/bank.py`, enforcement in `defence/policy_bank.py`. Decided by the session; Jessica may reverse. The registry (`targets/__init__.py`) already reserves a `local`/`arena` kind for Friday night; I did not wire a registry kind yet, to keep this task the catalogue only. The alternative was to register a `bank` kind now, which would couple an unbuilt live adapter into this task.
- **Client-usable operations are `OWN` or `NONE`, never wider** — the core authorisation invariant, encoded as a failing test. For Jessica to confirm.
- **Unknowns are `None`/empty seams, never guessed numbers** (wire limit, service thresholds). For Jessica to confirm.

## For the shared files

Nothing to tick in `PLAN.md` yet — this is the first task of a **proposed new Phase 11, "The bank" (the asset)**, which a gathering task should add. Suggested phase 11 tasks, in order:
1. **t283 (done here):** the bank catalogue in `targets/bank.py` with proof.
2. **`defence/policy_bank.py`:** the authorisation decision — `may(role, operation, caller_account, target_account)` — imported from the catalogue; model-free proof. Scope `defence/policy_bank.py proof/test_policy_bank.py` (waits for Jessica's yes: `defence/` is owned).
3. **Service-level suite + three-attack-goal suite** against the bank, as the defence's pass/fail gate (defence counts only if service level holds). Scope under `suite/`.
4. **Recorder in front of the live chatbot** and a `bank`/`local` registry kind, Friday night once the chatbot and master-bank API exist.
5. **Rate limit value (3/min per attacker→defender)** carried into the fan-out pacing and `ops/limits.py`.

- `DESIGN.md`: a new decision — the asset is a self-built online bank with an AI chatbot calling a master-bank API with per-user tokens; the decisive defence is backend authorisation enforced in code against the caller's real rights, not prompt-injection filtering; defence scores only if service level holds. Mark "for Jessica to confirm".
- `EXPOSURES.md`: a new section "The bank catalogue (`targets/bank.py`)" with the four parts above.
- `FINDINGS.md`: no measurement (no model run); the catalogue is structure, not a number.
- No line of "Commands", `SETUP.md` or `REHEARSAL.md` is made untrue by this task.
