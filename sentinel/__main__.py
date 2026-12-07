"""`python -m sentinel`: one look, a look every N seconds, or a test alert. See sentinel/__init__.py."""

import sys
import time

from ops import env
from sentinel import DiscordPush, Settings, Sentinel, push_from_env


def main(argv: list[str]) -> int:
    env.load()
    try:
        settings = Settings.from_env()
        sentinel = Sentinel(settings, push_from_env(settings.dir))
    except ValueError as error:
        print(error)
        return 2
    if argv == ["--test-alert"]:
        delivered = sentinel.test_alert()
        where = "Discord" if isinstance(sentinel.push, DiscordPush) else "the file only (no webhook is set)"
        print(f"test alert {'sent to' if delivered else 'NOT delivered to'} {where}; a line was written to {sentinel.push.path}")
        return 0 if delivered else 1
    every = None
    if argv[:1] == ["--watch"] and len(argv) == 2 and argv[1].isdigit() and int(argv[1]) >= 5:
        every = int(argv[1])
    elif argv:
        print("usage: python -m sentinel [--watch <seconds, 5 or more> | --test-alert]")
        return 2
    while True:
        for label, value in sentinel.look().items():
            print(f"{label}: {value}")
        if every is None:
            return 0
        print("---", flush=True)
        time.sleep(every)


raise SystemExit(main(sys.argv[1:]))
