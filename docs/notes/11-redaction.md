# A preview is for locating, not reading

Every finding stores a redacted preview instead of the matched value. The
redaction happens inside `scan_text` before the `Finding` is constructed, so
there is no code path that carries a raw credential into a renderer. A report can
be attached to a ticket without becoming the leak it documents.

## Thresholds

| matched length | preview | example |
|---|---|---|
| ≥ 16 | first 4 + `…` + last 4 | `AKIAZ7Q2LMN4PQRSTUVW` → `AKIA…TUVW` |
| 8–15 | first 2 + `…` + last 2 | `abcd1234` → `ab…34` |
| < 8 | `…` | `hunter2` → `…` |
| rule with `redaction="full"` | `…` | database passwords |

The reasoning is arithmetic: showing four of ten characters is most of the
secret, so the window narrows with the value. At 16 characters, four plus four
still leaves eight unknown, which is enough to locate the match in a file and not
enough to use it.

Measured examples from `scry secrets examples/`:

```text
severity  rule                                    value
--------  --------------------------------------  ---------
medium    High-entropy value assigned …           Zq8v…9xD3
high      Credentials embedded in a URL           http…lue@
high      Database connection string with password  …
medium    JSON Web Token                          eyJh…ZGVy
```

The database password is masked entirely. Its preview cannot help you find the
line by value, which is the point: a connection string's password is the field
most likely to be reused, and the location (`path:line`) is already in the
finding.

## What is not redacted

- **`extract` output.** A URL with `user:password@` is printed verbatim, because
  `extract` is an inventory of what the artifact said. The
  `examples/leaky-config.json` webhook URL appears in full in the extract table
  and redacted in the secrets table. If you paste an extract into a ticket, read
  the URLs first.
- **`headers` details.** Header values are quoted as captured. A response that
  sets a session cookie in a header will show the cookie name and attributes,
  not the value (the cookie check only lists names).
- **Decoded values.** `decode` exists to print the plaintext; redaction would
  make it useless. Treat its stdout as sensitive.
- **`--json` entropy.** Entropy is stored for the finding; it can narrow down a
  brute-force search, but only for values whose redaction already leaves the
  shape visible.

## The test that pins it

`tests/test_cli.py::test_json_output_never_contains_the_full_secret` writes an
AWS key, runs `secrets --json`, and asserts the full key is absent from stdout
while the finding count is 1. That test is the contract: an output mode that
leaks is a failing test, not a review comment.
