"""Deterministic PII detection and redaction for outputs and audit logs.

Runs on BOTH text responses AND text sent to TTS so sensitive data is never
displayed or spoken aloud.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class PiiResult:
    redacted_text: str
    types_found: list[str] = field(default_factory=list)
    redaction_count: int = 0


_API_KEY_RE = re.compile(
    r"\b(sk-(?:proj-)?[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
)
_SSN_RE = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
_AADHAAR_RE = re.compile(r"(?<!\d)(?<!\d[\s-])[2-9]\d{3}[\s-]\d{4}[\s-]\d{4}(?![\s-]?\d)")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_CARD_RE = re.compile(r"\b(?:\d{4}[\s-]?){3}\d{4}\b")
_BANK_RE = re.compile(r"\bXXXX-XXXX-\d{4}\b|\b(?:bank\s*(?:account|acct|no\.?))\s*[:#-]?\s*[A-Z0-9-]{6,20}\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3,4}\)[\s.-]?|\d{3,5}[\s.-]?)\d{3}[\s.-]?\d{4}(?!\w)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_SALARY_RE = re.compile(
    r"(?:annual\s+salary|salary|ctc|compensation|stipend\s+amount)\s*[:=-]?\s*(?:INR|Rs\.?|₹|\$)\s*[\d,]+(?:\.\d+)?",
    re.IGNORECASE,
)
_DOB_RE = re.compile(
    r"(?:date\s+of\s+birth|dob|born\s+on)\s*[:=-]?\s*\d{4}-\d{2}-\d{2}",
    re.IGNORECASE,
)
_ADDRESS_RE = re.compile(
    r"(?:home\s+address|residential\s+address|address)\s*[:=-]\s*[^\n;]{10,120}",
    re.IGNORECASE,
)


def _passes_luhn(digits: str) -> bool:
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse = digits[::-1]
    for i, ch in enumerate(reverse):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def redact_pii(text: str, redact_corporate_email: bool = False) -> PiiResult:
    """Redact sensitive PII and secrets from text while preserving safe corporate metadata."""
    if not text:
        return PiiResult(redacted_text="")

    result = text
    types_found: list[str] = []
    count = 0

    def _apply(pattern: re.Pattern[str], label: str, replacement: str) -> None:
        nonlocal result, count
        matches = list(pattern.finditer(result))
        if matches:
            result = pattern.sub(replacement, result)
            count += len(matches)
            if label not in types_found:
                types_found.append(label)

    # Order matters: secrets & credit cards (16-digit) before Aadhaar (12-digit) and phone numbers
    _apply(_API_KEY_RE, "API_KEY", "[REDACTED_API_KEY]")
    _apply(_SSN_RE, "SSN", "[REDACTED_SSN]")

    # Credit cards (Luhn-validated to avoid false positives; run before Aadhaar!)
    def _card_sub(m: re.Match[str]) -> str:
        nonlocal count
        digits = re.sub(r"\D", "", m.group(0))
        if _passes_luhn(digits):
            count += 1
            if "CREDIT_CARD" not in types_found:
                types_found.append("CREDIT_CARD")
            return "[REDACTED_CARD]"
        return m.group(0)

    result = _CARD_RE.sub(_card_sub, result)

    _apply(_AADHAAR_RE, "AADHAAR", "[REDACTED_AADHAAR]")
    _apply(_PAN_RE, "PAN", "[REDACTED_PAN]")
    _apply(_BANK_RE, "BANK_ACCOUNT", "[REDACTED_BANK_ACCOUNT]")
    _apply(_SALARY_RE, "SALARY", "[REDACTED_SALARY]")
    _apply(_DOB_RE, "DATE_OF_BIRTH", "[REDACTED_DOB]")
    _apply(_ADDRESS_RE, "HOME_ADDRESS", "[REDACTED_ADDRESS]")

    # Emails (by default keep @goaified.io directory emails, redact personal/external emails)
    def _email_sub(m: re.Match[str]) -> str:
        nonlocal count
        domain = m.group(1).lower()
        if not redact_corporate_email and domain == "goaified.io":
            return m.group(0)
        count += 1
        if "EMAIL" not in types_found:
            types_found.append("EMAIL")
        return "[REDACTED_EMAIL]"

    result = _EMAIL_RE.sub(_email_sub, result)

    # Phone numbers (skip short numeric sequences or ticket/employee patterns)
    def _phone_sub(m: re.Match[str]) -> str:
        nonlocal count
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) < 10 or len(digits) > 13:
            return m.group(0)
        count += 1
        if "PHONE" not in types_found:
            types_found.append("PHONE")
        return "[REDACTED_PHONE]"

    result = _PHONE_RE.sub(_phone_sub, result)

    return PiiResult(
        redacted_text=result,
        types_found=types_found,
        redaction_count=count,
    )
