# Hash identification

`hashid.identify` answers "what might this be", never "what is this". Every
result is a ranked list with a confidence, because a wrong confident answer
sends a cracking run down the wrong path for hours.

## Prefixed formats

A prefix is part of the `crypt(3)` format, not a guess, so these carry 0.99.
Matching is a case-sensitive `startswith` on the stripped input, and the first
prefix that matches wins.

| prefix | candidate | note |
|---|---|---|
| `$argon2id$` | Argon2id | modern, expensive by design |
| `$argon2i$` | Argon2i | data-independent |
| `$argon2d$` | Argon2d | data-dependent |
| `$2a$`, `$2b$`, `$2y$` | bcrypt | cost is the number after the prefix |
| `$6$` | sha512crypt | Linux `/etc/shadow` |
| `$5$` | sha256crypt | Linux `/etc/shadow` |
| `$1$` | md5crypt | legacy, trivially cracked |
| `$y$` | yescrypt | default on newer Debian/Ubuntu |
| `$apr1$` | Apache MD5 (apr1) | `htpasswd` format |
| `{SSHA}` | LDAP SSHA | base64 of SHA1 digest + salt |
| `{SHA}` | LDAP SHA | base64 of a SHA1 digest |
| `$pbkdf2` | PBKDF2 | 0.9; check the iteration count |

Note `{SSHA}` and `{SHA}` are uppercase; `{ssha}` is not matched.

## Hex lengths

| length | candidates (confidence) |
|---|---|
| 32 | MD5 (0.55), NTLM (0.30), MD5crypt without prefix (0.10) |
| 40 | SHA-1 (0.70), MySQL 4.1+ (0.15), RIPEMD-160 (0.10) |
| 56 | SHA-224 (0.80) |
| 64 | SHA-256 (0.75), Keccak-256 / SHA3-256 (0.15) |
| 96 | SHA-384 (0.85) |
| 128 | SHA-512 (0.80), Whirlpool (0.10) |

Confidences within a length do not sum to 1; they express relative plausibility,
not a probability distribution. The notes column says how to separate them: by
the source system, not by the string.

## Other shapes

| shape | candidate | confidence |
|---|---|---|
| `8-4-4-4-12` hex UUID | UUID v4-shaped identifier | 0.90 |
| 4–8 digits | Numeric PIN | 0.60 |
| 22 base64 characters + `==` | Base64-encoded 16 bytes (often a base64'd MD5) | 0.50 |
| anything else | none | — |

A UUID is not a password hash. It is reported at 0.90 with that note so the
distinction is visible, and the command still exits 0 because a shape matched.

## Known gap: 8 and 16 hex characters

`_HEX_LENGTHS` contains entries for length 8 (CRC-32) and 16 (MySQL 3.23 / DES
crypt), but `identify` never consults them: after the prefix and UUID checks it
tests only 32, 40, 64 and 128, then 56 and 96. The 8- and 16-character branches
were written and never wired up.

Measured consequence:

```text
$ scry hashid d41d8cd9
no known hash shape matched
$ echo $?
1
```

That is a gap, not a design decision. It is recorded in
[limitations.md](limitations.md) so a reader does not conclude their value is
unrecognisable when it is merely short.

## What the command will not do

- Crack, look up or query a hash. There is no network path.
- Resolve `MD5` vs `NTLM` for a 32-hex string. Only the source system can.
- Accept a hash with whitespace inside it; the input is stripped at both ends
  only.
- Return a single best guess. Multiple candidates are the honest answer, and the
  CLI says so: "ambiguous by design".
