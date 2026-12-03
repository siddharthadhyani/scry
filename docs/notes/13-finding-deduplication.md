# One string, one finding

Several rules can match the same characters. A database URL is also a URL with
credentials in it; a token in a `Authorization: Bearer` header also has the shape
of a JWT. Reporting both would double the severity of one problem and make the
count meaningless. `scan_text` applies three guards.

## Guard 1 — the same rule and value

```python
key = (rule.id, value)
if key in seen:
    continue
```

A value repeated in the same file (a token in a config and again in a log line)
is reported once. The finding keeps the first line it appeared on.

## Guard 2 — the same value under another rule

```python
seen_values: set
if value in seen_values:
    continue
```

This is what stops a JWT from being reported twice: the `jwt` rule matches the
whole token, and `bearer-token` matches the same string after the `Bearer `
prefix. Whichever rule runs first claims the value; the other is skipped.

## Guard 3 — overlapping spans

```python
reported_spans: List[Tuple[int, int]]
if any(start < taken_end and taken_start < end for taken_start, taken_end in reported_spans):
    continue
```

This is the one that handles the database URL. `db-connection-string` captures
only the password (`group=1`), and `basic-auth-url` matches the whole URL. The
password span sits inside the URL span, so once the database rule has claimed
it, the URL rule is blocked for that region.

The guards are checked in rule order, so a rule earlier in the tuple wins. Since
custom rules are prepended, an engagement rule wins over every built-in.

## The measured effect

On `examples/leaky-config.json` there are four matches across fourteen rules and
four findings:

| line | value | winner | blocked |
|---|---|---|---|
| 4 | `client_secret` value | `generic-assignment` | — |
| 5 | `https://deploy:…@hooks…` | `basic-auth-url` | generic (not a keyword key) |
| 6 | `postgres://…` | `db-connection-string` | `basic-auth-url` (span overlap) |
| 7 | JWT | `jwt` | `bearer-token` (value already seen) |

Line 5 is not a database URL, so it is not claimed by that rule; it is claimed by
the URL-credentials rule at high. Line 6's password is masked entirely because
the winning rule uses `redaction="full"` — see [11-redaction.md](11-redaction.md).

## Ordering of the result

After scanning one file, findings are sorted by `(path, line)`. After scanning a
corpus, `scan_corpus` sorts by `(path, line, rule_id)`. Two findings on the same
line therefore appear in rule-id order, which is stable but not the order in the
rule tuple. If you need the rule order, read `rules` output, which is the tuple
order.
