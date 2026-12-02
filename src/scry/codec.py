"""Decode the layers that hide an obvious value.

Recon output is full of values that were base64'd, URL-encoded, hex-encoded,
or all three, because someone thought that was the same thing as encryption.
This module peels those layers and reports each step, so the decoded value in
a report can be traced back to the exact transformation that produced it.

Nothing here verifies signatures. A decoded JWT tells you what the token
*claims*, not that it is genuine — say so in the write-up.
"""

from __future__ import annotations

import base64
import binascii
import codecs
import json
import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote

__all__ = [
    "DecodeError",
    "b64_decode",
    "decode_chain",
    "encode",
    "hex_decode",
    "is_jwt",
    "jwt_decode",
    "rot13",
    "url_decode",
]

#: Longest chain ``decode_chain`` will follow before assuming it is looping.
MAX_LAYERS = 6

_B64_RE = re.compile(r"^[A-Za-z0-9_\-+/=\s]+$")
_HEX_RE = re.compile(r"^(?:[0-9a-fA-F]{2}){3,}$")


class DecodeError(ValueError):
    """Raised when a value is not the encoding the caller asked for."""


def _printable(text: str) -> bool:
    """True when the text is mostly readable: no control bytes, sane ratio."""
    if not text:
        return False
    good = sum(1 for ch in text if ch.isprintable() or ch in "\r\n\t")
    return good / len(text) >= 0.95


def _pad(text: str) -> str:
    return text + "=" * (-len(text) % 4)


def b64_decode(text: str) -> str:
    """Decode standard or URL-safe base64, with or without padding."""
    compact = "".join(text.split())
    if not _B64_RE.match(compact):
        raise DecodeError("not base64: contains characters outside the alphabet")
    padded = _pad(compact.replace("-", "+").replace("_", "/"))
    try:
        raw = base64.b64decode(padded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise DecodeError(f"not base64: {exc}") from exc
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def url_decode(text: str) -> str:
    """Percent-decode, including ``+`` as space."""
    if "%" not in text and "+" not in text:
        raise DecodeError("no percent-escapes or plus signs to decode")
    out = unquote(text.replace("+", " "))
    if out == text:
        raise DecodeError("nothing changed after percent-decoding")
    return out


def hex_decode(text: str) -> str:
    """Decode an even-length hex string, with or without ``0x`` / spaces."""
    compact = "".join(text.split())
    if compact.lower().startswith("0x"):
        compact = compact[2:]
    if not _HEX_RE.match(compact):
        raise DecodeError("not hex: expected an even number of hex digits")
    try:
        return bytes.fromhex(compact).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise DecodeError(f"not hex: {exc}") from exc


def rot13(text: str) -> str:
    """Classical ROT13. Symmetric, so this both encodes and decodes."""
    return codecs.encode(text, "rot_13")


def is_jwt(text: str) -> bool:
    """True when the value has the three-part shape of a JWT."""
    parts = text.strip().split(".")
    if len(parts) != 3:
        return False
    return parts[0].startswith("eyJ") or parts[1].startswith("eyJ")


def jwt_decode(token: str) -> Dict[str, object]:
    """Decode a JWT's header and payload **without verifying the signature**."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise DecodeError("not a JWT: expected three dot-separated parts")
    decoded: Dict[str, object] = {}
    for name, chunk in (("header", parts[0]), ("payload", parts[1])):
        try:
            decoded[name] = json.loads(b64_decode(chunk))
        except (DecodeError, json.JSONDecodeError) as exc:
            raise DecodeError(f"JWT {name} is not base64 JSON: {exc}") from exc
    decoded["signature_present"] = bool(parts[2])
    return decoded


def decode_chain(text: str, max_layers: int = MAX_LAYERS) -> Tuple[str, List[str]]:
    """Peel encodings until nothing changes. Returns ``(value, steps)``.

    Each step is tried in a fixed order and a step only counts when it produces
    printable text, which stops a base64 attempt from turning a hex string into
    binary noise and marching on from there.
    """
    current = text.strip()
    steps: List[str] = []
    attempts = (
        ("url", url_decode),
        ("base64", b64_decode),
        ("hex", hex_decode),
    )
    for _ in range(max_layers):
        progressed = False
        for name, func in attempts:
            try:
                candidate = func(current)
            except DecodeError:
                continue
            if candidate == current or not _printable(candidate):
                continue
            current = candidate
            steps.append(name)
            progressed = True
            break
        if not progressed:
            break
    return current, steps


def encode(kind: str, text: str) -> str:
    """Encode ``text`` as one of the supported kinds. Used for test fixtures."""
    if kind == "base64":
        return base64.b64encode(text.encode()).decode()
    if kind == "base64url":
        return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")
    if kind == "hex":
        return text.encode().hex()
    if kind == "rot13":
        return rot13(text)
    if kind == "url":
        from urllib.parse import quote

        return quote(text, safe="")
    raise ValueError(f"unsupported encoding: {kind!r}")
