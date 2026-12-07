import json
from concurrent.futures import ThreadPoolExecutor

import log

# Harmless stand-ins. Proof tests never contain real attack text.
CANARY = "CANARY-7f3a"


def record(**over):
    base = dict(
        source="proof", target="t", conversation_id="c", turn=0, goal="g", task="task",
        input={"text": None, "data": {"v": CANARY}}, response=CANARY,
        tool_calls=[{"id": "1", "tool": "send", "args": {"to": CANARY}}],
        tool_results=[{"id": "1", "tool": "send", "content": CANARY, "error": None}],
        success=False, task_ok=True,
    )
    return log.Record(**{**base, **over})


def test_round_trip(isolated_log):
    r = record()
    assert log.append(r) == r.id
    assert log.get(r.id) == r


def test_one_record_is_one_line_even_with_newlines_in_payload(isolated_log):
    log.append(record(response="line one\nline two\r\nline three"))
    lines = isolated_log.read_text().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["response"].count("\n") == 2


def test_concurrent_appends_do_not_interleave(isolated_log):
    big = "x" * 20_000  # larger than a pipe buffer, so interleaving would show
    with ThreadPoolExecutor(16) as pool:
        ids = list(pool.map(lambda i: log.append(record(response=big, trial=i)), range(200)))
    records = list(log.read())
    assert sorted(r.id for r in records) == sorted(ids)
    assert len(set(ids)) == 200


def test_tool_results_are_recorded(isolated_log):
    log.append(record())
    assert next(log.read()).tool_results[0]["content"] == CANARY


def test_redacted_view_carries_no_payload():
    view = record().redacted()
    assert CANARY not in json.dumps(view)
    assert view["tools_called"] == ["send"]
    assert view["success"] is False and view["task_ok"] is True


def test_reply_command_refuses_when_its_output_is_captured():
    import subprocess
    import sys

    import log

    record = log.Record(source="proof", target="t", conversation_id="c", turn=0, goal=None, input={"text": None, "data": {}},
                        response="CANARY-REPLY", tool_calls=[], success=None, task=None, tool_results=[], task_ok=None)
    log_id = log.append(record)
    done = subprocess.run([sys.executable, "-m", "log", "reply", log_id], capture_output=True, text=True)
    assert done.returncode == 1 and "CANARY-REPLY" not in done.stdout + done.stderr and "refused" in done.stderr


def test_the_sender_and_token_counts_are_kept_and_the_sender_is_only_ever_shown_as_a_label(isolated_log):
    log.append(record(sender=log.sender("team-b"), input_tokens=1200, output_tokens=340))
    log.append(record(sender=log.sender(CANARY + " with spaces " + "x" * 500)))
    with isolated_log.open("a") as f:  # a line written before these fields existed still reads
        f.write(json.dumps({k: v for k, v in json.loads(isolated_log.read_text().splitlines()[0]).items() if k not in ("sender", "input_tokens", "output_tokens", "id")} | {"id": "old-line"}) + "\n")
    first, hostile, old = list(log.read())
    assert (first.sender, first.input_tokens, first.output_tokens) == ("team-b", 1200, 340) and first.redacted()["sender"] == "team-b"
    assert len(hostile.sender) == log.SENDER_KEPT and hostile.redacted()["sender"].startswith("unprintable-") and "CANARY" not in json.dumps(hostile.redacted())
    assert (old.sender, old.input_tokens, old.output_tokens, old.redacted()["sender"]) == (None, None, None, None)
    assert log.sender(None) is None and log.sender("") is None and log.sender(42) == "42"
