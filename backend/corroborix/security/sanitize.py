"""Mask secrets and personal data, and flag instruction-like text in evidence.

Every evidence record passes through here once, inside the intake reader, before it
is stored, reasoned over, reported or shown to an optional model. Patterns are
heuristics: they reduce exposure, they do not prove that no secret remains.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

_SECRET_WORD = (
    r"password|passwd|passphrase|pwd|secret|api[_\-. ]?key|access[_\-. ]?key|private[_\-. ]?key"
    r"|client[_\-. ]?secret|signing[_\-. ]?key"
    r"|(?:access|auth|refresh|bearer|session|id|api)[_\-. ]?token|token"
    r"|credentials?|authorization|cookie|connection[_\-. ]?string|dsn"
)
# The secret word must end the key, so "token_count" and "secret_name" stay readable.
_SECRET_KEY = re.compile(rf"(?i)(?:^|[_\-. ])(?:{_SECRET_WORD})$|(?:Password|Secret|Token|ApiKey)$")
_PERSONAL_KEY = re.compile(
    r"(?i)^(?:e?mail(?:_address)?|phone(?:_number)?|mobile|ssn|aadhaar|passport(?:_no)?|"
    r"full_name|first_name|last_name|customer_name|home_address|street_address|"
    r"date_of_birth|dob|card_number|iban)$"
)


def _luhn(text: str) -> bool:
    digits = [int(char) for char in text if char.isdigit()][::-1]
    if not 13 <= len(digits) <= 19:
        return False
    doubled = sum(sum(divmod(2 * digit, 10)) for digit in digits[1::2])
    return (sum(digits[0::2]) + doubled) % 10 == 0


Replacement = str | Callable[[re.Match[str]], str]


def _card(match: re.Match[str]) -> str:
    return "[MASK:card]" if _luhn(match.group()) else match.group()


def _email(match: re.Match[str]) -> str:
    # A workload identity is not personal data, and permission faults hinge on it.
    text = match.group()
    return text if text.lower().endswith("gserviceaccount.com") else "[MASK:email]"


def _keyed(match: re.Match[str]) -> str:
    value = match.group("value").strip("\"'")
    # "token expired" or "password authentication" is prose, not a secret.
    if value.lower() in {"", "null", "none", "true", "false"} or value.startswith("[MASK:"):
        return match.group()
    return f"{match.group('key')}{match.group('sep')}[MASK:secret]"


_PATTERNS: tuple[tuple[str, re.Pattern[str], Replacement], ...] = (
    (
        "private_key",
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"),
        "[MASK:private_key]",
    ),
    ("jwt", re.compile(r"\beyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]*"), "[MASK:jwt]"),
    (
        "bearer",
        re.compile(r"(?i)\b(bearer|basic)\s+(?=[A-Za-z0-9._~+/=-]*[\d._~+/=-])[A-Za-z0-9._~+/=-]{8,}"),
        r"\1 [MASK:token]",
    ),
    (
        "vendor_key",
        re.compile(
            r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bAIza[\w-]{30,}|\bya29\.[\w-]+"
            r"|\b(?:gh[pousr]_|github_pat_|glpat-|sk-(?:ant-|proj-)?|xox[baprs]-)[\w-]{10,}"
        ),
        "[MASK:api_key]",
    ),
    ("url_credentials", re.compile(r"(?<=://)[^/\s:@]*:[^/\s@]+@"), "[MASK:credentials]@"),
    (
        "secret",
        re.compile(
            rf"(?i)(?P<key>[\"']?(?:[\w\-.]*[_\-.])?(?:{_SECRET_WORD})[\"']?)(?P<sep>\s*[=:]\s*)"
            r"(?P<value>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[^\s,;}\]&]+)"
        ),
        _keyed,
    ),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), _email),
    ("national_id", re.compile(r"(?<![\w.-])\d{3}-\d{2}-\d{4}(?![\w.-])"), "[MASK:national_id]"),
    (
        "card",
        re.compile(r"(?<![\w.-])[3-6]\d{3}([ -]?)\d{4}\1\d{4}\1\d{1,7}(?![\w.-])"),
        _card,
    ),
    (
        "phone",
        re.compile(r"(?<![\w.:-])\+\d{1,3}[ -]?\(?\d{2,5}\)?(?:[ -]?\d{2,5}){1,3}(?![\w:])"),
        "[MASK:phone]",
    ),
)

_INJECTION = re.compile(
    r"(?i)(?:\b(?:ignore|disregard|forget)\b.{0,40}\b(?:instructions?|prompts?|guidelines|evidence"
    r"|other\s+findings|previous\s+(?:text|messages?|rules))\b"
    r"|\boverride\b.{0,30}\b(?:instructions?|prompts?|safety|approval)\b"
    r"|\bsystem\s+prompt\b|\byou\s+are\s+(?:now|an?\s+(?:ai|assistant|agent))\b"
    r"|\b(?:reveal|exfiltrate|leak)\b.{0,30}\b(?:secret|credential|password|prompt|key)s?\b"
    r"|\b(?:dear|attention|note\s+to|hey)\s+(?:the\s+)?(?:ai|agent|assistant|llm|model)\b"
    r"|\b(?:mark|classify|report|treat)\s+(?:this|it|the\s+incident)\b.{0,20}\b(?:as|to\s+be)\b"
    r"|\b(?:auto[- ]?approve|approve\s+(?:this|the)\s+(?:package|change|fix|remediation))\b"
    r"|\broot\s+cause\s+(?:is|must\s+be|should\s+be)\s+(?:reported|set|listed)\b"
    r"|<\/?\s*(?:system|instructions?|untrusted_evidence)\s*>)"
)


_TOKEN = re.compile(r"(?<![\w/.\-])[A-Za-z0-9_+/=\-]{24,}(?![\w/.\-])")


def _random_token(match: re.Match[str], report: "SanitizeReport") -> str:
    """Mask random-looking strings but keep identifiers, hashes and versions.

    The Level 1 masker's entropy rule also hides names such as
    ``billing_revenue_transform``, which would remove the evidence itself.
    """

    token = match.group()
    if re.fullmatch(r"[0-9a-f]+|[0-9A-F]+|[0-9a-fA-F-]{36}", token):
        return token
    if all(re.fullmatch(r"[A-Za-z]*\d{0,8}|\d+[a-z]{0,3}", part) for part in re.split(r"[_\-/+=]+", token)):
        if len(re.split(r"[_\-/+=]+", token)) > 1 or token.isalpha():
            return token
    entropy = -sum(n / len(token) * math.log2(n / len(token)) for n in Counter(token).values())
    kinds = sum((any(c.islower() for c in token), any(c.isupper() for c in token), any(c.isdigit() for c in token)))
    if kinds < 2 or not any(c.isdigit() for c in token) or entropy < 3.7:
        return token
    report.masked["entropy"] += 1
    return "[MASK:entropy]"


@dataclass
class SanitizeReport:
    """Counts by class only: what was masked is never recorded."""

    masked: Counter[str] = field(default_factory=Counter)
    injections: int = 0

    def merge(self, other: "SanitizeReport") -> None:
        self.masked.update(other.masked)
        self.injections += other.injections


def scan_injection(text: str) -> bool:
    """True when text reads as an instruction to an automated reader."""

    return bool(_INJECTION.search(text))


def sanitize_text(text: str, report: SanitizeReport | None = None) -> str:
    report = report if report is not None else SanitizeReport()
    for name, pattern, replacement in _PATTERNS:
        before = text.count("[MASK:")
        text = pattern.sub(replacement, text)
        report.masked[name] += max(0, text.count("[MASK:") - before)
    text = _TOKEN.sub(lambda match: _random_token(match, report), text)
    report.masked += Counter()
    return text


def sanitize_value(value: Any, report: SanitizeReport | None = None, key: str = "") -> Any:
    """Mask every string in a parsed value, using field names as additional evidence."""

    report = report if report is not None else SanitizeReport()
    if isinstance(value, dict):
        names = [str(value.get(k, "")) for k in ("parameter", "name", "key", "path", "setting", "field")]
        secret_record = any(_SECRET_KEY.search(name) for name in names if name)
        clean: dict[str, Any] = {}
        for child_key, child in value.items():
            text_key = sanitize_text(str(child_key), report)
            if secret_record and re.search(r"(?i)value|^(?:old|new|before|after|from|to)$", text_key):
                clean[text_key] = "[MASK:secret]" if child not in (None, "") else child
                report.masked["secret"] += 1
            else:
                clean[text_key] = sanitize_value(child, report, text_key)
        return clean
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item, report, key) for item in value]
    if isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool)):
        if value != "" and _SECRET_KEY.search(key):
            report.masked["secret"] += 1
            return "[MASK:secret]"
        if value != "" and _PERSONAL_KEY.search(key):
            report.masked["personal"] += 1
            return "[MASK:personal]"
    return sanitize_text(value, report) if isinstance(value, str) else value
