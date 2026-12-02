"""Generate subdomain candidates for a domain you are authorised to test.

The generator is a pure function of a domain and a word list: no DNS, no
resolution, no guessing at what "probably exists". You get a deterministic
list, in a fixed order, that you can feed to whatever resolver your engagement
permits — or to a client who wants to know what naming convention you assumed.

Three families are produced, because real estates use all three and the gaps
between them are where forgotten hosts live:

* environment prefixes — ``dev.api.example.com``, ``staging.example.com``
* environment suffixes — ``api-dev.example.com``, ``api.staging.example.com``
* numbering — ``api1.example.com``, ``api2.example.com``
"""

from __future__ import annotations

import re
from typing import Iterable, List, Optional, Sequence

__all__ = [
    "DEFAULT_WORDS",
    "load_wordlist",
    "permute",
    "validate_domain",
]

#: The predictable names. Anything here is a convention someone wrote down.
DEFAULT_WORDS: Sequence[str] = (
    "admin",
    "api",
    "app",
    "assets",
    "auth",
    "autodiscover",
    "beta",
    "cdn",
    "ci",
    "confluence",
    "corp",
    "dashboard",
    "db",
    "demo",
    "dev",
    "docs",
    "git",
    "grafana",
    "internal",
    "intranet",
    "jenkins",
    "jira",
    "legacy",
    "mail",
    "m",
    "monitor",
    "old",
    "portal",
    "preprod",
    "prod",
    "qa",
    "smtp",
    "sql",
    "stage",
    "staging",
    "stg",
    "status",
    "test",
    "uat",
    "vpn",
    "www",
)

_DOMAIN_RE = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})+$")


def validate_domain(domain: str) -> str:
    """Normalise a bare domain, rejecting anything that is not one.

    Accepts ``Example.COM`` and a trailing dot; rejects a scheme, a port, a
    path or a single label, each with a message that says what to pass instead.
    """
    raw = domain.strip().lower().rstrip(".")
    if "://" in raw:
        raise ValueError(f"pass a bare domain, not a URL: {domain!r}")
    if "/" in raw or "?" in raw or ":" in raw:
        raise ValueError(f"pass a domain without a path or port: {domain!r}")
    if raw.startswith("*."):
        raw = raw[2:]
    if not _DOMAIN_RE.match(raw):
        raise ValueError(f"not a valid domain: {domain!r}")
    return raw


def _root_label(domain: str) -> str:
    """The first label: ``shop`` for ``shop.example.com``."""
    return domain.split(".", 1)[0]


def permute(
    domain: str,
    words: Optional[Iterable[str]] = None,
    numbers: int = 0,
) -> List[str]:
    """Return candidate hosts for ``domain`` in a stable, de-duplicated order.

    ``numbers`` adds ``<word><1..n>`` variants, which is where neglected
    ``api2`` / ``db07`` hosts usually sit.
    """
    base = validate_domain(domain)
    vocabulary = [w.strip().lower() for w in (words if words is not None else DEFAULT_WORDS)]
    vocabulary = [w for w in vocabulary if w and w != base]
    root = _root_label(base)

    candidates: List[str] = []

    def add(host: str) -> None:
        if host not in candidates:
            candidates.append(host)

    for word in vocabulary:
        add(f"{word}.{base}")
        if word != root:
            add(f"{word}-{root}.{base}")
            add(f"{root}-{word}.{base}")
            add(f"{word}.{root}.{base}")
    if numbers > 0:
        for word in vocabulary:
            for n in range(1, numbers + 1):
                add(f"{word}{n}.{base}")
    return candidates


def load_wordlist(path: str) -> List[str]:
    """Read one word per line, skipping blanks and ``#`` comments."""
    words: List[str] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            word = line.strip().lower()
            if not word or word.startswith("#"):
                continue
            words.append(word)
    return words
