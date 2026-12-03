# The values that are never reported

Documentation is full of credential-shaped strings, and a scanner that reports
them is a scanner people stop reading. Three filters run before a finding is
created.

## 1. Placeholder tokens

`is_placeholder` lowercases the value and rejects it if it contains any of:

```text
example   sample    dummy     changeme    change-me
your-     your_     placeholder   redacted  xxxx
****      fake      notreal   insert
%s        {{        <
```

These are substring checks, not equality checks. `examples/leaky-config.json`
contains the word `example` — but values there are real-shaped, so they survive.
A key like `secret = "example-secret-value"` is suppressed, and so is any value
containing `fake`, including a real-looking token that happens to embed the
letters `fake` (rare, but it is a false negative by construction).

## 2. Character diversity

```python
return len(set(low)) <= 2
```

A value made of one or two distinct characters is padding, not a credential:
`aaaaaaaaaaaaaaaa`, `0000000000000000`, `abababababababab`. This catches the
lazy masks that the token list does not name.

## 3. Ignore values

`data/keywords.json` lists words that appear beside credential keys without
being credentials:

```text
false   n/a   na    none    null    number
object  string  true  undefined  unknown  nullptr
```

Matching is exact after lowercasing (`value.lower() in ignore`) and applies to
every rule, not just the generic assignment rule. It is why
`"user_type": "undefined"` in the example config is not a finding.

## Why suppression happens before entropy

Order is: ignore list, then entropy, then placeholders. The order does not change
the result, only the cost — `is_placeholder` is a cheap string test, and entropy
is computed on every surviving match. Placeholders are rare in a real corpus and
common in documentation, so the cheap filter is skipped for them rather than
paid for.

## The cost of silence

Every filter here is a false negative by design. A real credential whose value
contains `sample`, `insert` or `<` will not be reported, and neither will one
whose value is `aaaaaaaa`. That trade keeps the output short enough to be read,
and it is the reason `scry` documents itself as an organiser rather than a
scanner. If an engagement needs certainty, add a narrow rule for that
engagement's token shape — see
[12-custom-rules.md](12-custom-rules.md).
