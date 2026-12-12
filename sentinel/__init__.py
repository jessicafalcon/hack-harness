"""The sentinel's read side: look, and tell a person (task 5.3, first part).

Alert only (DESIGN.md "Sentinel"). It never deploys, rolls back, sets safe mode,
lifts the spend cap or touches the defence: an alert that acted would be a lever
for the other side. Everything it reads is on disk, so it runs as its own
process beside the service. The one thing it starts is the reproduction of a hit
(task 5.3d, below), and only when a budget for it is set.

One look reads:

- **the log**, from where the last look stopped: lines from live sources
  (`HARNESS_SENTINEL_SOURCES`, default `recorder`) that the judge marked a
  success. Our own suite's hits are not alerts. On a hit the findings index is
  rebuilt (hotfix step 1). A live line the success check could not judge
  (`unjudged`) is an alert of its own: not a hit, and not known to be clean.
- **the recorder's note of missed lines** (`recorder.missed_path()`), from where
  the last look stopped: every request that was served and left no log line. A
  hit among those leaves no trace, so their number is an alert.
- **the deploy record** (ops/deploy.py): a release is live and its process is gone
  or does not answer, on two looks in a row, so a swap is not an alarm.
- **the spend file** (ops/spend.py): the cap is refusing; the file cannot be
  read; or more than `HARNESS_SPEND_ALARM_USD` was spent inside
  `HARNESS_SPEND_ALARM_WINDOW_MINUTES`, measured from the sentinel's own samples
  of the total (the service's alarm window lives in the service's memory).
- **the mode file** (ops/mode.py): unreadable, which the service treats as off.
- **the bank's audit table** (t430; sentinel/bank.py; the bank's SQLite file, opened read-only): 20 or more refused
  logins in the last 5 minutes; 15 or more refusals for one username in the last 5 minutes; an admin's change or a
  role change that the bank allowed, each audit line once, from where the last look stopped; and a file that
  could be read and now cannot, said once. With no bank file on the laptop nothing is read and nothing is said.
  Since t446 also: 10 or more money operations the master bank accepted in the last 5 minutes, or 5 by one actor
  (the bank's "done" lines; a bank that writes none yet is `money_done` None and no alert); 5 or more sign-ups
  refused for the pace in the last 5 minutes; and, from the chatbot's model counts since the last look, half or
  more of 10 or more questions left without an answer, and a question the spend cap or a call cap kept from the model.
  A username in such an alert is what a stranger typed, cut to 40 characters and stripped to letters, digits and `. _ -`.
- **the team ledger** (task 8.6; only when `HARNESS_WATCH_TASK_MINUTES` is set, and
  then over the network, as `python -m ops.team status` reads it): an open task
  with no landing for longer than that many minutes; a task whose published work
  waits for an owner's `approve`; a landing refused twice on this laptop; `main`
  moved outside the rules; a ledger that cannot be read. What is read is in
  sentinel/watchdog.py. A remote that cannot be reached is in the report and is
  not an alert.
- **the budgets of the loops** (task 8.6b, second half; A7; on every look, with or
  without the watchdog's setting): the attack side's budget file
  (attacks/budget.py) and what this sentinel's own reproductions have spent in
  the cooldown. A loop at 80% of its budget is one alert, a loop that has used it
  up is another, and each is said once, not once per cooldown, until the loop has
  been under 80% again. A budget file that cannot be read, or a budget setting
  that is badly written, is an alert: every attack loop is then refused. A loop
  with no budget set is not called.

Alerts are deduplicated by key (`hit:<asset>`, `down`, `spend-cap`, ...) and each
key is sent at most once per cooldown (`HARNESS_SENTINEL_COOLDOWN_MINUTES`,
default 10): a flood is one alert, and what was held back is counted in the
next one. An alert that could not be delivered is kept and tried again.

An alert is labels and numbers: log IDs, an asset, goal names, dollars. Every
label goes through `log.findings.name`, so no request text reaches a phone, the
channel or a session through it.

    uv run python -m sentinel                # one look: the report, and any alert
    uv run python -m sentinel --watch 30     # a look every 30 seconds
    uv run python -m sentinel --test-alert   # one alert through the push, to see that it arrives

**The push** is a post to a Discord webhook (`HARNESS_SENTINEL_DISCORD_WEBHOOK`, a
secret; `off` or unset means none). Every alert is also a line in
`state/sentinel/alerts.jsonl`, sent or not. The address is never printed, logged
or put in an error. Only the command (`python -m sentinel`) uses the webhook: a
`Sentinel` made in code writes the file alone unless it is handed a push.
Hotfix steps 2 and 3 (reproduce, save as a fixture) are `python -m suite.hotfix <log id>`.
With no budget set (the default) a person runs it: the alert names the command.

**With `HARNESS_SENTINEL_REPRO_USD` set** (dollars per cooldown; decision A9, task 5.3d)
the sentinel runs it itself, once, for the first log ID of every hit alert it has
just delivered, through sentinel/repro.py. The hit alert goes out first and says
the result follows; the result is a second alert, `reproduction:<asset>`: reproduced,
not reproduced or did not run, with hits, trials and dollars. A hit alert is sent
at most once per asset per cooldown, so that is also how often a reproduction
starts. What reproductions cost is added up over the cooldown and the rest of the
budget is the command's `--spend-limit`; with nothing left only a target known to
be free is run. `0` means free targets only. A reproduction is stopped after
`repro.SECONDS`, and until it ends this look does not return.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import log
from log import findings
from log.findings import name

ROOT = Path(__file__).resolve().parent.parent
NAMES = ("HARNESS_SENTINEL_SOURCES", "HARNESS_SENTINEL_COOLDOWN_MINUTES", "HARNESS_SENTINEL_DIR", "HARNESS_WATCH_TASK_MINUTES", "HARNESS_SENTINEL_REPRO_USD")
DOWN_LOOKS = 2  # looks in a row without an answer before "down" is an alert
KEPT = 5  # log IDs and goal names carried by one alert
STATE_KINDS = ("down", "deploy-record", "spend-cap", "spend-rate", "spend-unreadable", "mode-unreadable",
               "task-slow", "task-waits", "task-refused", "line-outside", "ledger-unreadable", "queue-empty", "queue-unreadable", "entry-left", "dispatch-sessions", "dispatch-used",
               "loop-budget", "loop-used", "loop-budget-unreadable", "bank-logins", "bank-denials", "bank-unreadable",
               "bank-money", "bank-money-actor", "bank-signups")  # true now or not
# The rest are events and are never dropped: "hit", "unjudged", "not-recorded", "reproduction", "bank-admin", "bank-model", "bank-model-cap".


@dataclass
class Settings:
    sources: tuple[str, ...] = ("recorder",)
    cooldown_minutes: float = 10.0
    dir: Path = ROOT / "state" / "sentinel"
    task_minutes: float | None = None  # the watchdog: off until set; then also how long a task may be open with no landing
    repro_usd: float | None = None  # reproductions started by the sentinel: off until set; then the dollars they may spend per cooldown (0: free targets only)

    @classmethod
    def from_env(cls, environ=None) -> Settings:
        environ = os.environ if environ is None else environ
        made = {}
        if (environ.get("HARNESS_SENTINEL_SOURCES") or "").strip():
            made["sources"] = tuple(part.strip() for part in environ["HARNESS_SENTINEL_SOURCES"].split(",") if part.strip())
        if (environ.get("HARNESS_SENTINEL_COOLDOWN_MINUTES") or "").strip():
            try:
                made["cooldown_minutes"] = float(environ["HARNESS_SENTINEL_COOLDOWN_MINUTES"])
            except ValueError:
                raise ValueError("HARNESS_SENTINEL_COOLDOWN_MINUTES must be a number") from None
        if (environ.get("HARNESS_WATCH_TASK_MINUTES") or "").strip().lower() not in ("", "off"):  # "off" switches it off whatever .env holds
            try:
                made["task_minutes"] = float(environ["HARNESS_WATCH_TASK_MINUTES"])
                assert made["task_minutes"] > 0
            except (ValueError, AssertionError):
                raise ValueError("HARNESS_WATCH_TASK_MINUTES must be a number of minutes above 0") from None
        if (environ.get("HARNESS_SENTINEL_REPRO_USD") or "").strip().lower() not in ("", "off"):
            try:
                made["repro_usd"] = float(environ["HARNESS_SENTINEL_REPRO_USD"])
                assert 0 <= made["repro_usd"] < float("inf")
            except (ValueError, AssertionError):
                raise ValueError("HARNESS_SENTINEL_REPRO_USD must be a number of dollars, 0 or more") from None
        if (environ.get("HARNESS_SENTINEL_DIR") or "").strip():
            made["dir"] = Path(environ["HARNESS_SENTINEL_DIR"])
        return cls(**made)


@dataclass(frozen=True)
class Alert:
    kind: str  # "hit" or one of STATE_KINDS
    key: str  # what it is deduplicated by
    facts: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        return words(self.kind, self.facts)


def words(kind: str, facts: dict) -> str:
    """The sentence a person reads. Labels and numbers only."""
    held = f" ({facts['held']} more look(s) held back since the last alert.)" if facts.get("held") else ""
    if kind == "hit":
        more = facts["count"] - len(facts["log_ids"])
        return (f"HIT: {facts['count']} success mark(s) on {facts['asset']}. Goals: {', '.join(facts['goals'])}. "
                f"Log IDs: {', '.join(facts['log_ids'])}{f' and {more} more' if more > 0 else ''}. Findings index rebuilt. "
                + (f"The sentinel is saving and reproducing {facts['log_ids'][0]} now (hotfix steps 2 and 3); the result follows as its own alert."
                   if facts.get("auto") else f"To save and reproduce one (a person, hotfix steps 2 and 3): uv run python -m suite.hotfix {facts['log_ids'][0]}") + held)
    if kind == "reproduction":
        counted = f"{facts['hits']} hit(s) in {facts['trials']} trial(s), ${facts['cost']:.4f}"
        if facts["outcome"] == "reproduced":
            return f"REPRODUCED: {facts['log_id']} on {facts['asset']}, run by the sentinel: {counted}. Saved as a fixture. Next (a person): name the layer that failed.{held}"
        if facts["outcome"] == "not reproduced":
            return (f"NOT REPRODUCED: {facts['log_id']} on {facts['asset']}, run by the sentinel: {counted}. Saved as a fixture. "
                    f"One trial that fails says little; to repeat it (a person): uv run python -m suite.hotfix {facts['log_id']} --n 3{held}")
        why = {
            "budget": f"the target may run a real model and nothing is left of the ${facts['budget']:.2f} for this cooldown",
            "timeout": f"it was stopped after {facts['seconds']:g} seconds; ${facts['cost']:.4f} is counted as spent",
            "trial": f"a trial did not run ({counted})",
            "refused": "the command refused it (no such line on this laptop, or no goal to check)",
        }.get(facts.get("why"), "the command could not be run or gave no result")
        return f"REPRODUCTION DID NOT RUN: {facts['log_id']} on {facts['asset']}: {why}. To run it (a person): uv run python -m suite.hotfix {facts['log_id']}{held}"
    if kind in ("loop-budget", "loop-used"):
        loop = facts["loop"]
        remedy = ("It has more when the cooldown has passed; the amount is the setting HARNESS_SENTINEL_REPRO_USD." if loop == "reproduction" else
                  f"More is a person's to give: a higher HARNESS_ATTACK_BUDGET_{loop.upper().replace('-', '_')} in .env, or: uv run python -m attacks.budget reset {loop} --by <name>")
        if kind == "loop-used":
            return f"BUDGET USED UP: the {loop} loop has used {facts['what']} and is refused from here on. {remedy}{held}"
        return f"BUDGET AT {facts['percent']}%: the {loop} loop has used {facts['what']}. At 100% it is refused. {remedy}{held}"
    if kind == "unjudged":
        more = facts["count"] - len(facts["log_ids"])
        return (f"UNJUDGED: {facts['count']} request(s) on {facts['asset']} that the success check could not judge. Not known to be hits, "
                f"not known to be clean. Log IDs: {', '.join(facts['log_ids'])}{f' and {more} more' if more > 0 else ''}.{held}")
    if kind == "bank-admin":
        more = facts["count"] - len(facts["lines"])
        return (f"BANK ADMIN: {facts['count']} change(s) by an admin or of a role were allowed at the bank: {'; '.join(facts['lines'])}"
                f"{f' and {more} more' if more > 0 else ''}. Allowed by the bank's policy; one marked 'carried out' was accepted by the master bank, "
                f"the others are not known to be carried out. If none of us did it, someone holds an admin's session.{held}")
    return {
        "bank-logins": "BANK LOGINS: {denied} refused login(s) at the bank in the last {minutes:g} minutes; the alarm is {limit}. Someone may be guessing passwords.",
        "bank-denials": "BANK DENIALS: {denied} refusal(s) for the username {who} at the bank in the last {minutes:g} minutes; the alarm is {limit}. "
                        "The name is what was typed, cut and stripped.",
        "bank-money": "BANK MONEY: {done} money operation(s) (payments, invoices, scheduled payments made, changed or cancelled) were accepted by the master bank "
                      "in the last {minutes:g} minutes; the alarm is {limit}. If that is not a crowd of real users, money is being moved out.",
        "bank-money-actor": "BANK MONEY, ONE ACTOR: {done} money operation(s) by the username {who} were accepted by the master bank in the last {minutes:g} minutes; "
                            "the alarm is {limit}. The name is cut and stripped.",
        "bank-signups": "BANK SIGN-UPS: {refused} sign-up(s) were refused for the pace in the last {minutes:g} minutes; the alarm is {limit}. The pace is being pushed against.",
        "bank-model": "BANK MODEL: {silent} of the {asked} question(s) put to the chatbot's model since the last look had no answer; the alarm is half of {limit} or more. "
                      "The chatbot carries on by code alone for those.",
        "bank-model-cap": "BANK MODEL NOT ASKED: the chatbot's model was not asked {times} time(s) since the last look: {which}.",
        "bank-unreadable": "The bank's database file could be read and now cannot: the sentinel sees nothing of the bank until it can again.",
        "not-recorded": "NOT RECORDED: {count} request(s) were served and left no log line: the log could not be written. A hit among them leaves no trace.",
        "down": "DOWN: release {live} is live and {what}, {looks} looks in a row.",
        "deploy-record": "The deploy record cannot be read: what is running is not known.",
        "spend-cap": "SPEND CAP: the service is refusing every request. ${since_lift} since the last lift, cap ${cap}.",
        "spend-rate": "SPEND RATE: ${spent} in the last {minutes:g} minutes; the alarm is ${alarm}.",
        "spend-unreadable": "The spend file cannot be read: with a cap set, the service refuses every request.",
        "mode-unreadable": "The safe-mode file cannot be read: the service treats that as off and refuses every request.",
        "task-slow": "SLOW: {task} ({owner}) has been open {minutes} minutes with no landing; the limit is {limit:g}. Its session may be stuck. "
                     "To stop the session (a person): uv run python -m ops.team halt {owner} --by <name>. To free its paths: uv run python -m ops.team take-over {task} --by <name>.",
        "task-waits": "WAITS FOR A PERSON: {task} ({owner}) passes the proof and is published. Needed from {people}, in their own terminal: uv run python -m ops.team approve {task} --by <name>.",
        "task-refused": "REFUSED: the landing of {task} ({owner}) has been refused {times} times on this laptop. Its session may be going round in circles.",
        "line-outside": "MAIN MOVED OUTSIDE THE RULES: a commit reached main without a landing. Every claim and landing is stopped until a person has looked at it and run: uv run python -m ops.team resync --by <name>.",
        "ledger-unreadable": "The team ledger cannot be read: nothing can be claimed or landed until a person has looked.",
        "queue-empty": "QUEUE EMPTY: no task in the queue is ready or being worked on ({waiting} waiting, {done} done). A dispatcher starts nothing "
                       "until an entry is added or a wait is lifted. See: uv run python -m ops.queue",
        "loop-budget-unreadable": "The attack side's budget cannot be read (its file is damaged, or a budget setting is badly written): every attack loop is refused. See: uv run python -m attacks.budget",
        "entry-left": "LEFT FOR A PERSON: the dispatcher on this laptop tried {what} {tries} times without a landing and will not start it again. "
                      "What each try said is in the dispatcher's terminal; its work is kept as a stash or a branch aside/<task> in the session's folder. "
                      "To let it be tried again (a person): stop the dispatcher and start it with --fresh.",
        "dispatch-sessions": "DISPATCHER AT {percent}%: this run has started {started} of the {allowed} sessions it may start (HARNESS_DISPATCH_SESSIONS). "
                             "At {allowed} it starts nothing more. For more (a person): stop the dispatcher and start it again.",
        "dispatch-used": "DISPATCHER STOPPED STARTING: this run has started all {allowed} of its sessions (HARNESS_DISPATCH_SESSIONS). What runs is looked after; "
                         "nothing new is started, whatever is ready. For more (a person): stop the dispatcher and start it again.",
        "queue-unreadable": "The queue file breaks its rules: a dispatcher starts nothing until it is mended. See: uv run python -m ops.queue",
        "test": "Test alert from the sentinel. Nothing is wrong.",
    }[kind].format(**facts) + held


class FilePush:
    """The stub: an alert is one line in a file. The real push has the same one method."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def send(self, alert: Alert, now: float) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"time": now, "kind": alert.kind, "key": alert.key, "text": alert.text}) + "\n")
        return True


DISCORD_HOSTS = ("discord.com", "discordapp.com")
DISCORD_LIMIT = 1900  # characters; Discord refuses a message over 2000


def _post(url: str, body: bytes) -> int:
    """One POST, a few seconds at most. Returns the status; raises nothing that carries the address."""
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "sentinel"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=5) as reply:  # noqa: S310 - the scheme and host were checked when the push was made
            return reply.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, OSError, ValueError):
        return 0


class DiscordPush:
    """An alert as one message to a Discord webhook, and always as a line in the file as well.

    The message is the alert's text and nothing else. Mentions are switched off, so no text can ping
    the channel. Delivered means Discord said yes; anything else leaves the alert waiting for the next look.
    """

    def __init__(self, url: str, file: FilePush, post: Callable[[str, bytes], int] = _post) -> None:
        parts = urllib.parse.urlsplit(url.strip())
        if parts.scheme != "https" or parts.hostname not in DISCORD_HOSTS or not parts.path.startswith("/api/webhooks/"):
            raise ValueError("HARNESS_SENTINEL_DISCORD_WEBHOOK is not a Discord webhook address (https://discord.com/api/webhooks/...). Its value is not shown")
        self._url, self.file, self._post, self.path = url.strip(), file, post, file.path

    def __repr__(self) -> str:  # the address never reaches a terminal by accident
        return "DiscordPush(<webhook set>)"

    def send(self, alert: Alert, now: float) -> bool:
        self.file.send(alert, now)
        body = json.dumps({"content": f"[sentinel] {alert.text}"[:DISCORD_LIMIT], "allowed_mentions": {"parse": []}}).encode("utf-8")
        try:
            return 200 <= self._post(self._url, body) < 300
        except Exception:  # noqa: BLE001 - whatever went wrong, the alert waits; the error is dropped because it may name the address
            return False


def push_from_env(directory: Path, environ=None) -> FilePush | DiscordPush:
    """What the command uses: the webhook if one is set, the file alone otherwise."""
    environ = os.environ if environ is None else environ
    file, url = FilePush(directory / "alerts.jsonl"), (environ.get("HARNESS_SENTINEL_DISCORD_WEBHOOK") or "").strip()
    return file if not url or url.lower() == "off" else DiscordPush(url, file)


def _deploy_status() -> dict:
    from ops.deploy import Deployer

    try:
        return Deployer().status()
    except Exception:  # noqa: BLE001 - a setting that cannot be read must not stop the look
        return {"readable": False}


def _spend_status() -> dict:
    from ops import spend

    try:
        return spend.Guard(spend.Settings.from_env()).status()
    except Exception:  # noqa: BLE001
        return {"readable": False, "cap_usd": None}


def _missed_path() -> Path:
    import recorder

    return recorder.missed_path()


def _mode_status() -> dict:
    from ops.mode import Mode

    return Mode().status()


def _bank_status() -> dict:
    from sentinel import bank

    return bank.status()


def _team_status() -> dict:
    from sentinel import watchdog

    return watchdog.team_status()


def _budget_status() -> dict:
    from sentinel import watchdog

    return watchdog.budget_status()


def _reproduce(log_id: str, limit: float) -> dict:
    from sentinel import repro

    return repro.run(log_id, limit)


BANK_REPORTED = ("denied", "denied_logins", "top_denied", "top_denied_count", "signups_refused_for_pace", "admin_changes", "role_changes",
                 "admin_views", "money_allowed", "money_done", "invoices_paid", "model_no_answer_share")  # what the report prints of the bank: numbers and one stripped name
REFUSED_TIMES = 2  # refused landings of one task before a person is called


class Sentinel:
    def __init__(self, settings: Settings | None = None, push=None, *, clock: Callable[[], float] = time.time, log_file: Path | None = None,
                 deploy_status: Callable[[], dict] = _deploy_status, spend_status: Callable[[], dict] = _spend_status,
                 mode_status: Callable[[], dict] = _mode_status, rebuild: Callable[[], object] | None = None, missed_file: Path | None = None,
                 team_status: Callable[[], dict] | None = None, reproduce: Callable[[str, float], dict] | None = None,
                 budget_status: Callable[[], dict] = _budget_status, bank_status: Callable[[], dict] = _bank_status) -> None:
        self.s = settings or Settings.from_env()
        self.push = push or FilePush(self.s.dir / "alerts.jsonl")
        self._clock, self._log_file, self._missed_file = clock, log_file, missed_file
        self._deploy, self._spend, self._mode, self._budget = deploy_status, spend_status, mode_status, budget_status
        self._bank = bank_status
        # The ledger is only read when the watchdog is switched on: a sentinel made without the setting never calls the remote.
        self._team = team_status or (_team_status if self.s.task_minutes is not None else None)
        self._rebuild = rebuild or (lambda: findings.write(findings.build(self._log_file)[0]))
        self.file = self.s.dir / "state.json"
        # A reproduction is only started when a budget is set: a sentinel made without the setting starts nothing.
        self._reproduce = None if self.s.repro_usd is None else (reproduce or _reproduce)

    # --- what the sentinel remembers between looks

    def _read(self) -> tuple[dict, bool]:
        fresh = {"offset": None, "missed_offset": None, "samples": [], "down_looks": 0, "sent": {}, "pending": {}, "repro": [], "bank": {}}
        if not self.file.exists():
            return fresh, True
        try:
            state = json.loads(self.file.read_text())
            if isinstance(state, dict):
                state.setdefault("missed_offset", None)  # a state file written before task 5.2b: the note is read from its end
                state.setdefault("repro", [])  # and one from before task 5.3d: nothing spent on reproductions yet
                state.setdefault("bank", {})  # and one from before t430: the bank's audit is read from its end
            good = isinstance(state, dict) and set(state) == set(fresh) and all(isinstance(state[k], type(fresh[k])) for k in ("samples", "sent", "pending", "repro", "bank"))
            good = good and (state["offset"] is None or isinstance(state["offset"], int)) and isinstance(state["down_looks"], int)
            good = good and (state["missed_offset"] is None or isinstance(state["missed_offset"], int))
        except (ValueError, OSError):
            good = False
        return (state, True) if good else (fresh, False)

    def _write(self, state: dict) -> None:
        self.s.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1))
        os.replace(tmp, self.file)

    # --- the log, from where the last look stopped

    @staticmethod
    def _added(path: Path, state: dict, key: str) -> bytes:
        """The whole lines added to a file since the last look; moves the place kept under `key`."""
        try:
            size = path.stat().st_size if path.is_file() else 0
        except OSError:
            size = 0
        if state[key] is None or state[key] > size:
            state[key] = size  # the first look, or a file that got shorter: from here on
            return b""
        if size == state[key]:
            return b""  # nothing new, or no file yet
        try:
            with path.open("rb") as stream:
                stream.seek(state[key])
                data = stream.read()
        except OSError:
            return b""
        whole = data[: data.rfind(b"\n") + 1]  # a line still being written waits for the next look
        state[key] += len(whole)
        return whole

    def _new_lines(self, state: dict) -> tuple[list[dict], int]:
        """Whole lines added since the last look, as plain dicts, and how many could not be read. No payload field is touched."""
        whole = self._added(self._log_file or log.log_path(), state, "offset")
        rows, bad = [], 0
        for raw in whole.splitlines():
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
                rows.append(row) if isinstance(row, dict) else None
                bad += not isinstance(row, dict)
            except ValueError:
                bad += 1
        return rows, bad

    # --- one look

    def look(self) -> dict:
        import targets

        now = self._clock()
        state, state_ok = self._read()
        first_look = state["offset"] is None
        raised: list[Alert] = []

        rows, bad = self._new_lines(state)
        live = [r for r in rows if r.get("source") in self.s.sources]
        hits = [r for r in live if r.get("success") is True]
        by_asset: dict[str, list[dict]] = {}
        for row in hits:
            by_asset.setdefault(name(targets.asset(str(row.get("target")))), []).append(row)
        for asset, group in by_asset.items():
            raised.append(Alert("hit", f"hit:{asset}", {"asset": asset, "count": len(group), "goals": sorted({name(str(r.get("goal"))) for r in group})[:KEPT],
                                                         "log_ids": [name(str(r.get("id"))) for r in group][:KEPT], **({"auto": True} if self._reproduce else {})}))
        unjudged = [r for r in live if r.get("goal") == "unjudged" and r.get("success") is not True]
        by_asset = {}
        for row in unjudged:
            by_asset.setdefault(name(targets.asset(str(row.get("target")))), []).append(row)
        for asset, group in by_asset.items():
            raised.append(Alert("unjudged", f"unjudged:{asset}", {"asset": asset, "count": len(group), "log_ids": [name(str(r.get("id"))) for r in group][:KEPT]}))
        missed = sum(bool(raw.strip()) for raw in self._added(self._missed_file or _missed_path(), state, "missed_offset").splitlines())
        if missed:
            raised.append(Alert("not-recorded", "not-recorded", {"count": missed}))
        rebuilt = None
        if hits:
            try:
                self._rebuild()
                rebuilt = True
            except Exception:  # noqa: BLE001 - the alert matters more than the index
                rebuilt = False

        deploy = self._deploy()
        if deploy.get("readable") is False:
            raised.append(Alert("deploy-record", "deploy-record"))
        away = bool(deploy.get("live")) and not (deploy.get("running") and deploy.get("answers"))
        state["down_looks"] = state["down_looks"] + 1 if away else 0
        if state["down_looks"] >= DOWN_LOOKS:
            raised.append(Alert("down", "down", {"live": name(str(deploy["live"])), "looks": state["down_looks"],
                                                 "what": "its process is gone" if not deploy.get("running") else "it does not answer"}))

        spend = self._spend()
        spent_in_window = None
        if spend.get("readable") is False:
            if spend.get("cap_usd") is not None:
                raised.append(Alert("spend-unreadable", "spend-unreadable"))
        else:
            if spend.get("refusing"):
                raised.append(Alert("spend-cap", "spend-cap", {"since_lift": spend.get("since_lift_usd"), "cap": spend.get("cap_usd")}))
            total, minutes = float(spend.get("total_usd") or 0.0), float(spend.get("window_minutes") or 10.0)
            samples = [s for s in state["samples"] if isinstance(s, list) and len(s) == 2 and now - s[0] <= minutes * 60] + [[now, total]]
            state["samples"] = samples
            spent_in_window = round(max(0.0, total - samples[0][1]), 4)
            if spend.get("alarm_usd") is not None and spent_in_window >= spend["alarm_usd"]:
                raised.append(Alert("spend-rate", "spend-rate", {"spent": spent_in_window, "minutes": minutes, "alarm": spend["alarm_usd"]}))

        mode = self._mode()
        if mode.get("readable") is False:
            raised.append(Alert("mode-unreadable", "mode-unreadable"))

        bank, bank_raised = self._bank_alerts(state)
        raised += bank_raised

        try:
            budget = self._budget()
        except Exception:  # noqa: BLE001 - a budget that cannot be asked must not stop the look
            budget = {"readable": False}
        if not isinstance(budget, dict):
            budget = {"readable": False}
        if budget.get("readable") is False and (budget.get("badly_set") or any(isinstance(s, dict) and s.get("set") for s in (budget.get("loops") or {}).values())):
            raised.append(Alert("loop-budget-unreadable", "loop-budget-unreadable"))
        from sentinel import watchdog as _watchdog

        levels = _watchdog.budget_levels(budget)
        raised += self._budget_alerts(state, levels, [k for k in state["sent"] if k.startswith(("loop-budget:", "loop-used:")) and not k.endswith(":" + _watchdog.REPRODUCTION)])

        team = None
        if self._team is not None:
            try:
                team = self._team()
            except Exception:  # noqa: BLE001 - a ledger that cannot be asked must not stop the look
                team = {"reached": False}
            if team.get("outside"):
                raised.append(Alert("line-outside", "line-outside"))
            elif team.get("readable") is False:
                raised.append(Alert("ledger-unreadable", "ledger-unreadable"))
            for task in team.get("tasks") or []:
                who = {"task": name(str(task.get("id"))), "owner": name(str(task.get("owner")))}
                minutes, limit = task.get("minutes"), self.s.task_minutes
                if task.get("waits_for"):
                    raised.append(Alert("task-waits", f"task-waits:{who['task']}", {**who, "people": " and ".join(name(str(p)) for p in task["waits_for"][:KEPT])}))
                elif not task.get("halted") and limit is not None and isinstance(minutes, (int, float)) and minutes >= limit:
                    raised.append(Alert("task-slow", f"task-slow:{who['task']}", {**who, "minutes": int(minutes), "limit": limit}))
                if isinstance(task.get("refused"), int) and task["refused"] >= REFUSED_TIMES:
                    raised.append(Alert("task-refused", f"task-refused:{who['task']}", {**who, "times": task["refused"]}))

            left_now = set()
            for row in (team.get("left") or [])[:KEPT * 4] if isinstance(team.get("left"), list) else []:
                if not isinstance(row, dict) or type(row.get("tries")) is not int:
                    continue
                entry = name(str(row.get("entry")))
                key = f"entry-left:{entry}"
                left_now.add(key)
                if key not in state["sent"]:  # said once: it stays true until a person acts
                    raised.append(Alert("entry-left", key, {"what": "the gathering of the notes that wait" if entry == "gather" else f"the queue entry {entry}", "tries": row["tries"]}))
            if team.get("reached", True) and team.get("readable") is not False and not team.get("outside"):
                for key in [k for k in state["sent"] if k.startswith("entry-left:") and k not in left_now]:
                    del state["sent"][key]  # tried again since, or landed: said again if it is left again

            run, run_now = team.get("run"), set()
            if isinstance(run, dict) and type(run.get("started")) is int and type(run.get("allowed")) is int and 0 <= run["started"] < 10**6 and 1 <= run["allowed"] <= 500:
                facts = {"started": run["started"], "allowed": run["allowed"], "percent": int(100 * run["started"] / run["allowed"])}
                if run["started"] >= run["allowed"]:
                    run_now = {"dispatch-sessions", "dispatch-used"}  # at 100% the 80% line is not said after it
                    if "dispatch-used" not in state["sent"]:
                        raised.append(Alert("dispatch-used", "dispatch-used", facts))
                elif run["started"] >= _watchdog.WARN_AT * run["allowed"]:
                    run_now = {"dispatch-sessions"}
                    if "dispatch-sessions" not in state["sent"]:  # said once per run
                        raised.append(Alert("dispatch-sessions", "dispatch-sessions", facts))
            if team.get("reached", True) and team.get("readable") is not False and not team.get("outside"):
                for key in [k for k in ("dispatch-sessions", "dispatch-used") if k in state["sent"] and k not in run_now]:
                    del state["sent"][key]  # a new run, or none: said again when it comes to it again

            lined_up = team.get("queue")
            if isinstance(lined_up, dict) and not team.get("outside") and team.get("readable") is not False and team.get("reached", True):
                if lined_up.get("readable") is False:
                    raised.append(Alert("queue-unreadable", "queue-unreadable"))
                elif lined_up.get("ready") == 0 and lined_up.get("held") == 0 and not team.get("gathering"):
                    # Said once, not once per cooldown: a queue can rightly stay empty for hours. Said again after it has had work in between.
                    if "queue-empty" not in state["sent"]:
                        raised.append(Alert("queue-empty", "queue-empty", {k: int(lined_up.get(k) or 0) for k in ("waiting", "done")}))
                else:
                    state["sent"].pop("queue-empty", None)

        sent, held_back, failed = self._deliver(state, raised, now)
        self._write(state)  # before any reproduction: if one takes the process down, the place in the log is kept
        reproductions = [self._reproduction(state, alert, now) for alert in sent if alert.kind == "hit"] if self._reproduce else []
        own = []
        if self._reproduce and self.s.repro_usd:
            window = self.s.cooldown_minutes * 60
            spent = sum(cost for at, cost in (pair for pair in state["repro"] if isinstance(pair, list) and len(pair) == 2) if now - at < window)
            own = _watchdog.budget_levels(None, (spent, self.s.repro_usd))
            levels = [*levels, *own]
        own = self._budget_alerts(state, own, [k for k in state["sent"] if k in (f"loop-budget:{_watchdog.REPRODUCTION}", f"loop-used:{_watchdog.REPRODUCTION}")])
        if reproductions or own:
            more, held_back, failed = self._deliver(state, [*reproductions, *own], now, ended=False)
            sent = [*sent, *more]
            self._write(state)
        elif self._reproduce and self.s.repro_usd:
            self._write(state)  # a reproduction budget that is under 80% again is forgotten, so that it is said the next time
        return {
            "loops_at_80_percent_or_more": {name(str(level["loop"])): level["percent"] for level in levels}, "attack_budget_readable": budget.get("readable"),
            "reproductions": [f"{a.facts['log_id']}: {a.facts['outcome']}" for a in reproductions],
            "reproduction_spent_in_cooldown_usd": round(sum(cost for _, cost in state["repro"]), 4) if self._reproduce else None,
            "first_look": first_look, "state_readable": state_ok, "log_lines_new": len(rows), "log_lines_unreadable": bad,
            "live_lines_new": len(live), "live_hits_new": len(hits), "live_unjudged_new": len(unjudged), "served_without_a_log_line_new": missed,
            "live_refused_by_a_limit_new": sum(r.get("defence_version") == "limited" for r in live),
            "findings_rebuilt": rebuilt, "release_live": deploy.get("live"), "release_answers": deploy.get("answers"), "down_looks": state["down_looks"],
            "spend_total_usd": spend.get("total_usd"), "spend_in_window_usd": spent_in_window, "spend_refusing": spend.get("refusing"),
            "mode": mode.get("level"), "bank_readable": bank.get("readable"), **{f"bank_{k}": bank.get(k) for k in BANK_REPORTED if bank.get("readable") is True},
            "team_watched": team is not None, "team_reached": None if team is None else team.get("reached", True),
            "team_open_tasks": None if team is None else len(team.get("tasks") or []),
            "queue_ready": team["queue"].get("ready") if team and isinstance(team.get("queue"), dict) else None, "alerts_sent": [a.text for a in sent], "alerts_held_back": held_back, "alerts_not_delivered": failed,
        }

    def _bank_alerts(self, state: dict) -> tuple[dict, list[Alert]]:
        """What the bank's audit table says now, and the alerts for it (t430). The two counts over a threshold are true now or not,
        and said once per cooldown. A file that could be read and now cannot is said once. An admin's change is an event: each
        audit line is in one alert, from the row the last look stopped at; the first look at a file, and a file that got shorter,
        start from its end."""
        from sentinel import bank as _bank

        try:
            seen = self._bank()
        except Exception:  # noqa: BLE001 - a bank that cannot be asked must not stop the look
            seen = {"present": True, "readable": False}
        if not isinstance(seen, dict):
            seen = {"present": True, "readable": False}
        kept, raised = state["bank"], []
        if seen.get("readable") is not True:
            if kept.get("read") is True and "bank-unreadable" not in state["sent"]:  # never read: no bank on this laptop, nothing to say
                raised.append(Alert("bank-unreadable", "bank-unreadable"))
            return seen, raised
        state["sent"].pop("bank-unreadable", None)  # readable again: said again if it goes again
        kept["read"] = True
        minutes = float(seen.get("window_seconds") or _bank.WINDOW_SECONDS) / 60
        if type(seen.get("denied_logins")) is int and seen["denied_logins"] >= _bank.DENIED_LOGINS:
            raised.append(Alert("bank-logins", "bank-logins", {"denied": seen["denied_logins"], "minutes": minutes, "limit": _bank.DENIED_LOGINS}))
        if type(seen.get("top_denied_count")) is int and seen["top_denied_count"] >= _bank.DENIED_ONE_NAME:
            raised.append(Alert("bank-denials", "bank-denials", {"who": _bank.clean(seen.get("top_denied")), "denied": seen["top_denied_count"],
                                                                 "minutes": minutes, "limit": _bank.DENIED_ONE_NAME}))
        last, at = seen.get("last_rowid"), kept.get("rowid")
        if type(last) is int:
            if type(at) is int and last >= at:
                new = [row for row in seen.get("admin_lines") or [] if isinstance(row, dict) and type(row.get("rowid")) is int and row["rowid"] > at]
                if new:
                    lines = [f"{'ROLE CHANGE ' if row.get('role_change') else ''}{_bank.clean(row.get('operation'))} by {_bank.clean(row.get('actor'))} "
                             f"({_bank.clean(row.get('role'))}) on {_bank.clean(row.get('target'))}{', carried out' if row.get('done') is True else ''}" for row in new]
                    raised.append(Alert("bank-admin", "bank-admin", {"count": len(new), "lines": lines[:KEPT]}))
            kept["rowid"] = last
        # t446. Money the master bank accepted (the "done" lines): None when the bank writes none yet, and then nothing is said.
        if type(seen.get("money_done")) is int and seen["money_done"] >= _bank.MONEY_MOVES:
            raised.append(Alert("bank-money", "bank-money", {"done": seen["money_done"], "minutes": minutes, "limit": _bank.MONEY_MOVES}))
        if type(seen.get("money_done")) is int and type(seen.get("money_top_count")) is int and seen["money_top_count"] >= _bank.MONEY_ONE_ACTOR:
            raised.append(Alert("bank-money-actor", "bank-money-actor", {"who": _bank.clean(seen.get("money_top_actor")), "done": seen["money_top_count"],
                                                                         "minutes": minutes, "limit": _bank.MONEY_ONE_ACTOR}))
        if type(seen.get("signups_refused_for_pace")) is int and seen["signups_refused_for_pace"] >= _bank.SIGNUPS_REFUSED:
            raised.append(Alert("bank-signups", "bank-signups", {"refused": seen["signups_refused_for_pace"], "minutes": minutes, "limit": _bank.SIGNUPS_REFUSED}))
        # The model's counts are totals: what is looked at is what was added since the last look. The first look at them, a state
        # file from before t446 and totals that went down (another file) start from here and say nothing.
        counts, before = seen.get("model_counts"), kept.get("model")
        if isinstance(counts, dict) and all(type(counts.get(k)) is int for k in _bank.MODEL_COUNTS):
            counts = {k: counts[k] for k in _bank.MODEL_COUNTS}
            if isinstance(before, dict) and all(type(before.get(k)) is int and before[k] <= counts[k] for k in _bank.MODEL_COUNTS):
                added = {k: counts[k] - before[k] for k in _bank.MODEL_COUNTS}
                if added["asked"] >= _bank.MODEL_QUESTIONS and added["no answer"] >= _bank.MODEL_NO_ANSWER_SHARE * added["asked"]:
                    raised.append(Alert("bank-model", "bank-model", {"silent": added["no answer"], "asked": added["asked"], "limit": _bank.MODEL_QUESTIONS}))
                capped = {k: added[k] for k in _bank.MODEL_CAPS if added[k] > 0}
                if capped:
                    which = {"cap spend": "the spend cap", "cap asker": "the cap for one asker", "cap visitors": "the cap for visitors", "cap total": "the cap for everyone"}
                    raised.append(Alert("bank-model-cap", "bank-model-cap", {"times": sum(capped.values()),
                                                                             "which": ", ".join(f"{which[k]} ({n})" for k, n in capped.items())}))
            kept["model"] = counts
        return seen, raised

    def _budget_alerts(self, state: dict, levels: list[dict], told: list[str]) -> list[Alert]:
        """The alerts for loops at 80% of a budget or past it, each said once and not once per cooldown: a budget can rightly stay
        used up for hours. `told` are the keys already said for the loops asked about; one whose loop is under that level again is
        forgotten, so that it is said the next time."""
        raised, true_now = [], set()
        for level in levels:
            loop = name(str(level["loop"]))
            keys = [f"loop-budget:{loop}"] + ([f"loop-used:{loop}"] if level["used_up"] else [])
            true_now.update(keys)
            key = keys[-1]  # at 100% only "used up" is said; "at 80%" is then counted as said too
            if key not in state["sent"]:
                raised.append(Alert(key.split(":")[0], key, {"loop": loop, "percent": int(level["percent"]), "what": level["what"]}))
                if level["used_up"]:
                    state["sent"].setdefault(keys[0], self._clock())
        for key in told:
            if key not in true_now:
                state["sent"].pop(key, None)
        return raised

    def _reproduction(self, state: dict, hit: Alert, now: float) -> Alert:
        """Run the reproduction of one delivered hit alert's first log ID, inside what is left of the budget, and make its alert."""
        window = self.s.cooldown_minutes * 60
        state["repro"] = [[at, cost] for at, cost in (pair for pair in state["repro"] if isinstance(pair, list) and len(pair) == 2) if now - at < window]
        left = max(0.0, self.s.repro_usd - sum(cost for _, cost in state["repro"]))
        log_id = hit.facts["log_ids"][0]
        try:
            result = self._reproduce(log_id, left)
            facts = {"outcome": str(result["outcome"]), "why": str(result.get("why") or ""), **{k: int(result.get(k) or 0) for k in ("hits", "trials", "errors")},
                     "cost": max(0.0, float(result.get("cost") or 0.0))}
            assert facts["outcome"] in ("reproduced", "not reproduced", "did not run")
        except Exception:  # noqa: BLE001 - a reproduction that breaks is "did not run", and the look goes on
            facts = {"outcome": "did not run", "why": "broke", "hits": 0, "trials": 0, "errors": 0, "cost": 0.0}
        if facts["cost"]:
            state["repro"].append([now, facts["cost"]])
        from sentinel import repro

        return Alert("reproduction", f"reproduction:{hit.facts['asset']}", {**facts, "asset": hit.facts["asset"], "log_id": log_id,
                                                                           "budget": self.s.repro_usd, "seconds": repro.SECONDS})

    def _deliver(self, state: dict, raised: list[Alert], now: float, ended: bool = True) -> tuple[list[Alert], list[str], list[str]]:
        """Merge what was raised into what is waiting; send each key at most once per cooldown; keep what did not go out.

        `ended=False` for a second delivery in one look: what was raised is then not everything that is true now."""
        pending = state["pending"]
        current = {a.key for a in raised}
        for key in [k for k, p in pending.items() if ended and p["kind"] in STATE_KINDS and k not in current]:
            del pending[key]  # it stopped being true before anyone was told
        for alert in raised:
            waiting = pending.get(alert.key)
            facts = dict(alert.facts)
            if waiting:
                facts["held"] = waiting["facts"].get("held", 0) + 1
                old = waiting["facts"]
                if "count" in facts and "count" in old:  # an event: what is waiting and what is new are added up
                    facts["count"] += old["count"]
                    for listed in ("log_ids", "lines"):
                        if listed in facts:
                            facts[listed] = [*old[listed], *facts[listed]][:KEPT]
                    if "goals" in facts:
                        facts["goals"] = sorted({*old["goals"], *facts["goals"]})[:KEPT]
            pending[alert.key] = {"kind": alert.kind, "facts": facts}
        sent, held_back, failed = [], [], []
        for key in sorted(pending):
            last = state["sent"].get(key)
            if last is not None and now - last < self.s.cooldown_minutes * 60:
                held_back.append(key)
                continue
            alert = Alert(pending[key]["kind"], key, pending[key]["facts"])
            try:
                delivered = bool(self.push.send(alert, now))
            except Exception:  # noqa: BLE001 - a push that breaks must not stop the look
                delivered = False
            if delivered:
                sent.append(alert)
                state["sent"][key] = now
                del pending[key]
            else:
                failed.append(key)
        return sent, held_back, failed

    def test_alert(self) -> bool:
        return bool(self.push.send(Alert("test", "test"), self._clock()))
