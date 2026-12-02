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
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

__all__ = [
    "Endpoint",
    "extract_endpoints",
    "find_absolute_urls",
    "find_relative_paths",
    "is_static",
    "iter_endpoints",
    "normalize_url",
    "resolve",
]

#: Ports implied by the scheme; ``:443`` on an https URL is noise.
DEFAULT_PORTS = {"http": "80", "https": "443"}

#: Query keys that identify a click, not a resource. They defeat de-duplication:
#: the same page appears once per campaign.
TRACKING_PARAMS = frozenset(
    {
        "_ga",
        "dclid",
        "fbclid",
        "gclid",
        "igshid",
        "mc_cid",
        "mc_eid",
        "msclkid",
        "ref_src",
        "spm",
        "utm_campaign",
        "utm_content",
        "utm_medium",
        "utm_source",
        "utm_term",
        "yclid",
    }
)

#: File types that are never an attack surface, only page weight.
STATIC_EXTENSIONS = frozenset(
    {
        ".avif",
        ".bmp",
        ".css",
        ".eot",
        ".gif",
        ".ico",
        ".jpeg",
        ".jpg",
        ".map",
        ".mp3",
        ".mp4",
        ".ogg",
        ".otf",
        ".png",
        ".svg",
        ".ttf",
        ".webm",
        ".webp",
        ".woff",
        ".woff2",
    }
)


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
    r"""["'`]((?:\.{0,2}/)[A-Za-z0-9._~%!$&'()*+,;=:@/?\-]{0,300})["'`]"""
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


def normalize_url(url: str, drop_tracking: bool = True) -> str:
    """Canonicalise a URL so the same resource compares equal to itself.

    Lowercases scheme and host, removes the scheme's default port, removes the
    fragment, sorts the query string, and (by default) drops click-tracking
    keys. Path case is preserved — servers do care about it.
    """
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    netloc = parts.netloc
    default = DEFAULT_PORTS.get(scheme)
    if default and netloc.endswith(":" + default):
        netloc = netloc[: -len(default) - 1]
    netloc = netloc.lower()
    path = parts.path or "/"
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    if drop_tracking:
        pairs = [(k, v) for k, v in pairs if k.lower() not in TRACKING_PARAMS]
    pairs.sort(key=lambda kv: (kv[0], kv[1]))
    # Keep sub-delimiters readable: "fields=email,role" beats "email%2Crole" in
    # a report, and both are the same URL to the server.
    query = urlencode(pairs, safe=",:@!$'()*+/")
    return urlunsplit((scheme, netloc, path, query, ""))


def is_static(url: str) -> bool:
    """True when the URL's path ends in an image/font/media/asset extension."""
    path = urlsplit(url).path.lower()
    dot = path.rfind(".")
    if dot == -1:
        return False
    return path[dot:] in STATIC_EXTENSIONS


def resolve(relative: str, base: str) -> Optional[str]:
    """Resolve a relative route against a base URL; ``None`` if unusable."""
    joined = urljoin(base, relative)
    if urlsplit(joined).scheme.lower() not in ("http", "https"):
        return None
    return joined


def extract_endpoints(
    text: str,
    base: Optional[str] = None,
    skip_static: bool = True,
    drop_tracking: bool = True,
) -> List[Endpoint]:
    """Extract every endpoint in ``text``, de-duplicated by URL, in order.

    Relative routes are only collected when ``base`` is given, because an
    unresolvable ``/api/v1/x`` cannot be attributed to a host and would pollute
    the inventory with paths from every site you ever saved.
    """
    candidates = list(find_absolute_urls(text))
    if base:
        for rel in find_relative_paths(text):
            resolved = resolve(rel, base)
            if resolved:
                candidates.append(resolved)

    seen: set = set()
    out: List[Endpoint] = []
    for url in candidates:
        if skip_static and is_static(url):
            continue
        canonical = normalize_url(url, drop_tracking=drop_tracking)
        if canonical in seen:
            continue
        seen.add(canonical)
        out.append(
            Endpoint(url=canonical, params=_params_of(canonical), host=_host_of(canonical))
        )
    return out


def iter_endpoints(
    texts: Iterable[Tuple[str, str]],
    base: Optional[str] = None,
    skip_static: bool = True,
) -> List[Endpoint]:
    """Extract from ``(source_name, text)`` pairs, keeping first occurrence."""
    seen: set = set()
    out: List[Endpoint] = []
    for _source, text in texts:
        for ep in extract_endpoints(text, base=base, skip_static=skip_static):
            if ep.url in seen:
                continue
            seen.add(ep.url)
            out.append(ep)
    return out
