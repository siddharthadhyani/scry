"""Find text artifacts on disk and read them without surprises.

Saved recon output is a junk drawer: HAR files, minified bundles, PDFs, a
stray 200 MB tarball. Reading is limited to files that look like text, capped
at a size the caller names, and never raises on a single unreadable file —
one bad file should not abort a run over a directory of good ones.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Sequence, Tuple

__all__ = [
    "DEFAULT_MAX_BYTES",
    "TEXT_SUFFIXES",
    "iter_files",
    "looks_textual",
    "read_text",
]

#: 8 MiB. Big enough for a minified bundle, small enough that a whole
#: engagement's exports do not turn into a memory problem.
DEFAULT_MAX_BYTES = 8 * 1024 * 1024

#: Extensions worth reading. Anything else is skipped unless explicitly named.
TEXT_SUFFIXES = frozenset(
    {
        ".conf",
        ".css",
        ".csv",
        ".env",
        ".har",
        ".htm",
        ".html",
        ".ini",
        ".js",
        ".json",
        ".jsx",
        ".log",
        ".md",
        ".mjs",
        ".ndjson",
        ".pem",
        ".php",
        ".properties",
        ".py",
        ".rb",
        ".response",
        ".sh",
        ".sql",
        ".svg",
        ".toml",
        ".ts",
        ".tsx",
        ".txt",
        ".xml",
        ".yaml",
        ".yml",
    }
)

_SNIFF_BYTES = 4096


def looks_textual(path: Path) -> bool:
    """Cheap binary check: a NUL byte in the first block means "not for us"."""
    try:
        with path.open("rb") as fh:
            return b"\x00" not in fh.read(_SNIFF_BYTES)
    except OSError:
        return False


def iter_files(
    paths: Iterable[str | os.PathLike],
    suffixes: Optional[Sequence[str]] = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> Iterator[Path]:
    """Yield candidate files in a stable order.

    A path that is a file is yielded when it passes the suffix and size checks,
    even if its extension is unusual: if you named it, you meant it. A path
    that is a directory is walked, and only known text suffixes are collected.
    """
    allowed = set(suffixes) if suffixes is not None else TEXT_SUFFIXES
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            try:
                if p.stat().st_size <= max_bytes:
                    yield p
            except OSError:
                continue
            continue
        if not p.is_dir():
            continue
        for root, dirs, names in os.walk(p):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(names):
                candidate = Path(root) / name
                if candidate.suffix.lower() not in allowed:
                    continue
                try:
                    if candidate.stat().st_size > max_bytes:
                        continue
                except OSError:
                    continue
                yield candidate


def read_text(path: Path, max_bytes: int = DEFAULT_MAX_BYTES) -> Optional[str]:
    """Read a file as UTF-8 text, returning ``None`` if it is not readable text.

    Undecodable bytes are replaced rather than raised: a single broken byte in a
    saved response should not hide the rest of the file from a regex scan.
    """
    try:
        data = path.read_bytes()[:max_bytes]
    except OSError:
        return None
    if b"\x00" in data[:_SNIFF_BYTES]:
        return None
    return data.decode("utf-8", errors="replace")


def load_corpus(
    paths: Iterable[str | os.PathLike],
    suffixes: Optional[Sequence[str]] = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> List[Tuple[str, str]]:
    """Read every candidate file into ``(display_path, text)`` pairs."""
    out: List[Tuple[str, str]] = []
    for path in iter_files(paths, suffixes=suffixes, max_bytes=max_bytes):
        text = read_text(path, max_bytes=max_bytes)
        if text is None:
            continue
        out.append((str(path), text))
    return out
