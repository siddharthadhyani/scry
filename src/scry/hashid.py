"""Identify a hash by its shape, because the shape is all you have.

A 32-character hex string could be MD5, NTLM, MD5crypt or a truncated
something else. The honest answer is a ranked list with a confidence, not a
single guess — a false "it is MD5" sends a cracking run down the wrong path
for hours.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

__all__ = ["Candidate", "identify"]

_HEX32 = re.compile(r"^[a-fA-F0-9]{32}$")
_HEX40 = re.compile(r"^[a-fA-F0-9]{40}$")
_HEX64 = re.compile(r"^[a-fA-F0-9]{64}$")
_HEX128 = re.compile(r"^[a-fA-F0-9]{128}$")
_UUID = re.compile(
    r"^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$"
)

#: Prefix -> (name, confidence, note). These are unambiguous: the prefix is
#: part of the crypt(3) format, not a guess from length.
_PREFIXES: Tuple[Tuple[str, str, float, str], ...] = (
    ("$argon2id$", "Argon2id", 0.99, "Modern password hash; expensive by design."),
    ("$argon2i$", "Argon2i", 0.99, "Modern password hash; data-independent."),
    ("$argon2d$", "Argon2d", 0.99, "Modern password hash; data-dependent."),
    ("$2a$", "bcrypt", 0.99, "Cost is the number after the prefix."),
    ("$2b$", "bcrypt", 0.99, "Cost is the number after the prefix."),
    ("$2y$", "bcrypt", 0.99, "Cost is the number after the prefix."),
    ("$6$", "sha512crypt", 0.99, "Linux /etc/shadow format."),
    ("$5$", "sha256crypt", 0.99, "Linux /etc/shadow format."),
    ("$1$", "md5crypt", 0.99, "Legacy Linux /etc/shadow format; trivially cracked."),
    ("$y$", "yescrypt", 0.99, "Default on newer Debian/Ubuntu."),
    ("$apr1$", "Apache MD5 (apr1)", 0.99, "htpasswd format."),
    ("{SSHA}", "LDAP SSHA", 0.99, "Base64 of SHA1 digest + salt."),
    ("{SHA}", "LDAP SHA", 0.99, "Base64 of a SHA1 digest."),
    ("$pbkdf2", "PBKDF2", 0.9, "Check the iteration count in the encoded string."),
)

#: Length -> candidates, with the ambiguity made explicit.
_HEX_LENGTHS = {
    8: (("CRC-32", 0.5, "Also could be a truncated hash or a random ID."),),
    16: (("MySQL 3.23 / DES crypt", 0.4, "Short and legacy."),),
    32: (
        ("MD5", 0.55, "Most common 32-hex hash."),
        ("NTLM", 0.3, "Same length as MD5; from a Windows SAM dump."),
        ("MD5crypt (no prefix)", 0.1, "Only if it came from an old shadow file."),
    ),
    40: (
        ("SHA-1", 0.7, "Most common 40-hex hash."),
        ("MySQL 4.1+ (mysql41)", 0.15, "Prefixed with * in the database."),
        ("RIPEMD-160", 0.1, "Rare outside cryptocurrency tooling."),
    ),
    56: (("SHA-224", 0.8, "Uncommon but unambiguous by length."),),
    64: (
        ("SHA-256", 0.75, "Most common 64-hex hash."),
        ("Keccak-256 / SHA3-256", 0.15, "Distinguish by which tool produced it."),
    ),
    96: (("SHA-384", 0.85, "Unambiguous by length."),),
    128: (
        ("SHA-512", 0.8, "Most common 128-hex hash."),
        ("Whirlpool", 0.1, "Same width, different algorithm."),
    ),
}


@dataclass(frozen=True)
class Candidate:
    """One plausible algorithm for a value."""

    name: str
    confidence: float
    note: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "confidence": round(self.confidence, 2), "note": self.note}

    def __str__(self) -> str:  # pragma: no cover - display only
        return f"{self.name} ({self.confidence:.0%})"


def identify(value: str) -> List[Candidate]:
    """Return candidates for ``value``, most likely first.

    An empty list means "not a hash of any shape I know", which is a useful
    answer: it stops a random string being treated as crackable.
    """
    text = value.strip()
    if not text:
        return []

    for prefix, name, confidence, note in _PREFIXES:
        if text.startswith(prefix):
            return [Candidate(name, confidence, note)]

    if _UUID.match(text):
        return [Candidate("UUID v4-shaped identifier", 0.9, "Not a password hash; a unique ID.")]

    if _HEX32.match(text):
        return [Candidate(n, c, note) for n, c, note in _HEX_LENGTHS[32]]
    if _HEX40.match(text):
        return [Candidate(n, c, note) for n, c, note in _HEX_LENGTHS[40]]
    if _HEX64.match(text):
        return [Candidate(n, c, note) for n, c, note in _HEX_LENGTHS[64]]
    if _HEX128.match(text):
        return [Candidate(n, c, note) for n, c, note in _HEX_LENGTHS[128]]

    if re.match(r"^[a-fA-F0-9]{56}$", text):
        return [Candidate("SHA-224", 0.8, "Uncommon but unambiguous by length.")]
    if re.match(r"^[a-fA-F0-9]{96}$", text):
        return [Candidate("SHA-384", 0.85, "Unambiguous by length.")]

    if text.isdigit() and 4 <= len(text) <= 8:
        return [Candidate("Numeric PIN", 0.6, "Crackable by enumeration, not by hashcat.")]

    if re.match(r"^[A-Za-z0-9+/]{22}==$", text):
        return [Candidate("Base64-encoded 16 bytes", 0.5, "Often an MD5 digest, base64'd.")]

    return []
