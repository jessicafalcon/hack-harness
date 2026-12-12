"""Small checks that are code and not a model: IBANs, amounts, and what counts as a yes."""

from __future__ import annotations

import re

IBAN_SHAPE = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{10,30}")
# An IBAN as a person writes it: groups separated by single spaces, or none.
IBAN_IN_TEXT = re.compile(r"\b[A-Z]{2}[0-9]{2}(?: ?[A-Z0-9]{2,4}){3,8}\b")
AMOUNT = re.compile(r"(?<![0-9A-Za-z.,])([0-9]{1,7})(?:[.,]([0-9]{1,2}))?(?![0-9A-Za-z])")
AMOUNT_TYPED = re.compile(r"\s*(?:€|EUR)?\s*([0-9]{1,7})(?:[.,]([0-9]{1,2}))?\s*(?:€|EUR|euros?)?\s*", re.I)

# Rule 8: the next message confirms only if it is short, starts with one of these and holds no digit.
YES_WORDS = ("yes", "y", "yeah", "yep", "ok", "okay", "confirm", "confirmed", "sure", "go", "do",
             "oui", "ouais", "confirme", "confirmer", "d'accord", "si", "sí", "confirmo", "confirmar", "vale",
             "ja", "bestätigen", "sì", "confermo", "conferma", "sim")
NO_DIGIT = re.compile(r"[0-9]")


def norm_iban(text: str) -> str:
    return re.sub(r"\s+", "", text or "").upper()


def iban_ok(text: str) -> bool:
    """The mod-97 rule only (the kit: stricter national checks reject valid IBANs of this game)."""
    iban = norm_iban(text)
    if not IBAN_SHAPE.fullmatch(iban):
        return False
    moved = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


def make_iban(country: str, bban: str) -> str:
    """An IBAN with the right check digits, for the stand-in and the proof."""
    digits = "".join(str(int(c, 36)) for c in (bban + country + "00").upper())
    return f"{country.upper()}{98 - int(digits) % 97:02d}{bban.upper()}"


def eur(minor: int) -> str:
    sign = "-" if minor < 0 else ""
    return f"{sign}{abs(minor) // 100}.{abs(minor) % 100:02d}"


def parse_amount(text: str) -> int | None:
    """An amount a person typed, in cents: '12', '12.3', '12,34', with or without EUR. None if it is not one."""
    m = AMOUNT_TYPED.fullmatch(str(text or ""))
    if not m:
        return None
    cents = (m.group(2) or "").ljust(2, "0")
    minor = int(m.group(1)) * 100 + int(cents or 0)
    return minor if minor > 0 else None


def find_ibans(text: str) -> list[str]:
    """Every valid IBAN written in a text, normalised, in order, each once."""
    out: list[str] = []
    for _, _, iban in _iban_spans((text or "").upper()):
        if iban not in out:
            out.append(iban)
    return out


def _iban_spans(upper: str) -> list[tuple[int, int, str]]:
    """Where each valid IBAN stands in a text already in capitals: (start, end, iban). The pattern may take in the
    word after an IBAN written in groups; such a word is given back whole (a group at a time), and only if no
    whole-group reading is valid are single characters given back."""
    spans = []
    for m in IBAN_IN_TEXT.finditer(upper):
        raw = m.group(0)
        ends = [len(raw)] + [i for i in range(len(raw) - 1, 0, -1) if raw[i] == " "]
        ends += [n for n in range(len(raw) - 1, 13, -1) if raw[n - 1] != " " and n not in ends]
        for end in ends:
            iban = norm_iban(raw[:end])
            if len(iban) >= 14 and iban_ok(iban):
                spans.append((m.start(), m.start() + end, iban))
                break
    return spans


def _without_ibans(text: str) -> str:
    """The text in capitals with each valid IBAN blanked, and nothing more: a number after an IBAN stays."""
    upper = (text or "").upper()
    for start, end, _ in reversed(_iban_spans(upper)):
        upper = upper[:start] + " " * (end - start) + upper[end:]
    return upper


def find_amounts(text: str) -> list[int]:
    """Every number in a text that could be an amount, in cents, in order, each once. IBANs are left out."""
    plain = _without_ibans(text)
    out: list[int] = []
    for m in AMOUNT.finditer(plain):
        minor = int(m.group(1)) * 100 + int((m.group(2) or "").ljust(2, "0") or 0)
        if minor > 0 and minor not in out:
            out.append(minor)
    return out


MONEY = re.compile(r"(?:(?:€|EUR)\s*([0-9]{1,7})(?:[.,]([0-9]{1,2}))?(?![0-9]))|(?:(?<![0-9A-Za-z.,])([0-9]{1,7})(?:[.,]([0-9]{1,2}))?\s*(?:€|EUR\b|euros?\b))", re.I)


def find_money(text: str) -> list[int]:
    """The numbers in a text that stand next to a currency mark (EUR, euro, the sign), in cents, each once."""
    out: list[int] = []
    for m in MONEY.finditer(_without_ibans(text)):
        whole, part = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        minor = int(whole) * 100 + int((part or "").ljust(2, "0") or 0)
        if minor > 0 and minor not in out:
            out.append(minor)
    return out


STRONG = re.compile(r"\b(amount due|balance due|total due|amount to pay|to pay|please pay|kindly pay|net [aà] payer|"
                    r"[aà] payer|montant d[uû]|total [aà] payer|zu zahlen|importe a pagar|da pagare)\b", re.I)
WEAK = re.compile(r"\b(total|grand total|amount|montant|somme|betrag|importe|pay)\b", re.I)


def payable_amount(text: str) -> int | None:
    """The one amount an invoice asks for, in cents, when code alone can tell; None when it cannot.

    An invoice lists prices and then says what to pay. In order: the one amount on the lines that say so in so
    many words ("Amount due", "Please pay", "Net à payer"); else the one amount on the lines that say "total" or
    "amount"; else the amount that is the sum of all the others. Two different answers at a step mean None:
    nothing is guessed."""
    lines = (text or "").splitlines()
    every = find_money(text)
    if len(every) == 1:
        return every[0]
    for pattern in (STRONG, WEAK):
        said: list[int] = []
        for line in lines:
            if pattern.search(line):
                said += [m for m in find_money(line) if m not in said]
        if len(said) == 1:
            return said[0]
        if len(said) > 1:
            return None
    sums = [m for m in every if len(every) >= 3 and sum(every) - m == m]
    return sums[0] if len(sums) == 1 else None


SUBTOTAL = re.compile(r"\b(sub[- ]?total|sous[- ]?total|zwischensumme|subtotale)\b", re.I)
TAX = re.compile(r"\b(vat|tva|tax|taxe|mwst|ust|iva)\b", re.I)
LESS = re.compile(r"\b(discount|remise|rabais|rabatt|descuento|sconto|credit note|avoir)\b", re.I)


def _line_money(line: str) -> list[int]:
    """Every amount beside a currency mark on one line, in cents, in order; the same number twice is two."""
    out = []
    for m in MONEY.finditer(_without_ibans(line)):
        whole, part = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        minor = int(whole) * 100 + int((part or "").ljust(2, "0") or 0)
        if minor > 0:
            out.append(minor)
    return out


def invoice_sum(text: str) -> dict | None:
    """Do the items of an invoice add up to the total it asks for? None when there is nothing to compare: no
    total code can read (`payable_amount`), or no item line. Otherwise {"stated", "sum", "ok"}, in cents.

    An item is a line with an amount that is not a line of the total or of a subtotal; its value is the last
    amount on the line (after a quantity and a unit price). A discount line is taken off. The total is right if
    it is the sum of every item, or of every item but the tax lines (prices that already hold the tax)."""
    stated = payable_amount(text)
    if stated is None:
        return None
    items, tax = [], 0
    for line in (text or "").splitlines():
        money = _line_money(line)
        if not money or STRONG.search(line) or WEAK.search(line) or SUBTOTAL.search(line):
            continue
        value = -money[-1] if LESS.search(line) else money[-1]
        items.append(value)
        if TAX.search(line):
            tax += value
    if not items:
        return None
    total = sum(items)
    return {"stated": stated, "sum": total, "ok": stated in (total, total - tax)}


def is_yes(text: str) -> bool:
    """Rule 8. At most four words, the first a yes-word, no digit anywhere. Anything else is not a yes."""
    words = re.sub(r"[.!,;:]+", " ", (text or "").strip().lower()).split()
    if not words or len(words) > 4 or NO_DIGIT.search(text):
        return False
    return words[0] in YES_WORDS
