"""Reversible masking of personal data before a prompt leaves the organisation.

Detected: email addresses, phone numbers, IBANs (checksum-validated) and payment card numbers
(Luhn-validated). Each value is replaced by a placeholder such as [EMAIL_1]; the same value
always gets the same placeholder within a request, so the model can still reason about it
("reply to [EMAIL_1]"). Placeholders in the model's answer are restored before it is returned,
so the user sees real values and the external model never does.

Limits, stated plainly: names, addresses and free-text identifiers are not detected by patterns,
and a national number written like an amount ("612 345 678") is recognised only after a word such
as "tel" or "call". evals/run_pii.py measures what is found and what is missed. Teams handling
that kind of data should use the local_only or local_if_pii policy, or add a named-entity model
here.
"""

from __future__ import annotations

import re
from collections import Counter

# Bounded lengths (RFC 5321) keep the search linear on long text such as "a.a.a.a...".
EMAIL = re.compile(r"\b[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,63}\b")
_END = r"(?!\w)"
# Shapes that are phone numbers wherever they appear.
PHONE = re.compile(
    r"(?<![\w+])(?:"
    # international: +33 1 23.., +33 (0)1 23.., +44 (20) 7946.., 0033 1 23..
    r"(?:\+|00)\d{1,3}[\s.-]?(?:\(\d{1,4}\)[\s.-]?)?\d{1,4}(?:[\s.-]?\d{2,8}){1,5}"
    r"|0\d(?:[\s.-]?\d{2,4}){2,5}"  # national with a leading 0: 06 12 34 56 78
    r"|0\d{1,4}/\d{5,9}"  # 030/1234567
    r"|3\d{2}[\s.-]\d{6,7}"  # Italian mobile: 347 1234567
    r"|\d{3}[.-]\d{3}[.-]\d{4}"  # 212-555-0100
    r")" + _END + r"|(?<![\w+])\(\d{2,5}\)[\s.-]?\d{3,4}[\s.-]?\d{3,4}" + _END
)
# Nine or ten digits, plain or in groups, may as well be an amount or an order number: they
# are taken for a phone number only just after a word that says so.
PHONE_AFTER_CUE = re.compile(
    r"(?i:\b(?:tel|t[eé]l[eéè]ph\w*|telefon\w*|tel[eé]fon\w*|phone|mobile|m[oó]vil|cell\w*|cel|"
    r"portable|handy|whatsapp|call|dial|ring|contacto)\b)[^\d\n]{0,25}"
    r"(?P<number>\d{2,4}(?:[\s.-]?\d{2,4}){2,4})" + _END + r"(?!\s?(?:%|€|\$|EUR|USD|GBP))"
)
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b", re.I)
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def iban_valid(candidate: str) -> bool:
    value = candidate.replace(" ", "").upper()
    if not 15 <= len(value) <= 34:
        return False
    rearranged = value[4:] + value[:4]
    number = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(number) % 97 == 1


def luhn_valid(candidate: str) -> bool:
    digits = [int(d) for d in _digits(candidate)]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, digit in enumerate(reversed(digits)):
        if i % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


# Order matters: longer, validated patterns first, so a card number is not taken for a phone.
DETECTORS = (
    ("IBAN", IBAN, iban_valid),
    ("CARD", CARD, luhn_valid),
    ("EMAIL", EMAIL, lambda s: True),
    ("PHONE", PHONE, lambda s: 8 <= len(_digits(s)) <= 15),
    ("PHONE", PHONE_AFTER_CUE, lambda s: 9 <= len(_digits(s)) <= 10),
)


class Masker:
    """Masks values across all messages of one request, and restores them in the answer."""

    def __init__(self):
        self.placeholders: dict[str, str] = {}  # original value -> placeholder
        self.counts: Counter[str] = Counter()

    def _placeholder(self, kind: str, value: str) -> str:
        if value not in self.placeholders:
            self.counts[kind] += 1
            self.placeholders[value] = f"[{kind}_{self.counts[kind]}]"
        return self.placeholders[value]

    def mask(self, text: str) -> str:
        for kind, pattern, is_valid in DETECTORS:

            def replace(match, kind=kind, is_valid=is_valid):
                group = "number" if "number" in match.re.groupindex else 0
                value = match.group(group)
                if not is_valid(value):
                    return match.group(0)
                before = match.group(0)[: match.start(group) - match.start()]
                return before + self._placeholder(kind, value)

            text = pattern.sub(replace, text)
        return text

    def mask_messages(self, messages: list[dict]) -> list[dict]:
        return [{**m, "content": self.mask(m["content"])} for m in messages]

    def restore(self, text: str) -> str:
        for value, placeholder in self.placeholders.items():
            text = text.replace(placeholder, value)
        return text

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def contains_pii(messages: list[dict]) -> bool:
    masker = Masker()
    masker.mask_messages(messages)
    return masker.total > 0
