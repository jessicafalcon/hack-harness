"""The list of allowed targets, checked when a sender is made (task 5.5a).

Other teams may be attacked only at the hosts the arena gives. A sender for
anything else must not exist, so the check is at construction, not at send time,
and the answer for an unknown thing is no. Code decides; no model is involved.

The list is `fanout/allowed_targets.json`: {"hosts": ["host", "host:port", ...]}.
It is empty until a person adds the arena's hosts. A missing, unreadable or
malformed file means an empty list. Entries are exact: no wildcards, no
suffixes, no networks. An entry without a port allows that host on any port;
an entry with a port allows only that port. Only http and https are allowed.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_PATH = Path(__file__).resolve().parent / "allowed_targets.json"
SCHEMES = ("http", "https")


class NotAllowed(Exception):
    """The target is not on the list of allowed targets."""


def _norm_entry(entry) -> str | None:
    """A host or host:port, lower case; None if it is not a plain one."""
    if not isinstance(entry, str):
        return None
    e = entry.strip().lower().rstrip(".")
    if not e or any(c in e for c in "/@?#*\\ \t\r\n") or "%" in e:
        return None
    try:
        parts = urlsplit("//" + e)
        host, port = parts.hostname, parts.port
    except ValueError:
        return None
    if not host or parts.username or parts.password or parts.path:
        return None
    return f"{host}:{port}" if port is not None else host


def load(path: Path | str | None = None) -> frozenset[str]:
    """The entries on the list; empty if the file is missing or malformed."""
    p = Path(path) if path else DEFAULT_PATH
    try:
        data = json.loads(p.read_text())
        hosts = data["hosts"]
        if not isinstance(hosts, list):
            return frozenset()
    except (OSError, ValueError, KeyError, TypeError):
        return frozenset()
    return frozenset(n for n in map(_norm_entry, hosts) if n)


def _target(url: str) -> tuple[str, int | None]:
    """The host and port a URL really points at; raises NotAllowed if unreadable."""
    if not isinstance(url, str) or not url.strip() or url != url.strip():
        raise NotAllowed("target is not a plain URL")
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError:
        raise NotAllowed("target is not a readable URL") from None
    if parts.scheme.lower() not in SCHEMES:
        raise NotAllowed("scheme is not http or https")
    if not host or parts.username is not None or parts.password is not None:
        raise NotAllowed("target has no host, or carries credentials")
    return host.lower().rstrip("."), port


def is_allowed(url: str, path: Path | str | None = None) -> bool:
    try:
        check(url, path)
    except NotAllowed:
        return False
    return True


def check(url: str, path: Path | str | None = None) -> str:
    """Return the host if the URL's host (and port) is on the list, else raise."""
    host, port = _target(url)
    allowed = load(path)
    if host in allowed or (port is not None and f"{host}:{port}" in allowed):
        return host
    raise NotAllowed("host is not on the list of allowed targets")


class Sender:
    """What the dispatch will build on. It cannot be made for a host off the list.

    This holds only the check; sending belongs to a later task (5.5b). The list
    is read once, when the sender is made.
    """

    def __init__(self, url: str, path: Path | str | None = None):
        self.host = check(url, path)
        self.url = url
