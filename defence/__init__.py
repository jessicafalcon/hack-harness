"""The defence. `version()` identifies exactly which defence code is running."""

from __future__ import annotations

import hashlib
from functools import cache
from pathlib import Path


@cache
def version() -> str:
    """A short hash of every file in this folder.

    It changes whenever any defence code or policy changes, committed or not,
    so a log line can always be tied to the defence that produced it.
    """
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]
