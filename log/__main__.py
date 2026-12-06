"""The log from the command line.

    python -m log [N]          last N lines, without payloads (safe anywhere)
    python -m log reply <id>   the model's reply for one log line, for a person to read

`reply` prints payload, so it only works when a person runs it in their own
terminal. It refuses when its output is being captured by a program, which is
how a coding agent would see it (DESIGN.md, principle 6).
"""

import json
import sys

from log import get, read


def main(argv: list[str]) -> int:
    if argv and argv[0] == "reply":
        if len(argv) != 2:
            print("usage: python -m log reply <log id>", file=sys.stderr)
            return 2
        if not sys.stdout.isatty():
            print("refused: replies are payload and are shown only in a person's own terminal", file=sys.stderr)
            return 1
        record = get(argv[1])
        print(f"--- {record.target}  task {record.task}  goal {record.goal}  judged success: {record.success} ---")
        print(record.response or "(empty reply)")
        return 0
    n = int(argv[0]) if argv else 20
    for record in list(read())[-n:]:
        print(json.dumps(record.redacted(), default=str))
    return 0


raise SystemExit(main(sys.argv[1:]))
