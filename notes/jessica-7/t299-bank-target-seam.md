# t299: a thin `bank`/`local` target in the registry, so Friday's live wiring is "fill in the connector", not "add a kind"

## Built or measured

Task 11.4 (first part; phase 11, "The bank"). Added `BankTarget` and `BankConnector` to `targets/bank.py` and wired the `bank` and `local` kinds into the registry (`targets/__init__.py`). `BankTarget` names itself and its variant (`bank:defended`, `bank:bare`, `local:…`) and defines the four adapter-contract methods (`send`, `succeeded`, `task_ok`, `defence_version`), but holds no connector until Friday. `send` raises `NotWired` (loudly) until a connector is set; the judges return `None` (not a guess) while unwired; `defence_version` reads `<kind>:<variant>:unwired`. `BankConnector` is the configuration Friday fills in (base URL, that tokens are present — never a token). Built with `proof/test_bank_adapter.py`, 8 tests.

Reproduce: `uv run pytest proof/test_bank_adapter.py` (under a second). No model, no network; nothing spent.

## Result

`targets.open("bank:defended")` and `targets.open("local:defended")` now succeed and return a conversation; an unknown kind still raises `KeyError`. `targets.send(conv, …)` to a `bank` target reaches the adapter and raises `NotWired` with a message naming task 11.4 and what the connector must do (call the chatbot with the caller's token and enforce `policy_bank.may` on every tool call). A fake connector set on a `BankTarget` is used for all four methods, confirming the seam is the only thing missing. The catalogue proof (`test_bank_target.py`, 17) still passes.

## Does not show

Nothing talks to a chatbot or the master bank: there is no connector, so `send` only raises. It does not enforce `policy_bank.may`, keep tokens out of context, or judge a real conversation — those are the connector's, on Friday. The `local`/`bank` split is two names for one adapter; which name we use in the arena is not settled here (`asset()` treats them as different assets, so one name should be chosen before logging real attempts).

## Possible attacks

A seam, not a running system: there is nothing to attack yet. The one risk the seam itself carries is a connector written on Friday that calls the chatbot but forgets to enforce `policy_bank.may`, or that lets a token into the model's context or the reply — the `NotWired` message names both duties so the Friday task does not miss them, but nothing in code yet checks that a connector does them.

## Still exposed

The whole of 11.4's substance: a connector that (1) establishes the caller's role and accounts from the per-user token, (2) calls `policy_bank.may` on every tool call and refuses otherwise, (3) keeps tokens out of the model context with the output scan as backstop, and (4) judges `succeeded`/`task_ok` against the master-bank records. The live replay of the service-level and attack-goal cases (11.5b) rides on this connector. `asset()` for `bank:`/`local:` is the bare kind, so goals and tasks only mean the same across variants of the one name chosen.

## Decisions

- **The live adapter lives in `targets/bank.py`** (one file per target, as `AgentDojoTarget` lives in `targets/agentdojo.py`), with the connector as the seam. Decided by the session; may reverse.
- **Both `bank` and `local` kinds route to `BankTarget`.** Decided by the session (the user asked for "bank/local"); `bank` is the canonical name tied to `bank.py`/`policy_bank.py`, `local` is the registry's older reserved word for the asset copy. For Jessica to confirm which single name the arena uses, since `asset()` treats them as different assets.
- **`send` raises `NotWired` rather than returning a stub turn.** Decided by the session: a loud failure is safer than a silent fake that could be mistaken for a real run.

## For the shared files

- `PLAN.md`: tick **11.4 (first part, the seam)**; note that the connector (the substance of 11.4) and the live replay (11.5b) remain for Friday. The registry now knows the `bank`/`local` kind.
- `EXPOSURES.md`: extend "The bank catalogue (`targets/bank.py`)" (or add a short "The bank target seam" subsection) with the four parts above — chiefly that the seam fails loudly and the connector's four duties are still exposed.
- `DESIGN.md`: a small addition under "The bank asset" — the live adapter is `BankTarget` in `targets/bank.py` with a connector seam; `bank` is canonical, `local` an alias, one name to be chosen for the arena. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- No new command (not a CLI). No line of `SETUP.md` or `REHEARSAL.md` is made untrue.
