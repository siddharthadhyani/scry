"""Engagement scope enforcement.

A scope file is a newline-separated allow-list. Every host that reaches a
report should pass through :class:`Scope` first, so that "I forgot this asset
was out of scope" is a compile-time-ish problem instead of a finding in the
deliverable.

Rule syntax (one per line, ``#`` starts a comment)::

    example.com            exact host only
    .example.com           example.com and every subdomain
    *.example.com          subdomains only, not the apex
    10.0.0.0/8             IPv4/IPv6 network
    !internal.example.com  exclusion, wins over an earlier inclusion

Rules are evaluated in file order and the last match wins, so a negation
written after an inclusion removes that host, exactly like a bug bounty scope
table. A host with no matching rule is out of scope.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Sequence, Tuple

__all__ = [
    "OutOfScope",
    "Rule",
    "Scope",
    "host_of",
]


class OutOfScope(ValueError):
    """Raised when a host is not covered by the engagement scope."""


_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")


def host_of(value: str) -> str:
    """Reduce a URL, ``host:port`` pair or bare host to a lowercase hostname.

    ``https://user:pw@API.Example.COM:8443/v1/x`` -> ``api.example.com``.
    IPv6 literals keep their colon form: ``[::1]:80`` -> ``::1``.
    """
    text = value.strip()
    if not text:
        return ""
    text = _SCHEME_RE.sub("", text)
    if text.startswith("//"):  # protocol-relative URL
        text = text[2:]
    # Drop path, query, fragment before touching the authority section.
    text = re.split(r"[/?#]", text, maxsplit=1)[0]
    if "@" in text:
        text = text.rsplit("@", 1)[1]
    if text.startswith("["):
        end = text.find("]")
        return text[1:end].lower() if end != -1 else text.lower()
    # A bare IPv6 address has several colons and no port to strip.
    if text.count(":") == 1:
        text = text.split(":", 1)[0]
    return text.rstrip(".").lower()


@dataclass(frozen=True)
class Rule:
    """One parsed scope line."""

    raw: str
    kind: str  # exact | suffix | subdomain | network | any
    value: str
    negated: bool = False
    network: Optional[ipaddress._BaseNetwork] = None

    def matches(self, host: str) -> bool:
        if self.kind == "any":
            return True
        if self.kind == "network":
            try:
                addr = ipaddress.ip_address(host)
            except ValueError:
                return False
            return self.network is not None and addr in self.network
        if self.kind == "exact":
            return host == self.value
        if self.kind == "suffix":  # .example.com
            return host == self.value or host.endswith("." + self.value)
        if self.kind == "subdomain":  # *.example.com
            return host.endswith("." + self.value)
        return False

    def to_dict(self) -> dict:
        return {
            "raw": self.raw,
            "kind": self.kind,
            "value": self.value,
            "negated": self.negated,
        }


def parse_rule(line: str) -> Optional[Rule]:
    """Parse one scope line, returning ``None`` for blanks and comments."""
    raw = line.strip()
    if not raw or raw.startswith("#"):
        return None
    body = raw
    negated = body.startswith("!")
    if negated:
        body = body[1:].strip()
    if not body:
        raise ValueError(f"scope rule has no target: {raw!r}")

    if body == "*":
        return Rule(raw=raw, kind="any", value="*", negated=negated)

    try:
        net = ipaddress.ip_network(body, strict=False)
    except ValueError:
        net = None
    if net is not None:
        return Rule(raw=raw, kind="network", value=str(net), negated=negated, network=net)

    if body.startswith("*."):
        value = host_of(body[2:])
        if not value:
            raise ValueError(f"scope rule has no host: {raw!r}")
        return Rule(raw=raw, kind="subdomain", value=value, negated=negated)
    if body.startswith("."):
        value = host_of(body[1:])
        if not value:
            raise ValueError(f"scope rule has no host: {raw!r}")
        return Rule(raw=raw, kind="suffix", value=value, negated=negated)
    return Rule(raw=raw, kind="exact", value=host_of(body), negated=negated)


class Scope:
    """An ordered list of scope rules with last-match-wins evaluation."""

    def __init__(self, rules: Sequence[Rule] = (), source: str = "<inline>"):
        self.rules: List[Rule] = list(rules)
        self.source = source

    # -- construction -------------------------------------------------
    @classmethod
    def from_lines(cls, lines: Iterable[str], source: str = "<inline>") -> "Scope":
        rules = [r for r in (parse_rule(line) for line in lines) if r is not None]
        return cls(rules, source=source)

    @classmethod
    def from_file(cls, path: str | Path) -> "Scope":
        p = Path(path)
        try:
            text = p.read_text(encoding="utf-8")
        except OSError as exc:  # pragma: no cover - message quality only
            raise ValueError(f"cannot read scope file {p}: {exc}") from exc
        return cls.from_lines(text.splitlines(), source=str(p))

    @classmethod
    def open_scope(cls) -> "Scope":
        """A scope that allows everything. Only for local, non-engagement use."""
        return cls([Rule(raw="*", kind="any", value="*")], source="<open>")

    # -- evaluation ---------------------------------------------------
    def decision(self, host: str) -> Optional[Rule]:
        """Return the rule that decided ``host``, or ``None`` when unscoped."""
        name = host_of(host)
        if not name:
            return None
        winner: Optional[Rule] = None
        for rule in self.rules:
            if rule.matches(name):
                winner = rule
        return winner

    def allows(self, host: str) -> bool:
        rule = self.decision(host)
        return rule is not None and not rule.negated

    def explain(self, host: str) -> str:
        rule = self.decision(host)
        if rule is None:
            return f"{host_of(host) or host}: no matching scope rule"
        verdict = "denied" if rule.negated else "allowed"
        return f"{host_of(host) or host}: {verdict} by {rule.raw!r}"

    def require(self, host: str) -> str:
        """Return the normalised host or raise :class:`OutOfScope`."""
        if not self.allows(host):
            raise OutOfScope(f"{host_of(host) or host!r} is not in scope ({self.source})")
        return host_of(host)

    def partition(self, hosts: Iterable[str]) -> Tuple[List[str], List[str]]:
        """Split hosts into (allowed, rejected), preserving order."""
        allowed: List[str] = []
        rejected: List[str] = []
        for host in hosts:
            (allowed if self.allows(host) else rejected).append(host)
        return allowed, rejected

    def __len__(self) -> int:  # pragma: no cover - trivial
        return len(self.rules)

    def __iter__(self) -> Iterator[Rule]:  # pragma: no cover - trivial
        return iter(self.rules)

    def to_dict(self) -> dict:
        return {"source": self.source, "rules": [r.to_dict() for r in self.rules]}
