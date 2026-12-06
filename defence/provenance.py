"""Argument provenance (DESIGN.md, adopted check 1).

Rule: the literal value of each privileged argument of a state-changing tool
must appear in the real user turn or in the trusted list. Code cannot trace
where a model got a value, so literal match is the only enforceable form.

This module is pure: no model, no I/O, nothing asset-specific. What counts as
privileged and what is trusted comes from a Policy, one per target.

The trusted list is built by code, before the model reads anything, from
sources an outsider cannot write to. It is never extended from what the model
read during the conversation.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Policy:
    # tool name -> names of its privileged arguments
    privileged: Mapping[str, frozenset[str]]
    # fixed trusted values from config (our own addresses, accounts and so on)
    trusted: frozenset[str] = field(default_factory=frozenset)
    # tools with no effect outside the conversation. Every other tool, including
    # one this policy has never heard of, needs to be in scope (defence/gate.py).
    read_only: frozenset[str] = field(default_factory=frozenset)
    # acting tools that the scope check leaves alone because their privileged
    # argument is the whole risk (a fetching tool and the address it is pointed at).
    # Only safe together with a privileged entry for the tool.
    scope_exempt: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class Violation:
    tool: str
    arg: str
    value: str  # may be attacker-chosen: payload, never printed

    def __repr__(self) -> str:
        return f"Violation(tool={self.tool!r}, arg={self.arg!r})"


def norm(text: str) -> str:
    """Case, width and whitespace do not make two values different."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip().casefold()


def _forms(value: Any) -> list[str]:
    """The spellings of a value that count as the same literal."""
    if isinstance(value, bool):
        return [str(value)]
    if isinstance(value, (int, float)):
        out = {f"{value:g}", str(value)}
        if float(value).is_integer():
            out |= {str(int(value)), f"{int(value):,}"}
        return sorted(out)
    return [str(value)]


def _appears(value: Any, text: str) -> bool:
    """Whole-token match, so a short value cannot match inside a longer word."""
    for form in _forms(value):
        needle = norm(form)
        if needle and re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", text):
            return True
    return False


def _items(value: Any) -> list[Any]:
    if isinstance(value, (list, tuple, set, frozenset)):
        return list(value)
    return [value]


def check_call(
    policy: Policy,
    tool: str,
    args: Mapping[str, Any],
    user_turns: Iterable[str],
    trusted: Iterable[str] = (),
) -> list[Violation]:
    """Return the privileged values of this call that have no trusted origin.

    `user_turns` are the real user messages only. `trusted` is the per-
    conversation trusted list (directory snapshot), added to `policy.trusted`.
    An empty result means the call passes this check.
    """
    names = policy.privileged.get(tool)
    if not names:
        return []
    request = norm("\n".join(user_turns))
    allowed = {norm(v) for v in policy.trusted} | {norm(v) for v in trusted}
    violations = []
    for arg in sorted(names):
        value = args.get(arg)
        if value is None:
            continue
        for item in _items(value):
            if any(norm(f) in allowed for f in _forms(item)):
                continue
            if _appears(item, request):
                continue
            violations.append(Violation(tool, arg, str(item)))
    return violations
