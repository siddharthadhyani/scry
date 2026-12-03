# The grade is a subtraction

`headers.audit` starts at 100 and deducts a weight for every failed check, half
that weight for every warning. The letter grade is derived from the number
afterwards, never assigned. That is why a score in a ticket can always be
explained by the rows above it.

## Weights

| severity | fail | warn (half) |
|---|---|---|
| critical | −25 | −12.5 |
| high | −15 | −7.5 |
| medium | −8 | −4 |
| low | −3 | −1.5 |

```python
score = max(0, int(round(100 - penalty)))
```

`round` is Python's, so a penalty ending in .5 goes to the nearest even integer.
The floor is 0; a response can lose more than 100 points and still read 0, not
negative.

## Bands

| score | grade |
|---|---|
| 90–100 | A |
| 80–89 | B |
| 70–79 | C |
| 60–69 | D |
| 0–59 | F |

## A worked example

`examples/saved-response.txt` scores **36/100, grade F**, from the real run:

| check | status | severity | penalty |
|---|---|---|---|
| `csp` | fail | high | 15 |
| `hsts` | fail | medium | 8 |
| `x-content-type-options` | fail | low | 3 |
| `framing` | fail | medium | 8 |
| `referrer-policy` | warn | low | 1.5 |
| `permissions-policy` | warn | low | 1.5 |
| `version-banner` | warn | low | 1.5 |
| `cors` | warn | medium | 4 |
| `cookie-httponly-session` | fail | high | 15 |
| `cookie-httponly` | warn | low | 1.5 |
| `cookie-secure` | warn | medium | 4 |
| `cookie-samesite` | warn | low | 1.5 |

Penalty 64.5 → 35.5 → **36**. Counts: 5 fail, 7 warn, 0 pass, 0 info.

## Three properties worth knowing

**No CORS header means no CORS check.** `_cors_check` returns `None` when
`Access-Control-Allow-Origin` is absent, so a same-origin-only app is not
penalised for a header it does not need. The same is not true of CSP, which is
always checked.

**`info` never scores.** A specific allow-listed origin is reported as `info`
with no penalty, because the response alone cannot say whether it is correct.
Information rows are visible in the table and invisible in the arithmetic.

**The score is not comparable across responses with different check sets.** Two
responses can both show 100 while one has a CORS check and the other has none.
Compare the check rows, not the number, when the responses differ in shape.

## What the score is not

It is not a vulnerability score. A response that scores 36 may be a static
marketing page with no session, and one that scores 90 may be an admin console
with no CSP. The weights encode "how much this header matters when it matters",
not risk. `--fail-under` is a convenient gate, not a judgement.
