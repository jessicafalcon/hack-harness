# t432: the bank's chatbot counts what its model costs in the harness's spend guard and no longer asks the model once the cap is reached; with no cap set (as now) it only counts

## Built or measured

- **Task in `PLAN.md`:** under "Tasks the notes propose": "Count the chatbot model's spend into `ops/spend.py` and refuse to ask when the cap is reached (t357)".
- **Built, `bank/chat/model.py`:**
  - `Capped` takes a spend guard (`ops/spend.py`, `Guard`), unchanged and used through its own two calls. Before each question `guard.admit()` is asked, before the three counts of t408. Not admitted (cap reached or tripped, the file damaged with a cap set, or the guard raising) means the model is not asked and the answer is None, the same path as a full count: code answers alone. The sink is told `cap spend`, and `refused["spend"]` counts it. A question refused for spend uses up none of the three counts.
  - `AnthropicModel` says what each request cost (`on_cost`, set by `Capped` when it has a guard): from the response's usage and the harness's one price table, `targets/claude_llm.py` (`PRICES`, `cost_of`; no second table). The response's own model name is priced first (the provider's fallback may be another model), then the bank's model. A refusal or a cut-off answer is charged too.
  - No usage on a response, no price, or a timeout (we stopped waiting, the provider may have done the work): a fixed estimate, `UNKNOWN_CALL_USD` = $0.10, is recorded. Any other error (no connection, a refused key, a rate limit) records nothing.
- **Built, `bank/__main__.py`:** `spend_guard()` builds the guard from the `HARNESS_SPEND_*` settings, as `ops.spend` and the sentinel do, and hands it to `Capped`. With the model on, the settings file is now always loaded (before: only when the key was not in the shell), so that a cap written there is seen. One line at start says which file is counted in and the cap.
- **Reproduce:** `uv run pytest proof/test_bank_chat_spend.py proof/test_bank_chat_caps.py proof/test_bank_chat_model.py` (29 tests, about 3 seconds). No model, no cost, no key.
- **Read on Jessica's laptop, main checkout, 2026-12-12, before landing** (`uv run python -m ops.env`, `uv run python -m ops.spend`; `.env` not opened): `HARNESS_SPEND_CAP_USD` not set, `HARNESS_SPEND_ALARM_USD` not set, `HARNESS_SPEND_FILE` not set, `HARNESS_SPEND_UNKNOWN_TURN_USD` not set; total $0.00, since the last lift $0.00, 0 turns, not tripped, not refusing, 0 lifts. (`HARNESS_SPEND_LIMIT_USD` is 5: that is the limit of one suite run, not this cap.)

## Result

- 9 new tests pass (stand-in inner model and stand-in client, guard file under `tmp_path`): under the cap the model is asked and the cost recorded; at the cap it is not asked and the sink is told; a guard tripped by an earlier process means not asked; a damaged file with a cap, or a guard that raises, means not asked and nothing raised; with no cap everything is asked and counted, even over a damaged file; with no guard the behaviour and the sink's names are exactly t408's and no file is written; past the cap `/chat` still answers 200 by code; the adapter charges the table price, the fallback model's price, and the estimate when usage is missing or on a timeout; the guard is built from the settings.
- The 20 existing tests of the caps and the adapter pass unchanged.
- **What a restart of the bank changes, with the settings as read above:** the chatbot asks the model exactly as today. New: each request adds its cost to `state/spend.json` of the checkout the bank runs from (made at the first request), so `ops.spend`, `ops.view` and the sentinel see the bank's spend. Nothing is refused for spend, because no cap is set. The model is not turned off by the restart: the total is 0 and nothing is tripped.
- **With a cap:** put `HARNESS_SPEND_CAP_USD=<dollars>` in the settings file and restart the bank. From then the model is no longer asked once the total since the last lift reaches the cap, until a person runs `uv run python -m ops.spend lift --by <name>`; no restart is needed after a lift.

## Does not show

- No real request was made: that the SDK's response carries `usage` and `model` in the shape the stand-in has is taken from the harness's own adapter (`targets/claude_llm.py` reads the same fields), not seen on the bank.
- That the price table's Opus rates are what is billed today; they are the table's (cached 2026-11-03).
- The estimate is not a proven upper bound: a document of 20,000 characters in a script of one token per character could cost up to about $0.14; ordinary text of that length costs about $0.03 to $0.09.
- The cap is not exact (as `ops/spend.py` says): it is checked before and charged after, so the total can pass it by the requests in flight, up to the server's threads times one request.
- Nothing about the alarm: it is per process and the bank's guard is only read by the bank; the sentinel's own guard sees the total and the tripped state from the file, not the bank's sliding window.

## Possible attacks

- **Spending the cap on purpose:** once a cap is set, anyone who chats can drive the total to it (the three counts of t408 bound the speed: at most 1,500 questions in 90 minutes, about $0.01 to $0.10 each) and so turn the model off for every team until a person lifts it. The bank still answers by code; what is lost is the model's wording and its sorting of unusual messages.
- **The cap is shared:** the same file counts the harness's other real-model runs on this laptop. A run of the suite can use up the bank's cap, and the bank's chat can refuse a suite run.
- **Slow requests:** each timeout is charged the estimate, so a provider outage with a cap set moves the total by $0.10 per question without anything being billed, and can trip the cap falsely. A person lifts it.
- **Whoever can write the spend file** can trip or clear it; it lies under `state/` beside the rest.

## Still exposed

- **No cap is set on Jessica's laptop** (read 2026-12-12): after a restart the bank counts but refuses nothing for spend. The cap is one line in the settings file and a restart; the value is Jessica's.
- **The dashboard does not show `cap spend`:** `ops/dashboard.py` (`MODEL_COUNT_NAMES`) takes six known names; the new one is written to the bank's table and left out of the card. `ops.spend` shows `tripped` and `refusing`.
- **The spend file is the one of the checkout the bank runs from** (`state/spend.json` beside `ops/`), unless `HARNESS_SPEND_FILE` names one. A bank started from another folder than the main checkout counts in its own file, which `ops.spend` in the main checkout does not read.
- A spend setting that is not a number keeps the model off at start (one line on stderr says so); the bank itself runs.
- The alarm setting is not set either, so the sentinel raises nothing on fast spending; with a cap it reports the cap refusing.

## Decisions

- **The sink's name is `cap spend`,** like `cap asker`, `cap visitors`, `cap total`; the other way was `not_asked_spend`. For Jessica to confirm.
- **The spend guard is asked before the three counts,** so a question refused for spend uses up no count. For Jessica to confirm.
- **Unknown usage is charged $0.10 as a plain cost,** not through the guard's `record(None)` (which charges `HARNESS_SPEND_UNKNOWN_TURN_USD`, not set, so $0): it is therefore not counted in `unknown_turns`. For Jessica to confirm.
- **A timeout is charged the estimate; other errors nothing.** The other way was to charge nothing on any error (under-counts work the provider did) or the estimate on every error (an outage would trip a cap fast). For Jessica to confirm.
- **A spend setting that is not a number keeps the model off** (the harness's rule: never silently no cap); the other way was to ask as today. Any other failure to build the guard leaves the bank as today, without a count. For Jessica to confirm.
- **The settings file is loaded whenever the model is on,** not only when the key is missing from the shell; a value already in the shell still wins. For Jessica to confirm.
- **One shared cap and file with the rest of the harness,** no separate one for the bank: no new setting. For Jessica to confirm.

## For the shared files

- `PLAN.md`: tick "Count the chatbot model's spend into `ops/spend.py` and refuse to ask when the cap is reached (t357)" under "Tasks the notes propose". "Where we are": the bank's model requests are counted in `state/spend.json` after the next restart; no cap is set, so nothing is refused for spend until Jessica sets `HARNESS_SPEND_CAP_USD` (`notes/jessica-5/t432-bank-chat-spend-guard.md`). The proof: 9 tests more (`proof/test_bank_chat_spend.py`).
- `EXPOSURES.md`: the four parts under the bank's chatbot model section (B12; where t408 and t425 are), and a line under the spend cap's section (task 4.5) that the bank's chatbot now counts into it and shares its cap.
- `FINDINGS.md`: nothing measured against a model. "Current truths", if a gatherer adds one: the bank's chatbot spend is counted from the restart after t432; before it, it is in no total.
- `DESIGN.md`: the seven decisions above, each "for Jessica to confirm".
- `CLAUDE.md` "Commands": no new command. The line of `uv run python -m ops.spend` could add: "the total includes the bank's chatbot (since t432); a tripped cap also stops the chatbot asking its model, and `lift` starts it again without a restart".
- A task proposed: show `cap spend` on the dashboard's card; scope `ops/dashboard.py proof/test_dashboard.py notes/<session>/`.
- `SETUP.md`, `REHEARSAL.md`: no line made untrue.
