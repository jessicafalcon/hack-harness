# t285: the bank catalogue's account scope made per-(role, operation), closing the advisor-reach gap t283 left

## Built or measured

Task t285 (phase 11, "The bank"; follows t283). Changed `targets/bank.py` so an operation's account scope is a mapping of role to scope, not one value per operation. A client runs `send_transfer` on their `OWN` account; the advisor runs the same operation for `ANY_CLIENT`; the admin's rights operations are `ANY`; a role absent from the mapping may not invoke the operation at all. Added `scope_for(operation, role)` (the scope or `None`) and `may_invoke(operation, role)` as the policy's single source for the authorisation fact. Updated `proof/test_bank_target.py` to assert the per-role facts; 17 tests, no model, no key.

Reproduce: `uv run pytest proof/test_bank_target.py` (under a second). No real-model run; nothing spent.

## Result

The matrix, rendered from the module: clients `own` on every client operation, advisor `any_client` on every one of them (reads and money movement alike), admin `any` on exactly `create_account`/`delete_account`/`change_rights`, and `none` for `public_info` across all roles. `scope_for` returns `None` for a role that may not invoke an operation and for an unknown operation name — never a permissive default. The proof now fails on purpose if a client's scope on any operation widens past `OWN`/`NONE`, if the advisor is ever not `ANY_CLIENT` on a client operation, if the advisor gains a rights operation, or if a non-admin gains one.

## Does not show

Still a catalogue, not a running defence: `scope_for` states intent, it does not check a real caller against a real target account. `ANY_CLIENT` is not yet constrained to exclude advisor/admin accounts — that constraint belongs to the policy (`defence/policy_bank.py`), which turns a scope into a decision against concrete accounts. The full operation list, the premium wire limit, the service thresholds and the token shape remain seams (`None`/empty). Nothing reaches a model.

## Possible attacks

The ground is unchanged from t283: foreign-account action, moving funds without rights, rights escalation, token exfiltration, an anonymous visitor steered into a logged-in operation. The catalogue is attackable only by a change that widens a role's scope or lets the advisor administer; the proof refuses those. A subtler risk this task introduces: because scope is now per-role, a new operation added on the day could omit the advisor (service-level failure) or give a client `ANY_CLIENT` by typo — the `_client_and_advisor()`/`_admin_only()` builders and the per-role tests are what guard against it.

## Still exposed

The enforcement layer is still not built: `defence/policy_bank.py` must decide `may(role, operation, caller_account, target_account)` against this scope, and the backend must re-check the caller's real token rights on every master-bank call independent of the chatbot. `ANY_CLIENT` must be pinned to client accounts only, in the policy. Tokens out of the model context (real fix) with the output scan as backstop. Nothing has run against the real chatbot or master-bank API.

## Decisions

- **Account scope is a function of (role, operation), stored as a per-role mapping on each operation.** Decided by the session; Jessica may reverse. The alternative kept in t283 (one scope per operation) could not express client `OWN` vs advisor `ANY_CLIENT` for the same operation, which understated the advisor and would have been an authorisation bug.
- **`scope_for` and `may_invoke` default to "not permitted" (`None`/`False`),** never to a permissive value. For Jessica to confirm.

## For the shared files

- `PLAN.md`: still part of the proposed **Phase 11, "The bank"**; t285 ticks the "per-role scope" step under task 2's groundwork. A gathering task adds the phase (see t283's note) and marks t283 and t285 done.
- `EXPOSURES.md`: update the "The bank catalogue (`targets/bank.py`)" section (added from t283) with the per-role scope and the two new helpers; the four parts above supersede t283's on the advisor point.
- `DESIGN.md`: extend the bank decision (from t283) with "account scope is per-(role, operation); the advisor acts for any client, enforced by the policy against concrete accounts". Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement (no model run).
- No line of "Commands", `SETUP.md` or `REHEARSAL.md` is made untrue.
