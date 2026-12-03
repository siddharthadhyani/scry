# Peeling layers, with a guard

Values in recon output are base64'd, URL-encoded, hex-encoded, or all three in
sequence. `decode_chain` removes layers until nothing changes and reports the
steps it took, so the plaintext in a report can be traced back to the
transformation that produced it.

## The loop

```python
attempts = (("url", url_decode), ("base64", b64_decode), ("hex", hex_decode))
```

For up to `MAX_LAYERS` (6) iterations, each attempt is tried in that order and
the first one that changes the value is accepted. Then the loop restarts from
`url` — a base64 layer may reveal a percent-encoded string, and the order is
fixed rather than guessed.

Four guards stop the loop from producing noise:

1. **The decode must succeed.** `DecodeError` skips the attempt.
2. **The result must differ.** `candidate == current` skips it, so URL decoding
   a string with no escapes does not count as progress.
3. **The result must be printable.** `_printable` requires 95% of characters to
   be printable (or CR/LF/TAB). Without this, a hex string decoded as base64
   becomes binary and the loop marches into nonsense.
4. **Six layers.** A value that keeps decoding is either pathological or the
   chain is looping; the cap turns that into a stop.

## What each decoder accepts

| decoder | accepts | raises |
|---|---|---|
| `url_decode` | strings containing `%` or `+` | no escapes, or no change |
| `b64_decode` | standard and URL-safe alphabets, padding optional, whitespace ignored | characters outside the alphabet |
| `hex_decode` | even-length hex, optional `0x`, spaces | odd length, non-hex, or at least 3 bytes required |

The `hex_decode` minimum of three bytes is why a two-character string is never
treated as hex. The base64 decoder's tolerance of missing padding is why
URL-safe tokens from a JWT body decode without repair.

## Steps are part of the output

```text
$ scry decode 'aGVsbG8gd29ybGQ='
hello world

decoded via: base64
```

Steps are recorded on stderr and in `--json` as `"steps": ["base64"]`. A plain
value produces no steps, the value is echoed unchanged, and the exit code is 0:
"could not decode" is not an input error, because the input was readable.

## JWT mode

`decode --jwt` decodes the header and payload of a three-part token and prints
them as JSON. `--jwt` is not required when the shape is obvious:
`is_jwt` returns true for three dot-separated parts where the first or second
starts with `eyJ` (base64 of `{"`), and the CLI takes that path automatically.

```json
{
  "header": {"alg": "HS256", "typ": "JWT"},
  "payload": {"sub": "123", "role": "admin"},
  "signature_present": true
}
```

The signature is not verified, and the CLI says so on stderr: "these are the
token's claims, not proof of them". A `role: admin` claim from an unverified
token is a hint about the application's model, not evidence that the token is
valid. Put that sentence in the report.

A malformed token — not three parts, or a part that is not base64 JSON — is exit
2, because the value is not the thing you asked to decode.
