"""Audit the security headers of a saved HTTP response.

Input is a file you already captured — from a proxy, ``curl -i``, a HAR export
converted to text — because the point of an offline tool is that the finding
is reproducible from the artifact, not from a live request that may behave
differently tomorrow.

Each check yields a status (pass/warn/fail), a severity that decides its
weight in the score, and advice phrased as the header value to send.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "Audit",
    "Check",
    "RawResponse",
    "audit",
    "audit_response",
    "grade_for",
    "parse_cookie",
    "parse_raw_response",
]

#: Points lost by a failed check of each severity.
WEIGHTS = {"critical": 25, "high": 15, "medium": 8, "low": 3}

#: Half weight: a warning is worth looking at, not worth failing the host for.
WARN_DISCOUNT = 0.5

_STATUS_LINE_RE = re.compile(r"^HTTP/\d(?:\.\d)?\s+(\d{3})(?:\s+(.*))?$", re.I)


@dataclass(frozen=True)
class Check:
    """One verdict about one header."""

    id: str
    title: str
    status: str  # pass | warn | fail | info
    severity: str
    detail: str
    advice: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "status": self.status,
            "severity": self.severity,
            "detail": self.detail,
            "advice": self.advice,
        }


@dataclass
class Audit:
    """The full set of checks for one response, plus the resulting grade."""

    checks: List[Check] = field(default_factory=list)
    score: int = 100
    grade: str = "A"

    def counts(self) -> Dict[str, int]:
        counts = {"pass": 0, "warn": 0, "fail": 0, "info": 0}
        for check in self.checks:
            counts[check.status] = counts.get(check.status, 0) + 1
        return counts

    def failing(self) -> List[Check]:
        return [c for c in self.checks if c.status == "fail"]

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "grade": self.grade,
            "counts": self.counts(),
            "checks": [c.to_dict() for c in self.checks],
        }


@dataclass(frozen=True)
class RawResponse:
    """A captured response split into the parts an audit needs."""

    status_line: str
    status_code: int
    headers: Dict[str, List[str]]
    body: str = ""

    def get(self, name: str, default: Optional[str] = None) -> Optional[str]:
        values = self.headers.get(name.lower())
        return values[0] if values else default

    def get_all(self, name: str) -> List[str]:
        return list(self.headers.get(name.lower(), ()))


def parse_raw_response(raw: str) -> RawResponse:
    """Parse a ``curl -i`` style response, tolerating folded and repeated headers.

    A leading request line (``GET / HTTP/1.1``) and its request headers are
    skipped, so pasting a whole proxied exchange still works.
    """
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    status_index = None
    for i, line in enumerate(lines):
        if _STATUS_LINE_RE.match(line.strip()):
            status_index = i
            break
    if status_index is None:
        raise ValueError("no HTTP status line found in input")

    status_line = lines[status_index].strip()
    match = _STATUS_LINE_RE.match(status_line)
    assert match is not None
    status_code = int(match.group(1))

    headers: Dict[str, List[str]] = {}
    body_start = len(lines)
    last_key: Optional[str] = None
    for i in range(status_index + 1, len(lines)):
        line = lines[i]
        if not line.strip():
            body_start = i + 1
            break
        if line.startswith((" ", "\t")) and last_key:  # obs-fold continuation
            headers[last_key][-1] += " " + line.strip()
            continue
        if ":" not in line:
            body_start = i
            break
        key, _, value = line.partition(":")
        last_key = key.strip().lower()
        headers.setdefault(last_key, []).append(value.strip())

    body = "\n".join(lines[body_start:])
    return RawResponse(status_line=status_line, status_code=status_code, headers=headers, body=body)


def grade_for(score: int) -> str:
    """Map a 0-100 score to a letter. F is anything under 60."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _csp_check(csp: Optional[str]) -> Check:
    if not csp:
        return Check(
            id="csp",
            title="Content-Security-Policy",
            status="fail",
            severity="high",
            detail="Header absent; any injected script runs.",
            advice="Start with default-src 'self'; add script-src explicitly. Never add 'unsafe-eval'.",
        )
    weak = [token for token in ("unsafe-inline", "unsafe-eval") if token in csp]
    wildcard = "*" in csp.replace("*.", "")
    if weak or wildcard:
        found = ", ".join(weak + (["*"] if wildcard else []))
        return Check(
            id="csp",
            title="Content-Security-Policy",
            status="warn",
            severity="high",
            detail=f"CSP present but weakened by {found}.",
            advice="Replace 'unsafe-inline' with a nonce or hash; drop wildcard sources.",
        )
    return Check(
        id="csp",
        title="Content-Security-Policy",
        status="pass",
        severity="high",
        detail="CSP present without obvious escape hatches.",
    )


def _hsts_check(hsts: Optional[str]) -> Check:
    if not hsts:
        return Check(
            id="hsts",
            title="Strict-Transport-Security",
            status="fail",
            severity="medium",
            detail="Header absent; the first request can be downgraded to http.",
            advice="Strict-Transport-Security: max-age=31536000; includeSubDomains",
        )
    max_age = re.search(r"max-age\s*=\s*(\d+)", hsts, re.I)
    age = int(max_age.group(1)) if max_age else 0
    problems = []
    if age < 15_552_000:
        problems.append(f"max-age={age} is under 180 days")
    if "includesubdomains" not in hsts.lower():
        problems.append("includeSubDomains missing")
    if problems:
        return Check(
            id="hsts",
            title="Strict-Transport-Security",
            status="warn",
            severity="medium",
            detail="; ".join(problems) + ".",
            advice="Use max-age=31536000; includeSubDomains, and add preload once stable.",
        )
    return Check(
        id="hsts",
        title="Strict-Transport-Security",
        status="pass",
        severity="medium",
        detail=f"max-age={age} with includeSubDomains.",
    )


def _nosniff_check(value: Optional[str]) -> Check:
    if value and value.strip().lower() == "nosniff":
        return Check(
            id="x-content-type-options",
            title="X-Content-Type-Options",
            status="pass",
            severity="low",
            detail="nosniff is set.",
        )
    return Check(
        id="x-content-type-options",
        title="X-Content-Type-Options",
        status="fail",
        severity="low",
        detail="Header absent or not nosniff; browsers may sniff a response into an active type.",
        advice="X-Content-Type-Options: nosniff",
    )


def _frame_check(xfo: Optional[str], csp: Optional[str]) -> Check:
    csp_frames = "frame-ancestors" in (csp or "").lower()
    xfo_ok = (xfo or "").strip().lower() in ("deny", "sameorigin")
    if xfo_ok and csp_frames:
        return Check(
            id="framing",
            title="Clickjacking protection",
            status="pass",
            severity="medium",
            detail="Both X-Frame-Options and CSP frame-ancestors are set.",
        )
    if xfo_ok or csp_frames:
        return Check(
            id="framing",
            title="Clickjacking protection",
            status="warn",
            severity="medium",
            detail="Only one of X-Frame-Options and CSP frame-ancestors is set.",
            advice="Send Content-Security-Policy: frame-ancestors 'none' alongside X-Frame-Options: DENY.",
        )
    return Check(
        id="framing",
        title="Clickjacking protection",
        status="fail",
        severity="medium",
        detail="Page can be framed by any origin.",
        advice="Content-Security-Policy: frame-ancestors 'none'",
    )


def _referrer_check(value: Optional[str]) -> Check:
    if not value:
        return Check(
            id="referrer-policy",
            title="Referrer-Policy",
            status="warn",
            severity="low",
            detail="Header absent; browser default leaks full URLs cross-origin in some paths.",
            advice="Referrer-Policy: strict-origin-when-cross-origin",
        )
    policy = value.strip().lower()
    if "unsafe-url" in policy:
        return Check(
            id="referrer-policy",
            title="Referrer-Policy",
            status="warn",
            severity="low",
            detail="unsafe-url sends the full path and query to every destination.",
            advice="Referrer-Policy: strict-origin-when-cross-origin",
        )
    return Check(
        id="referrer-policy",
        title="Referrer-Policy",
        status="pass",
        severity="low",
        detail=f"Policy is {policy}.",
    )


#: Cookie names that carry a session or a credential. Losing these to script
#: is account takeover, so the check is stricter for them.
SESSION_COOKIE_HINTS = (
    "session",
    "sess",
    "sid",
    "auth",
    "token",
    "jwt",
    "remember",
    "login",
    "csrf",
)


def _is_session_cookie(name: str) -> bool:
    low = name.lower()
    return any(hint in low for hint in SESSION_COOKIE_HINTS)


def parse_cookie(set_cookie: str) -> Tuple[str, Dict[str, str]]:
    """Split a Set-Cookie value into ``(name, attributes)``.

    Attribute keys are lowercased and flag attributes map to ``""``.
    """
    parts = [p.strip() for p in set_cookie.split(";") if p.strip()]
    if not parts:
        return "", {}
    name = parts[0].split("=", 1)[0].strip()
    attrs: Dict[str, str] = {}
    for part in parts[1:]:
        key, _, value = part.partition("=")
        attrs[key.strip().lower()] = value.strip()
    return name, attrs


def _cookie_checks(set_cookies: Sequence[str]) -> List[Check]:
    """Aggregate cookie problems by issue, not by cookie.

    A page that sets forty cookies should produce at most a handful of checks;
    per-cookie rows bury the one that matters.
    """
    if not set_cookies:
        return []
    no_httponly_session: List[str] = []
    no_httponly_other: List[str] = []
    no_secure: List[str] = []
    no_samesite: List[str] = []
    none_without_secure: List[str] = []

    for raw in set_cookies:
        name, attrs = parse_cookie(raw)
        if not name:
            continue
        if "httponly" not in attrs:
            (no_httponly_session if _is_session_cookie(name) else no_httponly_other).append(name)
        if "secure" not in attrs:
            no_secure.append(name)
        samesite = attrs.get("samesite", "")
        if not samesite:
            no_samesite.append(name)
        elif samesite.lower() == "none" and "secure" not in attrs:
            none_without_secure.append(name)

    checks: List[Check] = []
    if no_httponly_session:
        checks.append(
            Check(
                id="cookie-httponly-session",
                title="Session cookie readable by script",
                status="fail",
                severity="high",
                detail="Missing HttpOnly on: " + ", ".join(sorted(no_httponly_session)[:8]),
                advice="Add HttpOnly to every cookie that carries a session or token.",
            )
        )
    if no_httponly_other:
        checks.append(
            Check(
                id="cookie-httponly",
                title="Cookie without HttpOnly",
                status="warn",
                severity="low",
                detail="Missing HttpOnly on: " + ", ".join(sorted(no_httponly_other)[:8]),
                advice="Default to HttpOnly; drop it only for cookies the client must read.",
            )
        )
    if no_secure:
        checks.append(
            Check(
                id="cookie-secure",
                title="Cookie without Secure",
                status="warn",
                severity="medium",
                detail="Sent over plain http: " + ", ".join(sorted(no_secure)[:8]),
                advice="Add Secure and serve the host over https only.",
            )
        )
    if none_without_secure:
        checks.append(
            Check(
                id="cookie-samesite-none",
                title="SameSite=None without Secure",
                status="fail",
                severity="medium",
                detail="Browser will reject: " + ", ".join(sorted(none_without_secure)[:8]),
                advice="SameSite=None requires Secure, or the cookie is silently dropped.",
            )
        )
    if no_samesite:
        checks.append(
            Check(
                id="cookie-samesite",
                title="Cookie without SameSite",
                status="warn",
                severity="low",
                detail="Relies on browser default (Lax): " + ", ".join(sorted(no_samesite)[:8]),
                advice="Set SameSite=Lax explicitly; the default differs across browsers.",
            )
        )
    return checks


#: Headers that name software or, worse, a version number. Fingerprinting is
#: the first step of matching a target to a known CVE.
BANNER_HEADERS = (
    "server",
    "x-powered-by",
    "x-aspnet-version",
    "x-aspnetmvc-version",
    "x-generator",
    "x-drupal-cache",
    "x-varnish",
    "via",
)

#: Headers that should never appear in a production response at all.
DEBUG_HEADERS = (
    "x-debug-token",
    "x-debug-token-link",
    "x-php-debug",
    "x-backend-server",
    "x-runtime",
)


def _banner_checks(lowered: Mapping[str, str]) -> List[Check]:
    checks: List[Check] = []
    noisy = []
    for name in BANNER_HEADERS:
        value = lowered.get(name)
        if not value:
            continue
        # "nginx" is fine; "nginx/1.18.0" tells an attacker which CVE to try.
        if re.search(r"\d+\.\d+", value) or name in ("x-powered-by", "x-aspnet-version"):
            noisy.append(f"{name}: {value}")
    if noisy:
        checks.append(
            Check(
                id="version-banner",
                title="Software version disclosed",
                status="warn",
                severity="low",
                detail="; ".join(sorted(noisy)[:6]),
                advice="Strip version tokens in the reverse proxy (server_tokens off) and drop X-Powered-By.",
            )
        )

    debug = [name for name in DEBUG_HEADERS if lowered.get(name)]
    if debug:
        checks.append(
            Check(
                id="debug-header",
                title="Debug header left enabled",
                status="fail",
                severity="high",
                detail="Present: " + ", ".join(sorted(debug)),
                advice="Disable the profiler/debug toolbar in production.",
            )
        )
    return checks


def _permissions_check(value: Optional[str]) -> Check:
    if value:
        return Check(
            id="permissions-policy",
            title="Permissions-Policy",
            status="pass",
            severity="low",
            detail="Present; powerful browser features are restricted explicitly.",
        )
    return Check(
        id="permissions-policy",
        title="Permissions-Policy",
        status="warn",
        severity="low",
        detail="Header absent; frames and third parties are not limited in what they may request.",
        advice="Permissions-Policy: camera=(), microphone=(), geolocation=()",
    )


def _cors_check(origin: Optional[str], credentials: Optional[str]) -> Optional[Check]:
    """Judge CORS from response headers alone.

    Without the request's ``Origin`` we cannot tell a fixed allow-list entry
    from a reflected one, so a specific origin is reported as informational
    and wildcard-plus-credentials is the only failure.
    """
    if not origin:
        return None
    allow_creds = (credentials or "").strip().lower() == "true"
    if origin.strip() == "*" and allow_creds:
        return Check(
            id="cors",
            title="CORS wildcard with credentials",
            status="fail",
            severity="critical",
            detail="Access-Control-Allow-Origin: * together with Allow-Credentials: true.",
            advice="Echo an explicit allow-listed origin instead of *; never pair * with credentials.",
        )
    if origin.strip() == "*":
        return Check(
            id="cors",
            title="CORS wildcard",
            status="warn",
            severity="medium",
            detail="Access-Control-Allow-Origin: * lets any site read unauthenticated responses.",
            advice="Restrict to the origins that actually need cross-origin reads.",
        )
    return Check(
        id="cors",
        title="CORS allow-listed origin",
        status="info",
        severity="low",
        detail=f"Allow-Origin: {origin.strip()} (check whether it reflects the request Origin).",
    )


def audit(headers: Mapping[str, str]) -> Audit:
    """Run every header check against a lowercase-keyed header mapping."""
    lowered = {k.lower(): v for k, v in headers.items()}
    csp = lowered.get("content-security-policy")
    checks = [
        _csp_check(csp),
        _hsts_check(lowered.get("strict-transport-security")),
        _nosniff_check(lowered.get("x-content-type-options")),
        _frame_check(lowered.get("x-frame-options"), csp),
        _referrer_check(lowered.get("referrer-policy")),
        _permissions_check(lowered.get("permissions-policy")),
        *_banner_checks(lowered),
    ]
    cors = _cors_check(
        lowered.get("access-control-allow-origin"),
        lowered.get("access-control-allow-credentials"),
    )
    if cors is not None:
        checks.append(cors)
    return finalize(checks)


def audit_response(response: RawResponse) -> Audit:
    """Audit a parsed response, including its cookies."""
    lowered = {
        name: ", ".join(values) for name, values in response.headers.items()
    }
    result = audit(lowered)
    result.checks.extend(_cookie_checks(response.get_all("set-cookie")))
    return finalize(result.checks)


def finalize(checks: Sequence[Check]) -> Audit:
    """Score a list of checks and attach the grade."""
    penalty = 0.0
    for check in checks:
        weight = WEIGHTS.get(check.severity, 5)
        if check.status == "fail":
            penalty += weight
        elif check.status == "warn":
            penalty += weight * WARN_DISCOUNT
    score = max(0, int(round(100 - penalty)))
    return Audit(checks=list(checks), score=score, grade=grade_for(score))
