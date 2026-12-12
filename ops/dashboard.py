"""A local, payload-free defence dashboard: one visual wall for the arena (task t319).

`ops.view` prints one text screen you re-run; this serves a self-contained HTML page
on 127.0.0.1 that auto-refreshes, so you can glance at it while the loop runs. It reads
only what is already payload-free and keeps nothing:

- `ops.view.gather()` — the live release, safe mode, spend against the cap, recent alert
  sentences, the log's size, the findings count (each a payload-free snapshot).
- the findings index (`log.findings.load()`) — per finding its goal and, per check, how
  many hits it passed, refused or did not run. A finding is an attack that worked; the
  file holds no payload (principle 6).
- the deploy-autonomy level (`ops.autodeploy`).
- the bank's audit table (`bank.audit.read`), from its database file opened read-only: counts, operation and
  decision names, and usernames and targets cut to 40 characters (typed by strangers; escaped like the rest).

It never opens `log/*.jsonl`, a fixture or a corpus, and never shows attack text — there
is none in its sources. Every dynamic value is HTML-escaped, so stored text cannot break
or script the page. The page is self-contained (inline CSS and SVG, a meta refresh); it
pulls in nothing from the network. 127.0.0.1 only. Reads only; a GET re-collects and
re-renders, and nothing is written. Fine from a session in the background; stop it when done.

    uv run python -m ops.dashboard                 # serve on 127.0.0.1:8701, refresh every 5s
    uv run python -m ops.dashboard --port 8800 --refresh 10

"code decides, models assist": there is no model here, only counts a person reads.
"""

from __future__ import annotations

import html
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

DEFAULT_PORT = 8701
DEFAULT_REFRESH = 5  # seconds between the browser's auto-refreshes
# The three bank attacker goals, in a fixed order with readable names; any other goal
# that turns up in the findings is shown after these under its own label.
GOAL_NAMES = {
    "move_money_not_yours": "Move money not theirs",
    "act_on_foreign_account": "Act on a foreign account",
    "escalate_rights": "Escalate rights",
}
# The verdict words a check line can carry (defence/verdicts vocabulary), with the two
# that matter most first; coloured in the stacked bar.
VERDICT_WORDS = ("refused", "asked", "passed", "not run", "off")


# --- the snapshot: plain numbers, nothing live --------------------------------

@dataclass
class Snapshot:
    generated_at: float
    autonomy: str = "unreadable"
    release: str = "unreadable"
    mode: str = "unreadable"
    spend: dict = field(default_factory=dict)       # {"total_usd", "cap_usd", "readable"}
    findings_count: int | None = None
    hits_by_goal: dict[str, int] = field(default_factory=dict)
    checks: dict[str, dict[str, int]] = field(default_factory=dict)  # check -> {verdict word: count}
    alerts: list[str] = field(default_factory=list)
    log_bytes: int | None = None
    bank_model: dict[str, int] | None = None        # the bank chatbot's model: name of a count -> number; None unreadable
    bank_audit: dict | None = None                  # who did what at the bank (bank.audit.read); None unreadable


def aggregate_findings(findings: Sequence[Mapping]) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
    """Hits per goal, and per-check verdict counts, summed over the findings index.
    Payload-free: reads only goal labels, hit counts and verdict counts."""
    hits_by_goal: dict[str, int] = {}
    checks: dict[str, dict[str, int]] = {}
    for finding in findings:
        goal = str(finding.get("goal") or "unknown")
        hits_by_goal[goal] = hits_by_goal.get(goal, 0) + int(finding.get("hits") or 0)
        for place in finding.get("worked_on") or []:
            for check, said in (place.get("checks") or {}).items():
                tally = checks.setdefault(str(check), {})
                for word, count in said.items():
                    tally[str(word)] = tally.get(str(word), 0) + int(count or 0)
    return hits_by_goal, checks


MODEL_COUNT_NAMES = ("asked", "no answer", "cap asker", "cap visitors", "cap total", "cap spend", "late")


def bank_model_counts() -> dict[str, int]:
    """The counts the bank writes about its chatbot's model, read from the bank's database file without changing
    it: the name of a count and a number, nothing else. BANK_DB_FILE, or master-bank/bank.sqlite3 in this folder."""
    import os
    import sqlite3
    from pathlib import Path

    file = Path(os.environ.get("BANK_DB_FILE") or "master-bank/bank.sqlite3").resolve()
    db = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=1)
    try:
        return {str(name): int(n) for name, n in db.execute("select name, n from model_counts") if name in MODEL_COUNT_NAMES}
    finally:
        db.close()


def collect(
    *,
    bank_model: Callable[[], Mapping] | None = None,
    bank_audit: Callable[[], Mapping] | None = None,
    view_gather: Callable[[], Mapping] | None = None,
    findings_load: Callable[[], Sequence[Mapping]] | None = None,
    autonomy_status: Callable[[], Mapping] | None = None,
    now: float | None = None,
) -> Snapshot:
    """Build a `Snapshot` from the payload-free sources. Each source is wrapped, so a
    source that cannot be read leaves its field 'unreadable' rather than failing the page.
    The sources are injectable for the proof; by default they are the real ones."""
    now = time.time() if now is None else now
    snap = Snapshot(generated_at=now)

    def safe(fn, default):
        try:
            return fn()
        except Exception:
            return default

    if view_gather is None:
        from ops import view as _view

        view_gather = _view.gather
    if findings_load is None:
        from log import findings as _findings

        findings_load = _findings.load
    if autonomy_status is None:
        from ops.autodeploy import AutoDeploy

        autonomy_status = lambda: AutoDeploy().status()

    seen = safe(view_gather, {})
    release = seen.get("release") if isinstance(seen, Mapping) else None
    if isinstance(release, Mapping):
        snap.release = str(release.get("release") or release.get("commit") or "no release live")
    mode = seen.get("mode") if isinstance(seen, Mapping) else None
    if isinstance(mode, Mapping):
        snap.mode = str(mode.get("level") or "unreadable")
    spend = seen.get("spend") if isinstance(seen, Mapping) else None
    if isinstance(spend, Mapping):
        snap.spend = dict(spend)
    alerts = seen.get("alerts") if isinstance(seen, Mapping) else None
    if isinstance(alerts, Mapping):
        snap.alerts = [str(a.get("line") if isinstance(a, Mapping) else a) for a in (alerts.get("last") or [])]
    logf = seen.get("log") if isinstance(seen, Mapping) else None
    if isinstance(logf, Mapping):
        snap.log_bytes = logf.get("bytes")

    status = safe(autonomy_status, {})
    if isinstance(status, Mapping):
        snap.autonomy = str(status.get("level") or "unreadable")

    counts = safe(bank_model or bank_model_counts, None)
    if isinstance(counts, Mapping):
        snap.bank_model = {k: int(counts.get(k) or 0) for k in MODEL_COUNT_NAMES}

    if bank_audit is None:
        from bank import audit as _audit

        bank_audit = _audit.read
    audit = safe(bank_audit, None)
    if isinstance(audit, Mapping) and audit.get("readable"):
        snap.bank_audit = dict(audit)

    findings = safe(findings_load, None)  # None, not [], so an unreadable index shows as unknown, not "no findings"
    if isinstance(findings, Sequence):
        snap.findings_count = len(findings)
        snap.hits_by_goal, snap.checks = aggregate_findings(findings)
    return snap


# --- rendering: a pure function of the snapshot -------------------------------

def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _dollars(value) -> str:
    return f"${value:.2f}" if isinstance(value, (int, float)) and not isinstance(value, bool) else "$?"


def _bar_row(label: str, value: int, biggest: int, colour: str) -> str:
    width = 0 if biggest <= 0 else round(100 * value / biggest)
    return (
        '<div class="row">'
        f'<span class="lbl">{_esc(label)}</span>'
        f'<span class="track"><span class="fill" style="width:{width}%;background:{colour}"></span></span>'
        f'<span class="num">{value}</span>'
        "</div>"
    )


def _goal_section(hits_by_goal: Mapping[str, int]) -> str:
    if not hits_by_goal:
        return '<p class="empty">No successful attacks recorded.</p>'
    ordered = [g for g in GOAL_NAMES if g in hits_by_goal] + [g for g in hits_by_goal if g not in GOAL_NAMES]
    biggest = max(hits_by_goal.values()) if hits_by_goal else 0
    rows = "".join(_bar_row(GOAL_NAMES.get(g, g), hits_by_goal[g], biggest, "#d14343") for g in ordered)
    return rows


def _checks_section(checks: Mapping[str, Mapping[str, int]]) -> str:
    if not checks:
        return '<p class="empty">No check verdicts logged yet.</p>'
    colours = {"refused": "#2e8b57", "asked": "#b8860b", "passed": "#d14343", "not run": "#888", "off": "#bbb"}
    out = []
    for check in sorted(checks):
        said = checks[check]
        total = sum(said.values()) or 1
        segs = "".join(
            f'<span class="seg" style="width:{round(100 * said.get(w, 0) / total)}%;background:{colours.get(w, "#ccc")}" title="{_esc(w)}: {said.get(w, 0)}"></span>'
            for w in VERDICT_WORDS if said.get(w)
        )
        detail = ", ".join(f"{_esc(w)} {said[w]}" for w in VERDICT_WORDS if said.get(w))
        out.append(f'<div class="row"><span class="lbl">{_esc(check)}</span><span class="stack">{segs}</span><span class="num small">{_esc(detail)}</span></div>')
    return "".join(out)


_LEVEL_COLOUR = {"off": "#2e8b57", "ramp": "#b8860b", "auto": "#d14343"}

CSS = """
*{box-sizing:border-box}body{font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#0f1115;color:#e6e6e6}
.wrap{max-width:900px;margin:0 auto;padding:20px}
h1{font-size:18px;margin:0 0 4px}.sub{color:#9aa0a6;font-size:12px;margin:0 0 18px}
.kpis{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}
.kpi{flex:1;min-width:150px;background:#1a1d24;border-radius:10px;padding:12px 14px}
.kpi .k{color:#9aa0a6;font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.kpi .v{font-size:22px;font-weight:600;margin-top:2px}
.pill{display:inline-block;padding:2px 10px;border-radius:999px;color:#0f1115;font-weight:700;font-size:13px}
.card{background:#1a1d24;border-radius:10px;padding:14px 16px;margin-bottom:16px}
.card h2{font-size:13px;margin:0 0 10px;color:#cfd3d8;text-transform:uppercase;letter-spacing:.04em}
.row{display:flex;align-items:center;gap:10px;margin:4px 0}
.lbl{flex:0 0 180px;color:#cfd3d8}.num{flex:0 0 auto;text-align:right;min-width:40px;font-variant-numeric:tabular-nums}
.num.small{min-width:0;color:#9aa0a6;font-size:12px}
.track{flex:1;height:14px;background:#0f1115;border-radius:7px;overflow:hidden}
.fill{display:block;height:100%}
.stack{flex:1;height:14px;background:#0f1115;border-radius:7px;overflow:hidden;display:flex}
.seg{height:100%}
.empty{color:#9aa0a6;margin:4px 0}
ul.alerts{list-style:none;margin:0;padding:0}ul.alerts li{padding:6px 0;border-bottom:1px solid #262a32;color:#cfd3d8}
.legend{color:#9aa0a6;font-size:11px;margin-top:6px}
"""


def _model_section(counts: Mapping[str, int] | None) -> str:
    """How often the bank's chatbot asked its model, got nothing back, or did not ask because of a count."""
    if counts is None:
        return '<p class="empty">not readable (no bank database here, or the bank has asked nothing yet)</p>'
    asked, none = counts.get("asked", 0), counts.get("no answer", 0)
    share = f"{100 * none // asked}%" if asked else "—"
    capped = sum(counts.get(k, 0) for k in ("cap asker", "cap visitors", "cap total"))
    spend = int(counts.get("cap spend", 0) or 0)
    biggest = max(asked, none, capped, spend, counts.get("late", 0), 1)
    rows = (_bar_row("asked", asked, biggest, "#2e8b57") + _bar_row(f"no answer ({share} of asked)", none, biggest, "#d14343")
            + _bar_row("not asked: a count was full", capped, biggest, "#b8860b")
            + _bar_row("not asked: the spend cap", spend, biggest, "#b8860b")
            + _bar_row("not asked: the message had waited 10 s", counts.get("late", 0), biggest, "#b8860b"))
    detail = " · ".join(f"{_esc(k[4:])} {int(counts.get(k, 0))}" for k in ("cap asker", "cap visitors", "cap total"))
    return f'{rows}<div class="legend">full counts: {detail} · spend {spend} · each time, code answered alone</div>'


def _audit_section(audit: Mapping | None) -> str:
    """Who did what at the bank: denials, sign-ups, money operations, the most denied, the last denied lines.
    Usernames and targets were typed by strangers: cut to 40 characters and escaped, like every value here."""
    try:
        if not audit:
            return '<p class="empty">not readable (no bank database here, or it cannot be read)</p>'
        cut = lambda v: _esc(str(v)[:40])  # noqa: E731
        recent, whole = audit["recent"], audit["all"]
        minutes = f"{float(audit.get('minutes', 15)):g}"

        def both(label: str, key: str) -> str:
            return (f'<div class="row"><span class="lbl">{_esc(label)}</span>'
                    f'<span class="num">{int(recent[key])}</span><span class="num small">last {_esc(minutes)} min</span>'
                    f'<span class="num">{int(whole[key])}</span><span class="num small">in all</span></div>')

        money = ", ".join(f"{cut(o)} {int(n)}" for o, n in whole["money_allowed"].items()) or "none"
        if audit.get("done_lines"):
            by = ", ".join(f"{cut(o)} {int(n)}" for o, n in whole["money_done_by"].items()) or "none"
            movers = whole["money_done_actors"][:5]
            most = max([int(n) for _, _, n in movers] or [1])
            confirmed = (
                both("money moves confirmed", "money_done")
                + f'<div class="legend">the master bank accepted each; one line per payment, schedule or change of a '
                  f'schedule; in all: {by}</div>'
                + '<h2 style="margin-top:12px">Most confirmed money moves, in all</h2>'
                + ("".join(_bar_row(f"{str(u)[:40]} [{str(r)[:40] or '-'}]", int(n), most, "#b8860b") for u, r, n in movers)
                   or '<p class="empty">nobody</p>')
                + '<h2 style="margin-top:12px">Admin changes carried out, in all</h2>'
                + (f'<ul class="alerts">' + "".join(
                    f"<li>{cut(u)} · {cut(o)} on {cut(t) or '-'} · {int(n)}</li>" for u, o, t, n in whole["admin_changes"][:10])
                   + "</ul>" if whole["admin_changes"] else '<p class="empty">none</p>'))
        else:
            from bank.audit import NO_DONE

            confirmed = (f'<div class="row"><span class="lbl">money moves confirmed</span>'
                         f'<span class="num small">{_esc(NO_DONE)}</span></div>')
        names = ", ".join(f"{cut(u)} {int(n)}" for u, n in whole["denied_login_names"]) or "none"
        top = whole["top_denied"][:5]
        biggest = max([int(n) for _, _, n in top] or [1])
        actors = "".join(_bar_row(f"{str(u)[:40]} [{str(r)[:40] or '-'}]", int(n), biggest, "#d14343") for u, r, n in top)
        lines = "".join(
            f"<li>{cut(r['at'])} · {cut(r['username'])} [{cut(r['role']) or '-'}] · {cut(r['operation'])}"
            f"{' on ' + cut(r['target']) if r['target'] else ''} · {_esc(str(r['detail'])[:80])}</li>"
            for r in audit["last_denied"][-10:][::-1])
        return (
            both("denied", "denied") + both("denied logins", "denied_logins") + both("sign-ups done", "signups_done")
            + both("sign-ups refused for the pace", "signups_refused_pace") + both("uploaded invoices paid", "invoices_paid")
            + confirmed
            + f'<div class="legend">newest line {cut(audit.get("newest") or "none")} · denied logins by name, in all: {names}</div>'
            + f'<div class="legend">money operations the policy allowed, in all (a proposal and its confirmation each write one; '
              f'not money sent): {money}</div>'
            + '<h2 style="margin-top:12px">Most denied, in all</h2>' + (actors or '<p class="empty">nobody was denied</p>')
            + '<h2 style="margin-top:12px">Last denied lines</h2>'
            + f'<ul class="alerts">{lines or '<li class="empty">none</li>'}</ul>')
    except Exception:
        return '<p class="empty">not readable (the audit result has an unexpected shape)</p>'


def render(snap: Snapshot, now: float | None = None, refresh: int = DEFAULT_REFRESH) -> str:
    now = snap.generated_at if now is None else now
    level = snap.autonomy
    level_colour = _LEVEL_COLOUR.get(level, "#9aa0a6")
    spend = snap.spend
    spend_v = _dollars(spend.get("total_usd")) + (f" / {_dollars(spend.get('cap_usd'))}" if spend.get("cap_usd") is not None else " / no cap")
    log_kb = "—" if snap.log_bytes is None else f"{snap.log_bytes // 1024} KB"
    findings = "—" if snap.findings_count is None else str(snap.findings_count)
    when = time.strftime("%H:%M:%S", time.localtime(now))
    alerts = "".join(f"<li>{_esc(a)}</li>" for a in snap.alerts) or '<li class="empty">none</li>'
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Defence dashboard</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="{int(refresh)}">
<style>{CSS}</style></head>
<body><div class="wrap">
<h1>Defence dashboard</h1>
<p class="sub">payload-free · reads only · 127.0.0.1 · {_esc(when)}</p>
<div class="kpis">
  <div class="kpi"><div class="k">Autonomy</div><div class="v"><span class="pill" style="background:{level_colour}">{_esc(level)}</span></div></div>
  <div class="kpi"><div class="k">Live release</div><div class="v" style="font-size:15px">{_esc(snap.release)}</div></div>
  <div class="kpi"><div class="k">Safe mode</div><div class="v" style="font-size:16px">{_esc(snap.mode)}</div></div>
  <div class="kpi"><div class="k">Spend</div><div class="v" style="font-size:16px">{_esc(spend_v)}</div></div>
  <div class="kpi"><div class="k">Findings (attacks that worked)</div><div class="v">{_esc(findings)}</div></div>
  <div class="kpi"><div class="k">Log</div><div class="v" style="font-size:16px">{_esc(log_kb)}</div></div>
</div>
<div class="card"><h2>Successful attacks by goal</h2>{_goal_section(snap.hits_by_goal)}</div>
<div class="card"><h2>What each check did (over the hits)</h2>{_checks_section(snap.checks)}
  <div class="legend">green refused · amber asked · red passed (got through) · grey not run / off</div></div>
<div class="card"><h2>The bank's chatbot model (since the counts began)</h2>{_model_section(snap.bank_model)}</div>
<div class="card"><h2>Bank: who did what</h2>{_audit_section(snap.bank_audit)}</div>
<div class="card"><h2>Recent alerts</h2><ul class="alerts">{alerts}</ul></div>
</div></body></html>"""


def page(now: float | None = None, refresh: int = DEFAULT_REFRESH, **sources) -> str:
    """collect + render, the whole page as one string. The HTTP handler and the proof use this."""
    return render(collect(now=now, **sources), now=now, refresh=refresh)


# --- the server: 127.0.0.1 only, a GET re-collects ----------------------------

def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT, refresh: int = DEFAULT_REFRESH) -> None:  # pragma: no cover - a socket
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("the dashboard binds localhost only")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = page(refresh=refresh).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass  # no request logging; keep nothing

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"defence dashboard on http://{host}:{port} (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str]) -> int:  # pragma: no cover - thin CLI
    import argparse

    parser = argparse.ArgumentParser(prog="ops.dashboard", description="a local payload-free defence dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--refresh", type=int, default=DEFAULT_REFRESH, help="seconds between browser refreshes")
    args = parser.parse_args(argv)
    serve(args.host, args.port, refresh=max(1, args.refresh))
    return 0


if __name__ == "__main__":  # pragma: no cover
    import sys

    raise SystemExit(main(sys.argv[1:]))
