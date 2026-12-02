"""Pull endpoints out of artifacts you already have.

Input is text: a saved HTTP response, a minified JS bundle, an OpenAPI blob,
a robots.txt, a stack trace. Output is a de-duplicated inventory of URLs plus
the parameter names each one carries, which is the boring prerequisite for
every interesting question in an authorized test.

Absolute URLs are matched as they appear. Quoted relative paths (``"/api/v2/x"``)
are matched too, because that is how front-end code names its own routes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "Endpoint",
    "extract_endpoints",
    "find_absolute_urls",
    "find_relative_paths",
    "iter_endpoints",
]


@dataclass(frozen=True)
class Endpoint:
    """A URL worth knowing about, with the query parameter names it exposes."""

    url: str
    params: Tuple[str, ...] = ()
    host: str = ""

    def to_dict(self) -> dict:
        return {"url": self.url, "host": self.host, "params": list(self.params)}

    def __str__(self) -> str:  # pragma: no cover - display only
        return self.url


# Absolute URLs. Excludes characters that end a URL inside prose, JS or HTML:
# quotes, angle brackets, braces, commas in prose, and backticks.
_ABS_RE = re.compile(r"""\bhttps?://[^\s"'<>(){}\[\],;|\\^`]+""", re.IGNORECASE)

# Quoted root-relative or dot-relative paths, as written in JS/HTML/JSON.
_REL_RE = re.compile(
    r"""["'`]((?:\.{0,2}/)[A-Za-z0-9._~%!$&'()*+,;=:@/\-]{0,300})["'`]"""
)


def find_absolute_urls(text: str) -> List[str]:
    """Return absolute http(s) URLs in document order."""
    return _ABS_RE.findall(text)


def find_relative_paths(text: str) -> List[str]:
    """Return quoted relative paths (``/a/b``, ``./a``, ``../a``) in order."""
    return _REL_RE.findall(text)


def _params_of(url: str) -> Tuple[str, ...]:
    """Parameter names in the query string, sorted for stable output."""
    if "?" not in url:
        return ()
    query = url.split("?", 1)[1].split("#", 1)[0]
    names = []
    for pair in query.split("&"):
        if not pair:
            continue
        name = pair.split("=", 1)[0]
        if name and name not in names:
            names.append(name)
    return tuple(sorted(names))


def _host_of(url: str) -> str:
    from .scope import host_of  # local import keeps module import order free

    return host_of(url)


def extract_endpoints(text: str) -> List[Endpoint]:
    """Extract every endpoint in ``text``, de-duplicated by URL, in order."""
    seen: set = set()
    out: List[Endpoint] = []
    for url in find_absolute_urls(text):
        if url in seen:
            continue
        seen.add(url)
        out.append(Endpoint(url=url, params=_params_of(url), host=_host_of(url)))
    return out


def iter_endpoints(
    texts: Iterable[Tuple[str, str]],
) -> List[Endpoint]:
    """Extract from ``(source_name, text)`` pairs, keeping first occurrence."""
    seen: set = set()
    out: List[Endpoint] = []
    for _source, text in texts:
        for ep in extract_endpoints(text):
            if ep.url in seen:
                continue
            seen.add(ep.url)
            out.append(ep)
    return out
