# t319: a local, payload-free defence dashboard — one visual wall served on 127.0.0.1

## Built or measured

Task from Jessica's request ("build the local payload-free dashboard"); phase 11, "The bank". Built `ops/dashboard.py`: a self-contained HTML page served on 127.0.0.1 that auto-refreshes, for glancing at the defence while the loop runs. It reuses only payload-free sources — `ops.view.gather()` (live release, safe mode, spend vs cap, recent alert sentences, log size), the findings index (`log.findings.load()`, per-finding goal and per-check verdict counts), and the deploy-autonomy level (`ops.autodeploy`). `collect()` builds a `Snapshot` (each source wrapped, so one that cannot be read shows "unreadable"/unknown rather than failing the page); `render()` is a pure function of the snapshot; `page()` is collect+render; `serve()` is a 127.0.0.1-only HTTP server whose every GET re-collects and writes nothing. Built with `proof/test_dashboard.py`, 11 tests.

Reproduce: `uv run pytest proof/test_dashboard.py`; `uv run python -m ops.dashboard` then open `http://127.0.0.1:8701`. No model, no network calls out, nothing written, nothing spent.

## Result

The page shows: the autonomy level as a coloured pill (green off / amber ramp / red auto), the live release, safe mode, spend against the cap, the findings count and log size as a KPI row; a bar of **successful attacks by goal** (the three bank goals named, any other goal after); a stacked bar per check of **what it did over the hits** (green refused, amber asked, red passed/got-through, grey not-run/off); and recent alert sentences. The proof shows the aggregation sums hits by goal and verdicts by check across findings, `collect` survives a source that raises (fields fall back, the page still renders), the page is a whole auto-refreshing HTML document, every dynamic value is HTML-escaped (a `<script>` in a field is inert), the empty world renders, and the page names none of the forbidden stores. Rendered against the real default sources it is ~3 KB and well-formed.

## Does not show

It is a read-only mirror of what the payload-free sources already hold; it adds no new measurement and judges nothing. It does not show live request text, attacker identity beyond what a finding's labels carry, or anything the log line does not record. A requests-over-time sparkline and a deploy/rollback timeline were left out (the per-line timing would mean parsing the raw log, which this deliberately does not do); it shows totals, not trends. It is not a control surface — no button changes anything; the dials stay the person-only CLIs. The HTTP/CLI layer (`serve`, `main`) is not socket-tested; all logic is in the pure `collect`/`render`/`page`, which are.

## Possible attacks

It binds 127.0.0.1 only (`serve` refuses any other host) and writes nothing, so it is not a remote surface and leaks nothing to the network. The one real risk is stored text reaching the browser — alert sentences and a release label are rendered — so every dynamic value is HTML-escaped; a crafted alert cannot script or break the page. Its sources are payload-free by construction (it never opens `log/*.jsonl`, a fixture or a corpus), so there is no attack text to leak even by mistake. If a source is compromised to under-report (e.g. a zeroed findings index), the dashboard would show a falsely calm picture — but that is the source's integrity, not the dashboard's, and `ops.view` and `log.findings` would show the same.

## Still exposed

Trends over time (a sparkline, a deploy timeline) would need a payload-free time series the log does not expose in aggregate yet; left for later if wanted. The dashboard reads what exists, so until the live connector (11.4b) and service-level suite (11.5b) run, the "successful attacks by goal" and check bars are populated only by whatever is in the log — on Jessica's laptop today that is pre-asset data. The alert sentences are shown as text a file holds, not as instructions (as `ops.view` treats them). Nothing here replaces the Discord alert stream for being *notified*; it is for glancing, not for paging.

## Decisions

- **Local-only, option (a).** Decided by the session (Jessica asked for the local payload-free dashboard): 127.0.0.1, reads-only, keeps-nothing, matching `ops.view`'s contract and the "one laptop holds the log" decision. The alternative (a published artifact fed an export) was set aside.
- **Reuse `ops.view.gather()` and `log.findings.load()` rather than parse the log.** Decided by the session: the safest way to stay payload-free is to read only what is already payload-free; it also means no new log-parsing code to get wrong.
- **Totals, not trends, in v1.** Decided by the session, may reverse: a time series would mean per-line log reading; totals need none.
- **HTML-escape every dynamic value.** Decided by the session: stored text (alerts, labels) must never script the page.

## For the shared files

- `PLAN.md`: a new line — the local payload-free defence dashboard (`ops/dashboard.py`, t319) is built; it reuses `ops.view` and the findings index, 127.0.0.1 only, reads-only.
- `EXPOSURES.md`: a new section "The defence dashboard (`ops/dashboard.py`)" with the four parts above — chiefly that it is local/read-only/escaped and payload-free, and shows totals not trends.
- **A new command for "Commands" in `CLAUDE.md`:** `uv run python -m ops.dashboard`: a local payload-free defence dashboard on 127.0.0.1 (`--port`, `--host`, `--refresh`); reads only (`ops.view` + the findings index + the autonomy level), keeps nothing, runs until stopped; fine from a session in the background, stop it when done; costs nothing, no model.
- `DESIGN.md`: optional — under "The bank asset", a line that the operator has a visual dashboard beside `ops.view` and the runbook. Mark "for Jessica to confirm".
- `FINDINGS.md`: no measurement.
- `RUNBOOK.md` could name `ops.dashboard` as the home screen beside `ops.view`; a small follow-up, not done here (RUNBOOK not in scope). The sheet proof would then require the command to exist, which it now does.
