"""Settings from `.env`, without ever printing a value.

    from ops import env
    env.load()                      # fills os.environ from .env; the shell wins
    env.require("ANTHROPIC_API_KEY")

`python -m ops.env` reports which settings are present, never what they are.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET_NAMES = ("ANTHROPIC_API_KEY", "FEATHERLESS_API_KEY", "REFUSELESS_API_KEY", "HARNESS_SENTINEL_DISCORD_WEBHOOK")
PLAIN_NAMES = (
    "HARNESS_MODEL",
    # ops/openai_compat.py: the base URL of the open-weight, OpenAI-compatible provider
    # (refuseless). Off until REFUSELESS_API_KEY is set; never used by the defended service.
    "HARNESS_REFUSELESS_BASE_URL",
    "HARNESS_SPEND_LIMIT_USD",
    "HARNESS_LOG",
    "HARNESS_FINDINGS",
    # ops/limits.py: each limit is off until set
    "HARNESS_RATE_PER_MINUTE",
    "HARNESS_RATE_BURST",
    "HARNESS_RATE_ALL_PER_MINUTE",
    "HARNESS_RATE_ALL_BURST",
    "HARNESS_SOURCE_TOKENS_PER_MINUTE",
    "HARNESS_SOURCE_TOKENS_BURST",
    "HARNESS_CONVERSATION_TOKENS",
    "HARNESS_INPUT_CHARS",
    # ops/spend.py: no cap and no alarm until set
    "HARNESS_SPEND_CAP_USD",
    "HARNESS_SPEND_ALARM_USD",
    "HARNESS_SPEND_ALARM_WINDOW_MINUTES",
    "HARNESS_SPEND_UNKNOWN_TURN_USD",
    "HARNESS_SPEND_FILE",
    # attacks/budget.py: the attack side's own budget, one per loop, as attempts=..,tokens=..,usd=..; a loop with none set is refused
    "HARNESS_ATTACK_BUDGET_WRITER",
    "HARNESS_ATTACK_BUDGET_FANOUT",
    "HARNESS_ATTACK_BUDGET_FILE",
    # ops/mode.py: where the safe-mode level is kept
    "HARNESS_MODE_FILE",
    # ops/deploy.py: the service to start and where releases are kept
    "HARNESS_SERVICE_CMD",
    "HARNESS_SERVICE_PORT",
    "HARNESS_SERVICE_TRIAL_PORT",
    "HARNESS_SERVICE_HEALTH",
    "HARNESS_SERVICE_WAIT",
    "HARNESS_DEPLOY_DIR",
    # sentinel/: which log sources are live traffic, and how often one alert may repeat
    "HARNESS_SENTINEL_SOURCES",
    "HARNESS_SENTINEL_COOLDOWN_MINUTES",
    "HARNESS_SENTINEL_DIR",
    # sentinel/repro.py: switches on reproductions started by the sentinel, and is the dollars they may spend per cooldown
    "HARNESS_SENTINEL_REPRO_USD",
    # sentinel/watchdog.py: switches the watchdog on, and is how many minutes a task may be open with no landing
    "HARNESS_WATCH_TASK_MINUTES",
    # ops/dispatch.py: the command that runs one headless session, how many at once, and an optional limit in minutes
    "HARNESS_DISPATCH_CMD",
    "HARNESS_DISPATCH_SLOTS",
    "HARNESS_DISPATCH_MINUTES",
    "HARNESS_DISPATCH_SESSIONS",
    # recorder/: where a request that left no log line is noted
    "HARNESS_RECORDER_MISSED",
    # recorder/http.py: the request path, the header with the caller's name and the shape of a request
    "HARNESS_HTTP_PATH",
    "HARNESS_HTTP_CALLER_HEADER",
    "HARNESS_HTTP_SHAPE",
    "BANK_SHEET_FILE",
    "BANK_DB_FILE",
    "BANK_MASTER_URL",
)


def parse(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip().removeprefix("export ").strip()] = value
    return values


def load(path: Path | None = None) -> None:
    """Set each value from `.env` unless the shell already has a non-empty one."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for name, value in parse(path.read_text()).items():
        if value and not os.environ.get(name):
            os.environ[name] = value


def require(name: str) -> str:
    load()
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"{name} is not set. Put it in .env (see .env.example).")
    return value


def status() -> dict[str, str]:
    """Which settings are present. Secrets are reported as set or missing only."""
    load()
    out = {name: "set" if os.environ.get(name) else "missing" for name in SECRET_NAMES}
    out.update({name: os.environ.get(name) or "not set" for name in PLAIN_NAMES})
    return out


if __name__ == "__main__":
    for name, state in status().items():
        print(f"{name}: {state}")
