# t425: the dashboard shows how often the bank's chatbot asked its model, got no answer, or did not ask because a count was full

## Built or measured

- **Task in `PLAN.md`:** the last of the six suggestions of 2026-12-12, on B12 (t357, t408) and the dashboard (`ops/dashboard.py`); phase 11.
- **Built:** `bank/chat/model.py`, `Capped`: each question asked, each one with no answer, each refusal by a count and each late message is told by name to a sink. `bank/store.py`: `bump` and `model_counts`, a table of names and numbers in the bank's database. `bank/__main__.py` joins the two. `ops/dashboard.py`: `bank_model_counts` reads that table from the bank's file opened read-only (`BANK_DB_FILE`, or `master-bank/bank.sqlite3`), and a card shows asked, no answer with its share, not asked for a full count, not asked for a late message.
- **Reproduce:** `uv run pytest proof/test_dashboard.py proof/test_bank_chat_caps.py` (about 5 seconds). No model, no cost.

## Result

- 72 tests pass in the dashboard, caps, model and app-core files; 4 are new (3 dashboard, 1 sink).
- The card takes six known names only and shows numbers; a bank that cannot be read shows "not readable" and the page still renders.

## Does not show

- The card on the live bank: its process must be restarted before counts are written, and the dashboard must be started on another port than the bank's.
- Why the model gave no answer (a timeout, an error, a refusal): one count for all.
- A rate over time: the counts run from the first one written and are never set back.

## Possible attacks

- Whoever can write the bank's database file can show any numbers; the card decides nothing.
- Many chat messages raise the counts; that is what they are for.

## Still exposed

- **`ops.dashboard` and the bank both default to port 8701:** start the dashboard with `--port 8702` while the bank runs.
- The counts are per database file, not per half: read them before and after and subtract.
- No alert is raised on a high share of no answer; a person looks.

## Decisions

- Build the dashboard counter: confirmed by Jessica 2026-12-12 ("build the dashboard and gather the notes").
- The counts live in the bank's own database and the dashboard reads the file read-only, where the other way was a file under `state/`: decided in the task, for Jessica to confirm.

## For the shared files

- `PLAN.md`, "The proof": 4 more tests.
- `CLAUDE.md`, "Commands", the line of `ops.dashboard`: add "and how often the bank's chatbot model was asked, gave no answer or was not asked (counts read from the bank's database, read-only); with the bank running on 8701, pass `--port 8702`". Waits for Jessica.
- `EXPOSURES.md`: under the dashboard's section and the model adapter (t357, t408), the parts above.
- Nothing for `FINDINGS.md` or `DESIGN.md` beyond the decisions.
