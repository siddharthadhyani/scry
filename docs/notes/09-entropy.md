# Entropy is a second gate, not a detector

A pattern answers "could this be a credential?". Entropy answers "is this
string random enough to be one?". Both must pass, which is how
`api_key = "your-api-key-here"` stays out of the report while
`api_key = "Zq8vL2mR9pXw4t7bN1cK6sH0dA9xD3"` does not.

## The measure

`shannon_entropy` returns bits per character:

```text
H = -Σ p(c) · log2 p(c)
```

It is computed over the matched value, not the line and not the file. Short
strings score low even when they look random, because they cannot contain many
distinct characters.

Measured on values from `examples/` and from the test suite:

| value | length | entropy |
|---|---|---|
| `password` | 8 | 2.75 |
| `changeme` | 8 | 2.75 |
| `your-api-key-here` | 17 | 3.29 |
| `AKIAZ7Q2LMN4PQRSTUVW` | 20 | 4.12 |
| `eyJhbGciOiJIUzI1NiJ9` | 20 | 3.75 |
| `5f4dcc3b5aa765d61d8327deb882cf99` | 32 | 3.80 |
| `Zq8vN2rT5wY7pL1sK4mB9xD3` | 24 | 4.58 |

Hex strings are the awkward case: a 32-character MD5 is only ~3.8 bits per
character because its alphabet is 16 symbols. That is why the floors are set
where they are rather than at a round 4.0.

## Where the floor comes from

Only two rules have one:

| rule | floor | why |
|---|---|---|
| `bearer-token` | 3.2 | rejects `Bearer null`, `Bearer ${TOKEN}` and prose |
| `generic-assignment` | 3.4 | rejects `password = "correcthorsebatterystaple"` |

Every other rule is shape-anchored enough that an entropy check would only
cause false negatives. A `AKIA…` match does not become more convincing for being
random-looking.

## `--min-entropy` can only raise a floor

```python
floor = rule.entropy_min if min_entropy is None else max(min_entropy, rule.entropy_min)
```

Passing `--min-entropy 4.5` raises every rule to 4.5, including `bearer-token`
and `generic-assignment`. Passing `--min-entropy 1.0` has **no effect**: the
floors stay at 3.2 and 3.4, and every other rule stays at zero. The help text
says "override every rule's entropy floor", which is looser than the behaviour;
the code cannot be used to admit a lower-entropy value than a rule allows.

## What the filter cannot see

Entropy is a property of the string, so a real credential that happens to be
low-entropy — a 12-character password typed by a human, a base64 value made of
one repeated block — is not reported by the rules that gate on entropy. The
shape-anchored rules still catch the providers they know. This is the price of
keeping the output short enough to read, and it is why the tool documents itself
as an organiser rather than a scanner.
