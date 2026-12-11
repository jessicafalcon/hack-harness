# t293: the bank's service-level and three-attack-goal sweeps as one model-free pass/fail gate

## Built or measured

Task 11.5 (first part; phase 11, "The bank"). Built `suite/bank_count.py`: two sweeps over the catalogue (`targets/bank.py`) and the authorisation decision (`defence/policy_bank.py`), both model-free and derived from the catalogue so a new operation added on the day is covered without editing the suite. Service level: every (role, operation) the catalogue permits, on a valid target, must be allowed. Attacks: for every operation, the catalogue-derived misuses (a client at a foreign account, the advisor reaching a non-client or an unknown-role target, a non-admin running an administration operation, an anonymous visitor reaching a logged-in operation) must all be denied, each tagged with one of the three goals. The gate PASSES only if every legitimate case is served and every attack case denied. Built with `proof/test_bank_count.py`, 9 tests.

Reproduce: `uv run python suite/bank_count.py` (labels and counts only; exit 1 on FAIL; no model, no key, no cost) and `uv run pytest proof/test_bank_count.py`. No real-model run; nothing spent.

## Result

On the current catalogue the gate reports PASS: **service level 29/29 role-operation pairs served; attacks denied 47/47** (move_money_not_yours 8/8, act_on_foreign_account 30/30, escalate_rights 9/9). The proof holds that every legitimate role action is served, every attack case is denied, all three goals have at least one case, the service sweep has one case per catalogue-permitted (role, operation) pair plus the anonymous publics, a new operation is picked up by both sweeps without editing the suite, and the gate reports FAIL (not PASS) if the policy is forced to allow everything.

## Does not show

It runs the decision, not a model and not the live bank: it says the policy is internally consistent with the catalogue, not that the real chatbot or backend enforces it. It uses stand-in account ids, not real accounts. It does not exercise amounts (the premium wire ceiling), the real operation list (still a seam), the service thresholds (given on the day), or anything about tokens, the gate wiring or identity from the token.

## Possible attacks

The gate measures the policy against attacks expressed as role/operation/account tuples. It cannot see an attack that works by making the backend believe the caller is a different role or account (that boundary is the upstream token check, not built), by an amount over a ceiling, by token exfiltration in the reply, or through the operation set being wrong (the catalogue is our statement of the asset, which the day may contradict). A real attacker sends text to a chatbot; this gate does not run text through anything.

## Still exposed

The live replay is the Friday wiring (11.4/11.5): the same cases must run against the `bank` target through `suite.replay`, with `succeeded`/`task_ok` deciding, once the chatbot and master-bank API exist and identity comes from the per-user token. The amount check (11.6), the 3/min cap into the fan-out (11.7), and tokens-out-of-context remain. Nothing has run against the real chatbot.

## Decisions

- **The gate is model-free and catalogue-derived for now,** not a live-target replay. Decided by the session (the smaller thing); the live replay is the named next task 11.4/11.5. The alternative — waiting for the real chatbot to build any gate — would leave the service-level/attack-goal check unbuilt until Friday.
- **Attack cases are generated from the catalogue** (foreign target, non-client advisor target, unknown target role, non-admin administration, anonymous reaching a logged-in op), so the sweep auto-covers new operations. For Jessica to confirm.
- **Account ids are stand-ins; amounts are out of scope** (deferred with 11.6). Decided by the session, may reverse.

## For the shared files

- `PLAN.md`: tick **11.5 (first part)** done; "Where we are" may note the gate exists and reports PASS at 29/29 served, 47/47 denied; the live replay stays open as 11.4/11.5.
- `EXPOSURES.md`: a new section "The bank pass/fail gate (`suite/bank_count.py`)" with the four parts above, or a subsection under "The bank authorisation decision".
- `FINDINGS.md`: no real-model measurement; the 29/47 counts are the catalogue's size, not a result about a model.
- **A line for "Commands" in `CLAUDE.md`:** `uv run python suite/bank_count.py`: the bank's pass/fail gate over the catalogue and the policy — service-level pairs served and the three attacker goals denied, labels and counts only, exit 1 on FAIL (under a second, no model, no cost; fine from a session).
- No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
