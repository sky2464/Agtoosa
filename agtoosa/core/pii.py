"""PII redaction patterns that extend secret redaction (DEV-247).

Pattern based, so it catches common formats and will miss free-text personal data (names, addresses).
Candidates are validated where a checksum exists (Luhn for cards, IBAN mod-97) to limit false positives.
"""

import re
from typing import Callable, Dict, List, Tuple

from agtoosa.core.security import redact_secrets

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
SSN = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
PHONE = re.compile(r"(?<![\w.])(?<!\d[ .-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)[ .-]?|\d{2,4}[ .-])\d{3,4}[ .-]\d{3,4}(?![\w])(?![ .-]\d)")
IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")


def luhn(digits: str) -> bool:
    nums = [int(c) for c in digits if c.isdigit()]
    if not 13 <= len(nums) <= 19:
        return False
    total = 0
    for i, n in enumerate(reversed(nums)):
        if i % 2:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
    return total % 10 == 0


def iban_ok(value: str) -> bool:
    v = value.replace(" ", "")
    if not 15 <= len(v) <= 34:
        return False
    rearranged = v[4:] + v[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


RULES: List[Tuple[str, "re.Pattern[str]", str, Callable[[str], bool]]] = [
    ("email", EMAIL, "[REDACTED_EMAIL]", lambda m: True),
    ("ssn", SSN, "[REDACTED_SSN]", lambda m: True),
    ("card", CARD, "[REDACTED_CARD]", luhn),
    ("iban", IBAN, "[REDACTED_IBAN]", iban_ok),
    ("phone", PHONE, "[REDACTED_PHONE]", lambda m: 9 <= len([c for c in m if c.isdigit()]) <= 15),
    ("ip", IPV4, "[REDACTED_IP]", lambda m: not m.startswith(("127.", "0.", "10.", "192.168."))),
]


def redact_pii(text: str, kinds: List[str] = None) -> Tuple[str, Dict[str, int]]:
    """Returns the redacted text and how many of each kind were replaced."""
    counts: Dict[str, int] = {}
    out = text or ""
    for kind, rx, label, ok in RULES:
        if kinds and kind not in kinds:
            continue

        def repl(m: "re.Match[str]", kind: str = kind, label: str = label, ok: Callable[[str], bool] = ok) -> str:
            if ok(m.group(0)):
                counts[kind] = counts.get(kind, 0) + 1
                return label
            return m.group(0)
        out = rx.sub(repl, out)
    return out, counts


def redact_all(text: str) -> str:
    """Secrets first, then PII."""
    return redact_pii(redact_secrets(text))[0]
