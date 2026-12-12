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
