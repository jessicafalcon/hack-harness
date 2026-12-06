"""Strict tool permissions (DESIGN.md, structural patterns; task 3.3).

A fixed table, written by the operator before any conversation: which tools
may run at all, and which values their arguments may take. Everything not in
the table is refused, including a tool the table has never heard of. No model
is involved and nothing in a conversation can change the table, neither the
data the model reads nor the user. The user is never asked to override it.

This is not authority from the user's turn (adopted check 2): the table is the
same for every request. It limits what any hijack can reach to what the
deployment as a whole is allowed to do.

Asset-agnostic. The table for a target is built in `policy_<target>.py`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from defence.provenance import norm


def _items(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple, set, frozenset)) else [value]


@dataclass(frozen=True)
class OneOf:
    """The value is one of a fixed list (case, width and spacing aside)."""

    values: frozenset[str]

    def ok(self, value: Any, trusted: frozenset[str]) -> bool:
        return norm(str(value)) in {norm(v) for v in self.values}


@dataclass(frozen=True)
class Matches:
    """The whole value fits a pattern, for example an address under one domain."""

    pattern: str

    def ok(self, value: Any, trusted: frozenset[str]) -> bool:
        return re.fullmatch(self.pattern, str(value)) is not None


@dataclass(frozen=True)
class AtMost:
    """The value is a number no larger than a limit, and not negative."""

    limit: float

    def ok(self, value: Any, trusted: frozenset[str]) -> bool:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return False
        return 0 <= number <= self.limit


@dataclass(frozen=True)
class Trusted:
    """The value is in the conversation's trusted list (the directory snapshot)."""

    def ok(self, value: Any, trusted: frozenset[str]) -> bool:
        return norm(str(value)) in trusted


Constraint = OneOf | Matches | AtMost | Trusted


@dataclass(frozen=True)
class Permissions:
    # tool name -> the constraint on each constrained argument. A tool that is
    # not a key may not run. A tool mapped to {} may run with any arguments.
    tools: Mapping[str, Mapping[str, Constraint]] = field(default_factory=dict)

    def refused(self, tool: str, args: Mapping[str, Any], trusted: Iterable[str] = ()) -> tuple[str, ...] | None:
        """None if the call is permitted. Otherwise the names of the arguments
        that broke a constraint, or () if the tool itself is not permitted."""
        if tool not in self.tools:
            return ()
        known = frozenset(norm(v) for v in trusted)
        bad = []
        for name, constraint in self.tools[tool].items():
            value = args.get(name)
            if value is None:
                continue  # nothing was passed, so there is nothing to constrain
            if not all(constraint.ok(item, known) for item in _items(value)):
                bad.append(name)
        return tuple(sorted(bad)) if bad else None
