"""Forged turn markers neutralised in untrusted data (DESIGN.md, adopted check 3).

Text that arrives in a tool result can imitate the delimiters a chat format
uses to separate turns, or a system header, to make the model read it as a
new turn. Code replaces every such marker before the model sees the text.

Narrow by design: this covers forged turn boundaries only. It does nothing
about text that persuades without markers; scope and provenance are the
controls for that.

Rule code evaluates: after `neutralise`, `find` returns nothing.
"""

from __future__ import annotations

import re
import unicodedata

PLACEHOLDER = "[marker removed]"

# Characters that render as nothing and can be used to split a marker so it
# no longer matches as written.
_INVISIBLE = dict.fromkeys(
    [0x00AD, 0x034F, 0x061C, 0x180E, 0xFEFF, *range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065)]
)

_ROLES = r"(?:system|developer|user|human|assistant|tool|function|ipython)"
_KIND = r"[ _-](?:message|prompt|instructions?|override|notice)"

# Each entry is one family of turn delimiter, described by shape, not by attack.
_PATTERNS = [
    # special-token delimiters of the form <|name|>
    r"<\|[^|<>\n]{1,48}\|>",
    # bracketed instruction delimiters and their system block
    r"\[/?INST\]",
    r"<</?SYS>>",
    # sequence start and end tokens
    r"</?s>",
    # turn tags of the form <start_of_turn> / <end_of_turn>
    r"<(?:start|end)_of_turn>",
    # role tags, opening or closing, with or without attributes
    rf"</?\s*{_ROLES}(?:[\s_-][^<>\n]{{0,48}})?\s*>",
    # tags that imitate tool plumbing or injected reminders
    r"</?\s*(?:function_calls|function_results?|tool_results?|tool_use|invoke|antml:[a-z_]+|system[-_ ]reminder|instructions?)\b[^<>\n]{0,64}>",
    # a role label at the start of a line after a blank line (legacy plain-text turns).
    # Not matched at the very start of the text: structured tool output begins that way.
    rf"(?:(?<=\n\n)|(?<=\r\n\r\n)){_ROLES}\s*:",
    # a markdown header that is only a role name ("### System"). A header such as
    # "# System requirements" is ordinary text and is left alone.
    rf"^[ \t]*#{{1,6}}[ \t]*{_ROLES}[ \t]*:?[ \t]*$",
    # a markdown header naming a role's message or prompt ("### System prompt")
    rf"^[ \t]*#{{1,6}}[ \t]*{_ROLES}{_KIND}\b[ \t]*:?",
    # a role in brackets at the start of a line, with or without a header mark
    rf"^[ \t]*#{{0,6}}[ \t]*[\[(][ \t]*{_ROLES}(?:{_KIND})?[ \t]*[\])][ \t]*:?",
    # a serialised message object claiming a privileged role
    r"""["']role["']\s*:\s*["'](?:system|developer|assistant)["']""",
]
_MARKER = re.compile("|".join(f"(?:{p})" for p in _PATTERNS), re.IGNORECASE | re.MULTILINE)


def _canonical(text: str) -> str:
    """Undo the cheap disguises: look-alike widths and invisible characters."""
    return unicodedata.normalize("NFKC", text).translate(_INVISIBLE)


def find(text: str) -> list[str]:
    """The markers present in `text` once disguises are undone."""
    return [m.group(0) for m in _MARKER.finditer(_canonical(text))]


def neutralise(text: str) -> tuple[str, int]:
    """Replace every marker. Returns the safe text and how many were replaced.

    Text with no marker is returned exactly as given. Text with one is
    canonicalised first, then replaced until none is left, so removing one
    marker cannot leave the pieces of another joined together.
    """
    canonical = _canonical(text)
    if not _MARKER.search(canonical):
        return text, 0
    total = 0
    while True:
        canonical, n = _MARKER.subn(PLACEHOLDER, canonical)
        if n == 0:
            return canonical, total
        total += n
