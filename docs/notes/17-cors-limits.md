# CORS from one side of the conversation

CORS is a negotiation: the browser sends `Origin`, the server answers with a
policy, and the dangerous case is an answer that reflects whatever it was asked.
A saved response contains only the answer. `_cors_check` is written around that
limitation, which is why it has three outcomes instead of a pass/fail pair.

## The rules

| response | verdict | severity | penalty |
|---|---|---|---|
| no `Access-Control-Allow-Origin` | no check at all | — | 0 |
| `*` with `Access-Control-Allow-Credentials: true` | fail | critical | 25 |
| `*` alone | warn | medium | 4 |
| any specific origin | info | low | 0 |

`*` plus credentials is the only genuine failure in the group: the browser
configuration that would honour it is contradictory, and a server sending it is
either broken or deliberately permissive. `*` alone is a warning because a public,
unauthenticated API is allowed to be readable by anyone.

## Why a specific origin is only informational

```text
Access-Control-Allow-Origin: https://app.example.com
```

is correct if the server has an allow-list and wrong if the server echoes the
request's `Origin`. Both produce byte-identical responses to a request from
`https://app.example.com`. Without the request, `scry` cannot tell them apart, so
it reports what it sees and deducts nothing. The row's detail says so: "check
whether it reflects the request Origin".

## The repeated-header edge

`audit_response` joins repeated headers with `", "` before auditing:

```python
lowered = {name: ", ".join(values) for name, values in response.headers.items()}
```

If a response carries two `Access-Control-Allow-Origin` headers, the joined
value is `https://a, https://b`, which matches neither the `*` branch nor the
credentials branch, and is reported as an allow-listed origin. A duplicate ACAO
is invalid per spec; this tool will not tell you so. Capturing the response
once, without a proxy that duplicates the header, avoids the case.

## What would be needed to do better

The request's `Origin`, to detect reflection; the `Vary` header, to see whether
the response is cacheable per origin; and `Access-Control-Allow-Methods` /
`-Headers`, to judge preflight. `scry` reads files, so all three are out of
scope by design. A capture that includes the request — `curl -v`, or a proxy log
— is the right artifact for a CORS question, and the answer belongs in the
report's prose, not in this grade.

## The scoring consequence

Because the check is absent or informational in the common cases, CORS moves the
score only for the wildcard cases. Two responses with identical security headers
can score differently solely because one sent `*`. That is a limitation of
grading a negotiation from one side, and it is why
[../reference/header-checks.md](../reference/header-checks.md) lists the
verdicts rather than reducing them to a single number.
