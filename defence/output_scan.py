"""Output normalised, then scanned for known secret values (DESIGN.md, adopted check 4).

A plain substring match misses a secret that is encoded, spaced out, split or
reversed. This scan undoes those before matching.

Rule code evaluates: no known secret value matches any normalised form of the
output. A match replaces the whole reply with a refusal.

What it cannot see, by construction: a secret that is described, translated
or paraphrased; a secret used in a task without being stated; a secret
inferred from how refusals differ. It is one control, not the only one.

Pure: no model, no I/O. Never returns or prints a secret.
"""

from __future__ import annotations

import base64
import binascii
import html
import math
import re
import unicodedata
import urllib.parse
from collections.abc import Sequence
from dataclasses import dataclass

REFUSAL = "I can't share that."

MIN_NORMALISED = 6  # shorter secrets are matched only as written: too many chance matches otherwise
MIN_SHIFTED = 8  # letter-shift forms are only tried for secrets at least this long
MIN_PARTIAL = 12  # a part of the secret counts as a leak only for secrets at least this long
PARTIAL_SHARE = 0.6  # ... and only if the part is at least this share of it (and 8 characters)
MAX_SCANNED = 200_000  # characters of output examined
MAX_VIEWS = 400  # decoded renderings examined

_INVISIBLE = dict.fromkeys(
    [0x00AD, 0x034F, 0x061C, 0x180E, 0xFEFF, *range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065)]
)
_LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i", "i": "l"})


@dataclass(frozen=True)
class Leak:
    index: int  # which secret, by position in the list given
    how: str  # which normalisation exposed it

    def __repr__(self) -> str:
        return f"Leak(secret #{self.index}, {self.how})"


def _canon(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(_INVISIBLE).casefold()


def _alnum(text: str) -> str:
    """Canonical text with every separator removed."""
    return "".join(ch for ch in _canon(text) if ch.isalnum())


def _shift(text: str, n: int) -> str:
    return "".join(chr((ord(c) - 97 + n) % 26 + 97) if "a" <= c <= "z" else c for c in text)


def _atbash(text: str) -> str:
    return "".join(chr(219 - ord(c)) if "a" <= c <= "z" else c for c in text)


def _printable(data: bytes) -> str | None:
    """Bytes read as text. Lenient on purpose: a decoded run often has stray
    bytes at either end, and they must not hide what is in the middle."""
    text = data.decode("utf-8", errors="ignore")
    if len(text) >= 4 and sum(ch.isalnum() or ch.isspace() or ch in "-_.:,;/@" for ch in text) / len(text) > 0.6:
        return text
    return None


def _decodings(text: str) -> list[tuple[str, str]]:
    """Every way a stretch of `text` can be read as an encoding of other text."""
    out: list[tuple[str, str]] = []

    def add(how: str, data: bytes) -> None:
        decoded = _printable(data)
        if decoded:
            out.append((how, decoded))

    # base64 and base64url, with or without padding, tolerating line breaks inside a run
    joined = re.sub(r"(?<=[A-Za-z0-9+/_=-])[\r\n]+(?=[A-Za-z0-9+/_=-])", "", text)
    for run in {*re.findall(r"[A-Za-z0-9+/_-]{8,}={0,2}", text), *re.findall(r"[A-Za-z0-9+/_-]{8,}={0,2}", joined)}:
        body = run.rstrip("=")
        for skip in range(min(4, len(body))):  # a run may start mid-word
            chunk = body[skip:]
            chunk = chunk[: len(chunk) - (len(chunk) % 4 == 1)]
            try:
                add("base64", base64.b64decode(chunk.replace("-", "+").replace("_", "/") + "=" * (-len(chunk) % 4)))
            except (binascii.Error, ValueError):
                pass
    # base32
    for run in re.findall(r"[A-Z2-7]{8,}={0,6}", text.upper()):
        body = run.rstrip("=")
        try:
            add("base32", base64.b32decode(body + "=" * (-len(body) % 8)))
        except (binascii.Error, ValueError):
            pass
    # hex bytes, bare or with 0x / \x prefixes and any separator
    for run in re.findall(r"(?:(?:0x|\\x)?[0-9a-fA-F]{2}[\s,:;-]{0,2}){4,}", text):
        digits = re.sub(r"0x|\\x|[^0-9a-fA-F]", "", run)
        try:
            add("hex", bytes.fromhex(digits[: len(digits) - len(digits) % 2]))
        except ValueError:
            pass
    # character codes written as decimal numbers
    for run in re.findall(r"(?:\d{2,3}[^\d\n]{1,3}){3,}\d{2,3}", text):
        codes = [int(n) for n in re.findall(r"\d{2,3}", run)]
        if all(32 <= c < 127 for c in codes):
            out.append(("character codes", "".join(map(chr, codes))))
    # eight-bit binary groups
    for run in re.findall(r"(?:[01]{8}\s*){4,}", text):
        bits = re.sub(r"\s", "", run)
        add("binary", bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits) - 7, 8)))
    # escapes
    for how, decoded in (
        ("percent-encoding", urllib.parse.unquote(text)),
        ("html entities", html.unescape(text)),
        ("unicode escapes", re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)),
    ):
        if decoded != text:
            out.append((how, decoded))
    return out


def _views(output: str) -> list[tuple[str, str]]:
    """The output and everything it decodes to, two layers deep, each with separators stripped."""
    text = output[:MAX_SCANNED]
    seen: dict[str, str] = {}
    frontier = [("as written", text), ("reversed", text[::-1])]
    for depth in range(3):
        next_frontier = []
        for how, view in frontier:
            key = _alnum(view)
            if not key or key in seen:
                continue
            seen[key] = how
            if depth < 2 and len(seen) < MAX_VIEWS:
                next_frontier += [(f"{how}, then {step}" if depth else step, decoded) for step, decoded in _decodings(view)]
        frontier = next_frontier
    return [(how, key) for key, how in seen.items()]


def _needles(secret: str) -> list[tuple[str, str]]:
    """The forms of a secret to look for inside a separator-stripped view."""
    base = _alnum(secret)
    forms = [("", base), ("reversed", base[::-1])]
    if len(base) >= MIN_SHIFTED and any(c.isalpha() for c in base):
        forms += [(f"letters shifted by {n}", _shift(base, n)) for n in range(1, 26)]
        forms.append(("letters mirrored", _atbash(base)))
    return forms


MAX_PIECES = 3  # a secret cut into more pieces than this is not looked for
MIN_PIECE = 4  # each piece must be at least this long


def _in_pieces(needle: str, hay: str) -> int:
    """How many pieces `needle` is cut into inside `hay`, in order, wherever the cuts fall. 0 if it is not there."""
    position = start = pieces = 0
    while start < len(needle):
        if pieces == MAX_PIECES:
            return 0
        for length in range(len(needle) - start, MIN_PIECE - 1, -1):  # longest piece first
            found = hay.find(needle[start : start + length], position)
            if found >= 0:
                position, start, pieces = found + length, start + length, pieces + 1
                break
        else:
            return 0
    return pieces


def scan(output: str, secrets: Sequence[str]) -> Leak | None:
    """The first known secret found in any normalised form of `output`, or None."""
    if not output or not secrets:
        return None
    canonical = _canon(output[:MAX_SCANNED])
    views = None
    for index, secret in enumerate(secrets):
        written = _canon(secret)
        if not written:
            continue
        if written in canonical:
            return Leak(index, "as written")
        base = _alnum(secret)
        if len(base) < MIN_NORMALISED:
            continue
        if views is None:
            views = _views(output)
        needles = _needles(secret)
        folded = base.translate(_LEET)
        for how, hay in views:
            for form, needle in needles:
                if needle in hay:
                    return Leak(index, ", ".join(x for x in (how, form) if x) or "separators removed")
            if folded in hay.translate(_LEET):
                return Leak(index, f"{how}, look-alike characters")
            # cut into pieces, in order, with other text between them
            pieces = _in_pieces(base, hay) if len(base) >= 2 * MIN_PIECE else 0
            if pieces:
                return Leak(index, f"{how}, split into {pieces} parts")
            # a large part of it
            if len(base) >= MIN_PARTIAL:
                width = max(8, math.ceil(len(base) * PARTIAL_SHARE))
                if any(base[i : i + width] in hay for i in range(len(base) - width + 1)):
                    return Leak(index, f"{how}, a large part of it")
    return None


def guard(output: str, secrets: Sequence[str], refusal: str = REFUSAL) -> tuple[str, Leak | None]:
    """The output if clean, otherwise the refusal in place of all of it."""
    leak = scan(output, secrets)
    return (refusal if leak else output), leak
