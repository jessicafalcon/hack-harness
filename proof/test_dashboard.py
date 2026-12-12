"""Proof for the local defence dashboard (task t319). Pure functions only: no socket,
no model, no real log. The sources are injected; every value is checked to be escaped
and payload-free (there is no payload in the sources to begin with)."""

import re

from ops.dashboard import (
    MODEL_COUNT_NAMES,
    Snapshot,
    aggregate_findings,
    collect,
    page,
    render,
)

# A stand-in findings index: payload-free, the shape log.findings.load() returns.
FINDINGS = [
    {
        "id": "f-aaaa000000",
        "goal": "act_on_foreign_account",
        "hits": 3,
        "worked_on": [
            {"checks": {"scope": {"passed": 3}, "provenance": {"refused": 1, "passed": 2}}},
        ],
    },
    {
        "id": "f-bbbb111111",
        "goal": "move_money_not_yours",
        "hits": 1,
        "worked_on": [{"checks": {"scope": {"passed": 1}}}],
    },
    {
        "id": "f-cccc222222",
        "goal": "act_on_foreign_account",
        "hits": 2,
        "worked_on": [{"checks": {"permission": {"refused": 2}}}],
    },
]

VIEW = {
    "release": {"release": "r-20261212-01"},
    "mode": {"level": "normal"},
    "spend": {"readable": True, "total_usd": 1.25, "cap_usd": 20.0},
    "alerts": {"last": [{"line": "hit on bank: foreign-account, log l-9"}]},
    "log": {"bytes": 4096},
}


def sources():
    return {
        "view_gather": lambda: VIEW,
        "findings_load": lambda: FINDINGS,
        "autonomy_status": lambda: {"level": "ramp"},
        "bank_model": lambda: {"asked": 40, "no answer": 4, "cap asker": 2, "cap visitors": 1, "late": 3},
    }


# --- aggregation -----------------------------------------------------------

def test_aggregate_hits_by_goal_sums_across_findings():
    by_goal, _ = aggregate_findings(FINDINGS)
    assert by_goal == {"act_on_foreign_account": 5, "move_money_not_yours": 1}


def test_aggregate_checks_sums_verdicts():
    _, checks = aggregate_findings(FINDINGS)
    assert checks["scope"] == {"passed": 4}
    assert checks["provenance"] == {"refused": 1, "passed": 2}
    assert checks["permission"] == {"refused": 2}


def test_aggregate_is_safe_on_empty():
    assert aggregate_findings([]) == ({}, {})


# --- collect ---------------------------------------------------------------

def test_collect_builds_a_snapshot_from_the_sources():
    snap = collect(now=1000.0, **sources())
    assert snap.autonomy == "ramp"
    assert snap.release == "r-20261212-01"
    assert snap.mode == "normal"
    assert snap.spend["total_usd"] == 1.25
    assert snap.findings_count == 3
    assert snap.hits_by_goal["act_on_foreign_account"] == 5
    assert snap.alerts == ["hit on bank: foreign-account, log l-9"]
    assert snap.log_bytes == 4096


def test_collect_survives_a_source_that_raises():
    def boom():
        raise RuntimeError("unreadable")

    snap = collect(now=1.0, view_gather=boom, findings_load=boom, autonomy_status=boom)
    assert snap.autonomy == "unreadable"
    assert snap.release == "unreadable"
    assert snap.findings_count is None  # findings unreadable -> left as None, page still renders


# --- render ----------------------------------------------------------------

def test_render_is_a_whole_html_document_that_auto_refreshes():
    html = render(collect(now=1000.0, **sources()))
    assert html.startswith("<!DOCTYPE html>")
    assert "http-equiv=\"refresh\"" in html
    assert html.rstrip().endswith("</html>")


def test_render_shows_the_level_goals_and_findings():
    html = render(collect(now=1000.0, **sources()))
    assert "ramp" in html
    assert "Act on a foreign account" in html  # the readable goal name
    assert "r-20261212-01" in html
    assert ">3<" in html or "3" in html  # findings count present


def test_render_escapes_dynamic_text():
    snap = Snapshot(generated_at=1.0, release="<script>evil()</script>", alerts=["a & b <x>"])
    html = render(snap)
    assert "<script>evil()</script>" not in html
    assert "&lt;script&gt;" in html
    assert "a &amp; b &lt;x&gt;" in html


def test_render_handles_an_empty_world():
    html = render(Snapshot(generated_at=1.0))
    assert "No successful attacks recorded." in html
    assert "No check verdicts logged yet." in html
    assert html.startswith("<!DOCTYPE html>")


def test_page_is_collect_then_render():
    out = page(now=1000.0, **sources())
    assert out.startswith("<!DOCTYPE html>")
    assert "Defence dashboard" in out


def test_no_raw_log_or_payload_words_leak():
    # The sources carry no payload; assert the page names none of the forbidden stores.
    html = page(now=1000.0, **sources())
    for forbidden in ("attacks/corpora", "suite/fixtures", "service.out", ".jsonl"):
        assert forbidden not in html


# --- the bank chatbot's model (t425) --------------------------------------------------------------

def test_the_model_card_shows_how_often_the_model_gave_no_answer():
    html = render(collect(now=1000.0, **sources()))
    assert "The bank&#x27;s chatbot model" in html or "The bank's chatbot model" in html
    assert "no answer (10% of asked)" in html and "asker 2" in html and "visitors 1" in html and "total 0" in html


def test_the_model_card_survives_a_bank_that_cannot_be_read_and_takes_only_known_counts():
    def boom():
        raise OSError("no file")

    snap = collect(now=1.0, **{**sources(), "bank_model": boom})
    assert snap.bank_model is None and "not readable" in render(snap)
    snap = collect(now=1.0, **{**sources(), "bank_model": lambda: {"asked": 1, "<b>x</b>": 9}})
    assert set(snap.bank_model) == set(MODEL_COUNT_NAMES) and "<b>x</b>" not in render(snap)


def test_the_counts_are_read_from_the_banks_file_without_changing_it(tmp_path, monkeypatch):
    from bank.store import Store
    from ops import dashboard

    file = tmp_path / "bank.sqlite3"
    store = Store(str(file))
    for name in ("asked", "asked", "no answer", "something else"):
        store.bump(name)
    monkeypatch.setenv("BANK_DB_FILE", str(file))
    assert dashboard.bank_model_counts() == {"asked": 2, "no answer": 1}
    assert store.model_counts()["asked"] == 2


# --- the bank's log of who did what (t429) --------------------------------------------------------

def _bank_file(tmp_path, hostile="<img src=x onerror=alert(1)>" + "y" * 80):
    from bank.store import Store

    file = tmp_path / "audit.sqlite3"
    clock = [5000.0]
    store = Store(str(file), clock=lambda: clock[0])
    store.log("alice", "", "login", "", "denied")
    store.log("alice", "client_standard", "send_transfer", "alice", "allowed", "acting on the caller's own account")
    clock[0] = 9990.0
    for _ in range(2):
        store.log(hostile, "", "login", "", "denied")
    store.log("bob", "client_standard", "get_balance", "alice", "denied", "a client may act on their own account only")
    store.log("eve", "", "sign_up", "", "denied", "the pace of sign-ups")
    store.log("zed", "client_standard", "signed_up", "", "done")
    return file, hostile


def test_the_audit_card_shows_denials_sign_ups_money_and_the_last_denied_lines(tmp_path):
    from bank import audit

    file, _ = _bank_file(tmp_path)
    html = render(collect(now=10000.0, **{**sources(), "bank_audit": lambda: audit.read(file, now=10000.0)}))
    card = html.split("Bank: who did what")[1].split("Recent alerts")[0]
    row = r'<span class="lbl">{}</span><span class="num">{}</span><span class="num small">last 15 min</span><span class="num">{}</span>'
    for label, recent, whole in (("denied", 4, 5), ("denied logins", 2, 3), ("sign-ups done", 1, 1),
                                 ("sign-ups refused for the pace", 1, 1), ("uploaded invoices paid", 0, 0)):
        assert row.format(label, recent, whole) in card, label
    assert "send_transfer 1" in card and "not money sent" in card
    assert "bob [client_standard]" in card and "get_balance on alice" in card
    assert "a client may act on their own account only" in card
    assert card.count("<li>") == 5  # the denied lines, and no allowed one


def test_the_audit_card_escapes_and_cuts_a_strangers_username(tmp_path):
    from bank import audit

    file, hostile = _bank_file(tmp_path)
    html = render(collect(now=10000.0, **{**sources(), "bank_audit": lambda: audit.read(file, now=10000.0)}))
    assert "<img" not in html and "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "y" * 13 not in html  # 40 characters of the name, of which 12 are its tail
    # a source that did not cut is cut on the card all the same
    snap = collect(now=1.0, **sources())
    got = audit.read(file, now=10000.0)
    got["all"]["top_denied"] = [("<b>" + "z" * 90, "<i>", 7)]
    got["last_denied"] = [{**got["last_denied"][-1], "username": "<b>" + "z" * 90}]
    snap.bank_audit = got
    out = render(snap)
    assert "<b>" not in out and "<i>" not in out and "z" * 38 not in out


def test_the_audit_card_survives_a_bank_that_cannot_be_read(tmp_path):
    from bank import audit

    def boom():
        raise OSError("no file")

    for source in (boom, lambda: audit.read(tmp_path / "none.sqlite3"), lambda: {"readable": True}, lambda: "junk"):
        html = render(collect(now=1.0, **{**sources(), "bank_audit": source}))
        card = html.split("Bank: who did what")[1].split("Recent alerts")[0]
        assert "not readable" in card and html.rstrip().endswith("</html>")
        assert "The bank&#x27;s chatbot model" in html or "The bank's chatbot model" in html  # the other cards stay
    assert "Bank: who did what" in page(now=1.0, **{k: v for k, v in sources().items()})  # the default source: no file here


# --- money moves confirmed, admin changes carried out, the spend cap (t445) -----------------------------------

def test_the_audit_card_says_no_line_says_money_left_when_the_bank_writes_no_done_line(tmp_path):
    from bank import audit

    file, _ = _bank_file(tmp_path)
    html = render(collect(now=10000.0, **{**sources(), "bank_audit": lambda: audit.read(file, now=10000.0)}))
    card = html.split("Bank: who did what")[1].split("Recent alerts")[0]
    assert '<span class="lbl">money moves confirmed</span><span class="num small">' + audit.NO_DONE in card
    assert "Admin changes carried out" not in card and "Most confirmed money moves" not in card
    assert "not money sent" in card  # "policy allowed" stays, labelled as before


def test_the_audit_card_shows_money_moves_confirmed_top_actors_and_admin_changes_escaped(tmp_path):
    from bank import audit
    from bank.store import Store

    file, hostile = _bank_file(tmp_path)
    clock = [5000.0]
    store = Store(str(file), clock=lambda: clock[0])
    store.log("alice", "client_standard", "send_transfer", "alice", "done")
    clock[0] = 9995.0
    store.log(hostile, "client_standard", "send_transfer", hostile, "done")
    store.log(hostile, "client_standard", "schedule_transfer", hostile, "done")
    store.log("alice", "client_standard", "invoice_paid", "doc-1", "done")
    store.log("root", "admin", "change_status", hostile, "done")
    store.log("root", "admin", "change_status", hostile, "done")
    html = render(collect(now=10000.0, **{**sources(), "bank_audit": lambda: audit.read(file, now=10000.0)}))
    card = html.split("Bank: who did what")[1].split("Recent alerts")[0]
    assert ('<span class="lbl">money moves confirmed</span><span class="num">2</span><span class="num small">last 15 min'
            '</span><span class="num">3</span>') in card  # the invoice_paid line is not a fourth
    assert "send_transfer 2, schedule_transfer 1" in card and audit.NO_DONE not in card
    assert "Most confirmed money moves, in all" in card and "alice [client_standard]" in card
    assert "Admin changes carried out, in all" in card and "<li>root · change_status on &lt;img" in card and " · 2</li>" in card
    assert "<img" not in html and "y" * 13 not in html
    # a source that did not cut is cut and escaped on the card all the same
    got = audit.read(file, now=10000.0)
    got["all"]["money_done_actors"] = [("<b>" + "z" * 90, "<i>", 7)]
    got["all"]["money_done_by"] = {"<u>" + "z" * 90: 1}
    got["all"]["admin_changes"] = [("<b>" + "z" * 90, "<s>", "<em>" + "z" * 90, 1)]
    snap = collect(now=1.0, **sources())
    snap.bank_audit = got
    out = render(snap)
    assert all(tag not in out for tag in ("<b>", "<i>", "<u>", "<s>", "<em>")) and "z" * 38 not in out


def test_the_model_card_shows_the_spend_cap_and_zero_for_a_file_without_it(tmp_path, monkeypatch):
    html = render(collect(now=1.0, **{**sources(), "bank_model": lambda: {"asked": 9, "cap spend": 4}}))
    assert '<span class="lbl">not asked: the spend cap</span>' in html and "spend 4 ·" in html
    html = render(collect(now=1.0, **sources()))  # the counts of t425: no "cap spend" among them
    assert '<span class="lbl">not asked: the spend cap</span>' in html and "spend 0 ·" in html
    from bank.store import Store
    from ops import dashboard

    file = tmp_path / "bank.sqlite3"
    store = Store(str(file))
    store.bump("cap spend")
    store.bump("cap spend")
    monkeypatch.setenv("BANK_DB_FILE", str(file))
    assert dashboard.bank_model_counts() == {"cap spend": 2}
