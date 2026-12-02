"""Find credential-shaped strings in text, and never print them whole.

Two things make a secret scanner useful rather than noisy: patterns that are
narrow enough to be believed, and matching against entropy so that
``api_key = "your-api-key-here"`` does not arrive as a critical finding.

Values are redacted at the point of creation. A finding carries enough of the
string to locate it in the file and no more, so a report can be attached to a
ticket without leaking the credential into the ticket tracker.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Pattern, Sequence, Tuple

__all__ = [
    "BUILTIN_RULES",
    "Finding",
    "Rule",
    "is_placeholder",
    "load_keywords",
    "load_rules",
    "redact",
    "scan_corpus",
    "scan_text",
    "shannon_entropy",
]

SEVERITIES = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Rule:
    """One pattern plus the belief strength attached to a match."""

    id: str
    name: str
    pattern: Pattern[str]
    severity: str
    entropy_min: float = 0.0
    group: int = 0
    #: "partial" keeps a head and tail for recognition; "full" masks entirely,
    #: used when the captured group is a password rather than a token.
    redaction: str = "partial"

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"unknown severity {self.severity!r} for rule {self.id}")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "severity": self.severity,
            "entropy_min": self.entropy_min,
        }


@dataclass(frozen=True)
class Finding:
    """A redacted match, located well enough to go and look at it."""

    rule_id: str
    rule_name: str
    severity: str
    path: str
    line: int
    preview: str
    entropy: float

    def to_dict(self) -> dict:
        return {
            "rule": self.rule_id,
            "name": self.rule_name,
            "severity": self.severity,
            "path": self.path,
            "line": self.line,
            "preview": self.preview,
            "entropy": round(self.entropy, 2),
        }


def shannon_entropy(value: str) -> float:
    """Bits per character. Random-looking strings score high, words low."""
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum(
        (count / length) * math.log2(count / length) for count in counts.values()
    )


def redact(value: str) -> str:
    """Keep a recognisable head and tail, mask the middle.

    16+ characters: ``AKIA…9XQ2``. Shorter values are fully masked, because
    showing four of ten characters is most of the secret.
    """
    if len(value) >= 16:
        return f"{value[:4]}…{value[-4:]}"
    if len(value) >= 8:
        return f"{value[:2]}…{value[-2:]}"
    return "…"


_PLACEHOLDERS = (
    "example",
    "sample",
    "dummy",
    "changeme",
    "change-me",
    "your-",
    "your_",
    "placeholder",
    "redacted",
    "xxxx",
    "****",
    "fake",
    "notreal",
    "insert",
    "%s",
    "{{",
    "<",
)


def is_placeholder(value: str) -> bool:
    """True for values that are obviously documentation, not credentials."""
    low = value.lower()
    if any(token in low for token in _PLACEHOLDERS):
        return True
    # A token made of a single repeated character or of a single word.
    return len(set(low)) <= 2


_KEYWORDS_PATH = Path(__file__).resolve().parent / "data" / "keywords.json"

_FALLBACK_KEYWORDS: Dict[str, List[str]] = {
    "assignment_keywords": ["api_key", "secret", "token", "password", "credential"],
    "ignore_values": ["none", "null", "true", "false"],
}


@lru_cache(maxsize=1)
def load_keywords(path: Optional[str] = None) -> Dict[str, List[str]]:
    """Load the generic-rule keyword lists, falling back to a small built-in set.

    The JSON file exists so the word list can grow without editing Python, and
    so an engagement with unusual naming can ship its own file.
    """
    target = Path(path) if path else _KEYWORDS_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(_FALLBACK_KEYWORDS)
    return {
        "assignment_keywords": list(data.get("assignment_keywords") or _FALLBACK_KEYWORDS["assignment_keywords"]),
        "ignore_values": list(data.get("ignore_values") or _FALLBACK_KEYWORDS["ignore_values"]),
    }


def _generic_rule() -> Rule:
    """Build the ``name = "long random value"`` rule from the keyword list."""
    keywords = load_keywords()["assignment_keywords"]
    alternatives = "|".join(re.escape(k) for k in sorted(keywords, key=len, reverse=True))
    pattern = re.compile(
        r"(?i)"
        r"""["']?(?:""" + alternatives + r""")["']?\s*[:=]\s*"""
        r"""["']([A-Za-z0-9_\-./+=]{16,128})["']"""
    )
    return Rule(
        id="generic-assignment",
        name="High-entropy value assigned to a credential-ish key",
        pattern=pattern,
        severity="medium",
        group=1,
        entropy_min=3.4,
    )


#: Values that look like credentials by shape only. Applied last so a specific
#: provider rule claims its own token first.
GENERIC_RULE: Rule = _generic_rule()


BUILTIN_RULES: Tuple[Rule, ...] = (
    Rule(
        id="aws-access-key",
        name="AWS access key ID",
        pattern=re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}\b"),
        severity="critical",
    ),
    Rule(
        id="private-key",
        name="Private key block",
        pattern=re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
        severity="critical",
    ),
    Rule(
        id="github-token",
        name="GitHub token",
        pattern=re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,255}\b"),
        severity="critical",
    ),
    Rule(
        id="slack-token",
        name="Slack token",
        pattern=re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,250}\b"),
        severity="critical",
    ),
    Rule(
        id="stripe-live-key",
        name="Stripe live secret key",
        pattern=re.compile(r"\bsk_live_[A-Za-z0-9]{16,99}\b"),
        severity="critical",
    ),
    Rule(
        id="google-api-key",
        name="Google API key",
        pattern=re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
        severity="high",
    ),
    Rule(
        id="sendgrid-key",
        name="SendGrid API key",
        pattern=re.compile(r"\bSG\.[A-Za-z0-9_\-]{16,32}\.[A-Za-z0-9_\-]{16,64}\b"),
        severity="critical",
    ),
    Rule(
        id="npm-token",
        name="npm token",
        pattern=re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"),
        severity="high",
    ),
    Rule(
        id="digitalocean-token",
        name="DigitalOcean token",
        pattern=re.compile(r"\bdop_v1_[a-f0-9]{64}\b"),
        severity="critical",
    ),
    Rule(
        id="jwt",
        name="JSON Web Token",
        pattern=re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"),
        severity="medium",
    ),
    Rule(
        id="db-connection-string",
        name="Database connection string with password",
        pattern=re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:@/]{1,64}:([^\s@/]{3,128})@",
            re.I,
        ),
        severity="high",
        group=1,
        redaction="full",
    ),
    Rule(
        id="bearer-token",
        name="Bearer token",
        pattern=re.compile(r"\bBearer\s+([A-Za-z0-9\-._~+/]{20,}={0,2})"),
        severity="medium",
        group=1,
        entropy_min=3.2,
    ),
    Rule(
        id="basic-auth-url",
        name="Credentials embedded in a URL",
        pattern=re.compile(
            r"""\b[a-z][a-z0-9+.\-]*://[^\s/:@"'<>]{2,64}:[^\s/@"'<>]{3,128}@""",
            re.I,
        ),
        severity="high",
    ),
    GENERIC_RULE,
)


def load_rules(path: str | Path, base: Sequence[Rule] = BUILTIN_RULES) -> Tuple[Rule, ...]:
    """Load custom rules from JSON and put them ahead of the built-ins.

    File shape::

        {"rules": [{"id": "acme-token", "name": "Acme API token",
                    "pattern": "acme_[a-z0-9]{32}", "severity": "high",
                    "entropy_min": 3.0, "group": 1}]}

    Custom rules come first so an engagement-specific pattern claims its value
    before a generic built-in rule reports it under a vaguer name.
    """
    target = Path(path)
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read rules file {target}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{target} is not valid JSON: {exc}") from exc

    entries = data.get("rules") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ValueError(f"{target}: expected a list under 'rules'")

    custom: List[Rule] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"{target}: rule {index} is not an object")
        missing = {"id", "pattern"} - set(entry)
        if missing:
            raise ValueError(f"{target}: rule {index} missing {', '.join(sorted(missing))}")
        try:
            compiled = re.compile(entry["pattern"])
        except re.error as exc:
            raise ValueError(f"{target}: rule {entry['id']} has an invalid pattern: {exc}") from exc
        custom.append(
            Rule(
                id=str(entry["id"]),
                name=str(entry.get("name") or entry["id"]),
                pattern=compiled,
                severity=str(entry.get("severity", "medium")),
                entropy_min=float(entry.get("entropy_min", 0.0)),
                group=int(entry.get("group", 0)),
            )
        )
    return tuple(custom) + tuple(base)


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_text(
    text: str,
    path: str = "<text>",
    rules: Sequence[Rule] = BUILTIN_RULES,
    min_entropy: Optional[float] = None,
) -> List[Finding]:
    """Scan one document, returning findings in file order.

    ``min_entropy`` overrides every rule's own threshold and is meant for
    callers who want to sweep a whole directory at a stricter setting.
    """
    found: List[Finding] = []
    seen: set = set()
    seen_values: set = set()
    reported_spans: List[Tuple[int, int]] = []
    ignore = {v.lower() for v in load_keywords()["ignore_values"]}
    for rule in rules:
        for match in rule.pattern.finditer(text):
            value = match.group(rule.group)
            if not value or value.lower() in ignore:
                continue
            entropy = shannon_entropy(value)
            floor = rule.entropy_min if min_entropy is None else max(min_entropy, rule.entropy_min)
            if entropy < floor:
                continue
            if is_placeholder(value):
                continue
            key = (rule.id, value)
            # A JWT also looks like a bearer token. Report the value once, under
            # the first rule that claimed it, instead of two rows for one string.
            if key in seen or value in seen_values:
                continue
            # A database URL is also a URL with credentials in it. Once any rule
            # has claimed a span, later rules stay out of it.
            start, end = match.span(rule.group)
            if any(start < taken_end and taken_start < end for taken_start, taken_end in reported_spans):
                continue
            seen.add(key)
            seen_values.add(value)
            reported_spans.append((start, end))
            found.append(
                Finding(
                    rule_id=rule.id,
                    rule_name=rule.name,
                    severity=rule.severity,
                    path=path,
                    line=_line_of(text, match.start(rule.group)),
                    preview=redact(value) if rule.redaction != "full" else "…",
                    entropy=entropy,
                )
            )
    found.sort(key=lambda f: (f.path, f.line))
    return found


def scan_corpus(
    corpus: Iterable[Tuple[str, str]],
    rules: Sequence[Rule] = BUILTIN_RULES,
    min_entropy: Optional[float] = None,
) -> List[Finding]:
    """Scan ``(path, text)`` pairs and return one sorted list of findings."""
    findings: List[Finding] = []
    for path, text in corpus:
        findings.extend(scan_text(text, path=path, rules=rules, min_entropy=min_entropy))
    findings.sort(key=lambda f: (f.path, f.line, f.rule_id))
    return findings
