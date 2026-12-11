"""One view of what is happening (task 8.4a).

    uv run python -m ops.view      # one screen; fine from a session

A screen made by code from what already exists. It keeps nothing: every line is
read, when the command runs, from where that thing lives (the ledger on GitHub,
the notes, the freeze file, the deploy record, the mode file, the spend file,
the attack side's budget file,
the sentinel's alerts, the log's size, the findings index), and nothing is
written. DESIGN.md decided against a dashboard that is kept by hand or holds
state; this is neither.

Labels and numbers only. Of the log it reads the size and the time it was last
written, never a line. Of an alert it shows the kind, the age and the sentence
the sentinel wrote (fixed words around labels and numbers), made one line and
cut. A part that cannot be read says so in its own line and the rest is still
shown: the view never fails because one source did.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Callable

from log.findings import name

ROOT = Path(__file__).resolve().parent.parent
ALERTS_SHOWN = 5
ALERT_CHARS = 240
TASKS_SHOWN = 12
NOTES_SHOWN = 8
TAIL_BYTES = 200_000  # of the alerts file, the end is enough for the last few


def ago(then, now: float) -> str:
    """How long since, in words. Never raises: a time that is not a time is "at an unknown time"."""
    if not isinstance(then, (int, float)) or isinstance(then, bool):
        return "at an unknown time"
    seconds = now - then
    if seconds < 0:
        return "in the future by the clock here"
    for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            return f"{int(seconds // size)} {word}(s) ago"
    return f"{int(seconds)} second(s) ago"


def label(value) -> str:
    """A name from a file, shown as a name or not at all."""
    return name(value) if value is not None else "nobody"


def one_line(text, limit: int) -> str:
    flat = " ".join("".join(ch if ch.isprintable() else " " for ch in str(text)).split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


# --- the sources: each returns what it read, and may raise


def team() -> str:
    from ops import team_cli

    return team_cli.status(ROOT)


def notes_waiting() -> list[tuple[str, str]]:
    from ops import notes

    return [(note.task, note.session) for note in notes.waiting(ROOT)][::-1]  # newest first, as the hook lists them


def freeze() -> dict | None:
    from ops import freeze as rules

    return rules.load(ROOT)


def release() -> dict:
    from ops.deploy import Deployer

    return Deployer().status()


def mode() -> dict:
    from ops.mode import Mode

    return Mode().status()


def spend() -> dict:
    """The spend file as it is. Read without the guard: the guard's own status takes a lock, and a lock is a file this view would make.
    The file is replaced whole when it is written, so a read without the lock sees one whole state or the other."""
    from ops import spend as money

    settings = money.Settings.from_env()
    cap = settings.cap_usd
    try:
        held = money._read(settings.file)
    except money.Broken:
        return {"readable": False, "cap_usd": cap}
    return {"readable": True, "total_usd": held["total_usd"], "since_lift_usd": held["since_lift_usd"], "cap_usd": cap, "turns": held["turns"],
            "refusing": cap is not None and (bool(held["tripped"]) or held["since_lift_usd"] >= cap),
            "alarm_usd": settings.alarm_usd, "window_minutes": settings.alarm_window_minutes}


def attack_budget() -> dict:
    """The attack side's budget as its file has it (attacks/budget.py). Read without its lock, for the same reason as the spend file."""
    from attacks import budget

    return budget.peek(budget.Settings.from_env())


def sentinel_dir() -> Path:
    import sentinel

    return sentinel.Settings.from_env().dir


def alerts(directory: Path | None = None) -> dict:
    """The last few alerts and when the sentinel last looked. Reads the end of the file only."""
    directory = directory or sentinel_dir()
    file, state = directory / "alerts.jsonl", directory / "state.json"
    looked = state.stat().st_mtime if state.exists() else None
    if not file.exists():
        return {"looked": looked, "count": 0, "last": [], "skipped": 0}
    size = file.stat().st_size
    with file.open("rb") as raw:
        raw.seek(max(0, size - TAIL_BYTES))
        lines = raw.read().decode("utf-8", "replace").splitlines()
    if size > TAIL_BYTES:
        lines = lines[1:]  # the first may be half a line
    last, skipped = [], 0
    for text in lines:
        if not text.strip():
            continue
        try:
            row = json.loads(text)
            last.append({"time": row["time"] if isinstance(row["time"], (int, float)) else None, "kind": name(str(row["kind"])), "text": one_line(row["text"], ALERT_CHARS)})
        except (ValueError, KeyError, TypeError, RecursionError):
            skipped += 1
    return {"looked": looked, "count": len(last), "whole": size <= TAIL_BYTES, "last": last[-ALERTS_SHOWN:][::-1], "skipped": skipped}


def log_file() -> dict:
    """Size and time only. The log holds requests and replies; no line of it is read here."""
    import log

    path = log.log_path()
    return {"bytes": path.stat().st_size, "written": path.stat().st_mtime} if path.exists() else {"bytes": None, "written": None}


def findings_file() -> dict:
    from log import findings

    path = findings.findings_path()
    if not path.exists():
        return {"count": None, "built": None}
    with path.open("rb") as raw:
        return {"count": sum(1 for line in raw if line.strip()), "built": path.stat().st_mtime}


SOURCES: dict[str, Callable[[], object]] = {"team": team, "notes": notes_waiting, "freeze": freeze, "release": release, "mode": mode,
                                            "spend": spend, "attack": attack_budget, "alerts": alerts, "log": log_file, "findings": findings_file}


def gather(sources: dict[str, Callable[[], object]] | None = None) -> dict:
    """Every source, each on its own: one that fails is None with the kind of failure, and the others are still read."""
    seen = {}
    for key, read in (sources or SOURCES).items():
        try:
            seen[key] = ("ok", read())
        except Exception as error:  # noqa: BLE001 - one unreadable thing must not cost the screen
            seen[key] = ("failed", type(error).__name__)
    return seen


# --- the screen


def _dollars(value) -> str:
    return f"${value:.2f}" if isinstance(value, (int, float)) and not isinstance(value, bool) else "$?"


def render(seen: dict, now: float) -> str:
    out = ["One view. Read just now from where each thing lives; nothing here is kept.", f"Files read under: {ROOT}", ""]

    def part(key: str, title: str, say: Callable[[object], list[str]]) -> None:
        state, value = seen.get(key, ("failed", "not asked"))
        try:
            lines = say(value) if state == "ok" else [f"NOT READ ({label(value)})"]
        except Exception as error:  # noqa: BLE001 - a source in an unexpected shape is one line too
            lines = [f"NOT READ ({type(error).__name__})"]
        out.append(f"{title:<9} {lines[0]}")
        out.extend(f"{'':<9} {line}" for line in lines[1:])

    def say_team(text) -> list[str]:
        lines = [one_line(line, 200) for line in str(text).splitlines() if line.strip()]
        more = len(lines) - TASKS_SHOWN - 2
        return lines[: TASKS_SHOWN + 2] + ([f"and {more} more line(s): uv run python -m ops.team status"] if more > 0 else [])

    def say_notes(waiting) -> list[str]:
        if not waiting:
            return ["none waiting to be gathered"]
        shown = ", ".join(f"{label(task)} ({label(session)})" for task, session in waiting[:NOTES_SHOWN])
        return [f"{len(waiting)} not yet gathered, newest first: {shown}" + (f" and {len(waiting) - NOTES_SHOWN} older" if len(waiting) > NOTES_SHOWN else "")]

    def say_freeze(state) -> list[str]:
        if state is None:
            return ["off"]
        return [f"ON since commit {label(state['since'][:12])}, set by {label(state['by'])} {ago(state['time'], now)}; {len(state['overrides'])} exception(s)"]

    def say_release(s) -> list[str]:
        if not s["readable"]:
            return ["THE DEPLOY RECORD CANNOT BE READ: what is running is not known"]
        if not s["live"]:
            return ["no release is live"]
        health = "running" if s["running"] else "NOT RUNNING"
        health += ", answers" if s["answers"] else ", DOES NOT ANSWER"
        back = f"a rollback goes to {label(s['rollback_goes_to'])}" if s["rollback_goes_to"] else "no release to roll back to"
        return [f"{label(s['live'])} is live, {health}; set by {label(s['set_by'])} {ago(s['set_at'], now)} ({label(s['how'])}); {back}; {len(s['withdrawn'])} withdrawn"]

    def say_mode(s) -> list[str]:
        if not s["readable"]:
            return ["THE MODE FILE CANNOT BE READ: the service treats that as off and refuses every request"]
        if s["set_by"] is None:
            return [f"{label(s['level'])} (never set)"]
        return [f"{label(s['level']).upper() if s['level'] != 'normal' else 'normal'}, set by {label(s['set_by'])} {ago(s['set_at'], now)}"]

    def say_spend(s) -> list[str]:
        if not s["readable"]:
            return ["THE SPEND FILE CANNOT BE READ" + (": with a cap set, the service refuses every request" if s.get("cap_usd") is not None else "")]
        cap, since = s["cap_usd"], s["since_lift_usd"]
        first = f"{_dollars(since)} since the last lift, " + (f"cap {_dollars(cap)} ({since / cap:.0%})" if cap else "no cap set") + f"; {_dollars(s['total_usd'])} in all over {s['turns']} turn(s)"
        if s["refusing"]:
            first = "REFUSING EVERY REQUEST. " + first
        alarm = s["alarm_usd"]
        # The rate over the last minutes is kept in the memory of the process that serves; this command has none of it.
        second = (f"alarm at {_dollars(alarm)} in {s['window_minutes']:g} minutes" if alarm is not None else "no alarm set") + "; the rate itself is not shown here: the sentinel alerts on it"
        return [first, second]

    def say_attack(s) -> list[str]:
        from attacks import budget

        return budget.lines(s)

    def say_alerts(a) -> list[str]:
        looked = f"the sentinel last looked {ago(a['looked'], now)}" if a["looked"] is not None else "the sentinel has not looked from this folder"
        if not a["last"]:
            return [f"none; {looked}"]
        counted = f"{a['count']}" if a.get("whole", True) else f"more than {a['count']}"
        lines = [f"{counted} in the file, the last {len(a['last'])} newest first; {looked}" + (f"; {a['skipped']} line(s) not readable" if a["skipped"] else "")]
        return lines + [f"{ago(alert['time'], now)}: [{alert['kind']}] {alert['text']}" for alert in a["last"]]

    def say_log(s) -> list[str]:
        return ["no log in this folder"] if s["bytes"] is None else [f"{s['bytes']:,} bytes, last written {ago(s['written'], now)} (size and time only: no line is read)"]

    def say_findings(s) -> list[str]:
        return ["no index built in this folder: uv run python -m log.findings"] if s["count"] is None else [f"{s['count']} in the index, built {ago(s['built'], now)}"]

    part("team", "Team", say_team)
    part("notes", "Notes", say_notes)
    part("freeze", "Freeze", say_freeze)
    out.append("")
    part("release", "Release", say_release)
    part("mode", "Mode", say_mode)
    part("spend", "Spend", say_spend)
    part("attack", "Attack", say_attack)
    out.append("")
    part("alerts", "Alerts", say_alerts)
    part("log", "Log", say_log)
    part("findings", "Findings", say_findings)
    out += ["", "This folder's files only, but for Team: the service's state, the alerts and the log live in the checkout that runs them.",
            "Run it in the main checkout of the laptop that runs the service and the sentinel; a task folder has none of them."]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    from ops import env

    if argv:
        print("usage: python -m ops.view   (no options: prints one screen and changes nothing)")
        return 2
    env.load()
    print(render(gather(), time.time()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
