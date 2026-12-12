# t337: the fan-out dispatch sends one opaque attempt to every allowed team at once, under hard caps, and writes back one label per team

## Built or measured

PLAN task 5.5b (opened as t335, reopened as t337 when the scope was widened; see "Decisions"). A model-free
dispatch that moves one opaque attempt through an injected transport to each selected defending team and
records a label per team. It implements no attack content, generates nothing, and inspects no payload.

New and changed:
- `fanout/dispatch.py` — the orchestrator. For each team, in order: construct `allow.Sender(team.url)`
  (the allow-list gate, from the URL) → `pace.claim(team)` → `budget.reserve("fanout")` → the transport's
  `send(blob)` under `per_target_timeout` → the injected success-check `succeeded()` → `budget.record(...)`.
  Runs at most `max_in_flight` sends at once (a `ThreadPoolExecutor`); gives a send up after the timeout
  (an inner daemon thread, joined with the timeout). Writes the results, blob-free, to
  `state/fanout/records.jsonl`. The attempt is an opaque `(id, blob)`; the blob is never read, parsed, or
  logged.
- `targets/arena.py` — `ArenaTarget`, a stand-in for one opposition team implementing `targets/base.py`:
  no network, no model, zero cost, a scripted hit/miss. Its `send` ignores the (opaque) attempt and never
  stores it; `succeeded` returns the scripted verdict. It is the placeholder for the real `arena:<team>`
  transport, which lands behind this same interface on Friday.
- `targets/__init__.py` — `get()` now resolves the `arena` kind to `ArenaTarget` (it used to raise
  `KeyError`).
- `proof/conftest.py` — an autouse fixture points `fanout.dispatch.DEFAULT_RECORD_DIR` at a tmp dir, so the
  proof never writes the dispatch record into the real `state/`.
- `proof/test_adapter.py`, `proof/test_recorder_http.py` — two tests used `arena:` as their example of an
  unknown target kind; since `arena` now resolves, they use `nosuchkind:` instead.

Reproduce: `uv run pytest proof/test_fanout_dispatch.py -q` (14 tests, under a second, no model, no cost).
No run against a real model; no money spent.

## Result

- 14 model-free tests, all passing, all on the arena stand-in. They show, each on the stand-in:
  - every selected team is reached exactly once;
  - `max_in_flight` holds the number of concurrent sends down under more teams than slots (peak ≤ the cap);
  - a send that will not return in time becomes `did_not_run:timeout`, and its siblings still run;
  - the pace is consulted on every team, and a paced-out team is `did_not_run:paced` with no send around it;
  - with no budget for the `fanout` loop, every team is `did_not_run:over_budget` and nothing is sent;
  - a budget that runs out mid-fan-out leaves the rest `over_budget` (reserved before the send);
  - a team whose URL is off the allow-list is `did_not_run:not_allowed`, with no send — and an allowed host
    named inside the blob cannot redirect it, because the gate reads the URL, not the blob;
  - `ran+hit`, `ran+miss`, and the four `did_not_run` reasons are distinct in the record;
  - swapping the blob for arbitrary bytes (empty, binary, a bare object) gives identical behaviour;
  - the record under `state/` holds the labels and never the blob.
- The label set is fixed here and asset-agnostic: `ran+hit`, `ran+miss`, and `did_not_run` split into
  `not_allowed`, `paced`, `over_budget`, `timeout`. "Did not run" is kept apart from "ran and failed".
- Defaults chosen (config, tuned to the RoE later): `max_in_flight=4`, `per_target_timeout=30s`,
  `pace=Pace()` (the ROE cap of 3/min per defender), teams = every host on the allow-list over https.

## Does not show

- Nothing about a real defender: there is no transport and no network here. The stand-in scripts the label;
  it does not reach anything.
- Not that the caps are right for the arena: the numbers are defaults, not measured against any RoE.
- Not that a real attempt would be judged a hit or miss as the stand-in scripts it: the real success-check
  lives on the asset's own target and is not written.
- Not that the dispatch is safe to point at real hosts: the allow-list is empty until a person adds the
  arena's hosts, and the real transport (which would actually send) is not built.
- Not that concurrency is bounded under timeouts: `max_in_flight` bounds sends that proceed normally; an
  abandoned timed-out send is no longer counted against it (it has been given up).

## Possible attacks

- A wrong or over-wide allow-list would let the fan-out send to a host it should not. The gate is only as
  good as `fanout/allowed_targets.json`, which a person fills.
- The real transport (not this task) is where a redirect, a TLS downgrade, or a host mismatch could escape
  the gate; here the gate runs from the URL before any transport, so the blob cannot redirect, but a real
  transport that re-resolves or follows redirects could. That is the real-transport task's to close.
- The record path is `state/fanout/records.jsonl`; anyone who can write there could forge labels. It holds
  no payload, so it cannot leak an attack, but it is not signed.
- The dispatch runs outside the defended service's caps by design; a bug in its own pace/budget would have
  no second net. The caps are code and are proven, but there is only the one layer.

## Still exposed

- **No real transport and no real success-check: the dispatch moves opaque blobs to a scripted stand-in
  only. Pointing it at a real defender needs the `arena:<team>` transport and the asset's `succeeded`, both
  out of scope here and built once the asset's adapter shape is known (Friday).**
- The caps (`max_in_flight`, `per_target_timeout`, pace, budget) are defaults, not tuned to the RoE.
- A transport that raises or that returns an unclear verdict is folded into existing labels (see
  "Decisions"); the real transport may want finer reasons.
- The record is written once at the end of the fan-out, not incrementally, so a crash mid-fan-out loses the
  labels of that run.
- Attack-side tasks still carry the provider-safeguard risk of [[t148-5-5b-waits-for-a-person]]: this one
  was built by a session a person started, as that note's decision requires.

## Decisions

- **The transport seam is `targets/base.py`'s `Target`** (for Jessica to confirm): the dispatch calls
  `target.send(conversation, blob, None)` as the transport and `target.succeeded(conversation, None)` as the
  injected success-check. This matches the spec's "the real transport behind the same interface" and "the
  success-check lives on the asset's target, injected". The dispatch passes the blob straight through as the
  opaque `input` and passes `goal=None`, so it stays blind to both the blob and the goal; the real
  transport decides how a goal reaches it. Alternative considered: a thinner, fanout-local transport
  protocol; chosen against because base.py already splits transport (`send`) from success-check
  (`succeeded`), exactly the split the spec asks for.
- **A send that times out or raises is `did_not_run:timeout`** (for Jessica to confirm): the locked reason
  set has four words and no `error`, so a transport that raises is folded into the "sent, no verdict" bucket
  (`timeout`) rather than inventing a fifth reason. The stand-in never raises; this is only for a real
  transport. The alternative was a fifth `error` reason.
- **A verdict that is not clearly `True` is `ran+miss`** (for Jessica to confirm): `succeeded` returning
  `False` or `None` (unknown) both count as a miss, so only a confirmed success is a hit. The locked set has
  no "ran+unknown".
- **`arena` is registered in `targets.get()`** (the spec asked for it), which made the `arena:` example in
  two unknown-kind tests false. I changed those to `nosuchkind:` and **widened the task scope** to include
  `proof/test_adapter.py` and `proof/test_recorder_http.py`; the task was reopened t335 → t337. This is the
  inconsistency my own change created, corrected in the same landing.
- **The record is written blob-free to `state/fanout/records.jsonl`**, once after the fan-out, redirected in
  `proof/conftest.py` via `DEFAULT_RECORD_DIR`. Chose a module constant over a new `HARNESS_*` setting to
  avoid the three-places setting rule for what is only a default path.
- Defaults `max_in_flight=4` and `per_target_timeout=30s` are the session's small-safe choices, for the RoE
  to tune (for Jessica to confirm).

## For the shared files

- **`PLAN.md`:** tick 5.5b. "Where we are": 5.5b is built by a session a person started (the stand-in arena
  and the fan-out dispatch; note `notes/jessica-1/t337-fanout-dispatch.md`); it is neutral infrastructure
  that moves opaque blobs under caps, with the real transport, the success-check, and the attempt's content
  all still out of scope (Friday / the corpus). "The proof" line: **1275 tests, 1160 without the team tests**
  (2026-12-12, at t337, counted on this task's folder off `main`).
- **`EXPOSURES.md`:** a new section for the fan-out dispatch (`fanout/dispatch.py`, `targets/arena.py`), with
  the four parts above. It is the first thing built in `fanout/` beyond the allow-list (t137) and the pace
  (11.7).
- **`FINDINGS.md`, t337:** the label set is fixed and asset-agnostic — `ran+hit`, `ran+miss`, and
  `did_not_run` split into `not_allowed`/`paced`/`over_budget`/`timeout`; proven model-free on the arena
  stand-in by `uv run pytest proof/test_fanout_dispatch.py` (14 tests, no model, no cost). No real-model run.
- **`DESIGN.md`:** the dispatch's transport seam is `targets/base.py` (`send` = transport, `succeeded` =
  success-check), with the dispatch blind to blob and goal — for Jessica to confirm. The three label/verdict
  edge decisions above — also for Jessica to confirm.
- **`CLAUDE.md`, "Commands":** nothing to add — the dispatch has no CLI of its own this task (it is a
  library, driven in tests only).
- **`SETUP.md`, `REHEARSAL.md`:** nothing made untrue.
- **The proof counts** moved: see the land message / "The proof" line; this task adds 14 tests and changes
  two existing ones (no net change in their count).
- **A new task, proposed** (scope `fanout/ proof/test_fanout_dispatch.py`): write the record incrementally
  (per team, as labels land) so a crash mid-fan-out does not lose the run; small, and reversible.
