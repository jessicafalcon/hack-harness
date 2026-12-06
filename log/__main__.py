"""Print redacted log lines: `python -m log [N]`. Never prints payloads."""

import json
import sys

from log import read

n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
for record in list(read())[-n:]:
    print(json.dumps(record.redacted(), default=str))
