# Header checks

Every row is one function in `headers.py` and one `Check` object in the output.
`status` is `pass`, `warn`, `fail` or `info`; `severity` sets the weight. The
score is 100 minus the penalties, floored at 0, and the grade is derived from the
score ([../notes/15-header-scoring.md](../notes/15-header-scoring.md)).

## Static checks

| id | header | severity | pass | warn | fail |
|---|---|---|---|---|---|
| `csp` | `Content-Security-Policy` | high (15) | present, no `unsafe-inline`/`unsafe-eval`, no bare `*` | present but weakened | absent |
| `hsts` | `Strict-Transport-Security` | medium (8) | `max-age` ≥ 180 days and `includeSubDomains` | present but weak | absent |
| `x-content-type-options` | `X-Content-Type-Options` | low (3) | exactly `nosniff` | — | absent or other value |
| `framing` | `X-Frame-Options` + CSP `frame-ancestors` | medium (8) | both | one of the two | neither |
| `referrer-policy` | `Referrer-Policy` | low (3) | any policy without `unsafe-url` | absent, or `unsafe-url` | — |
| `permissions-policy` | `Permissions-Policy` | low (3) | present | absent | — |
| `version-banner` | `Server`, `X-Powered-By`, `X-AspNet-Version`, `X-AspNetMvc-Version`, `X-Generator`, `X-Drupal-Cache`, `X-Varnish`, `Via` | low (3) | no version-looking value | a value matching `\d+\.\d+`, or any `X-Powered-By` / `X-AspNet-Version` | — |
| `debug-header` | `X-Debug-Token`, `X-Debug-Token-Link`, `X-PHP-Debug`, `X-Backend-Server`, `X-Runtime` | high (15) | absent | — | present |

`version-banner` reports only when at least one noisy value exists; a bare
`Server: nginx` is not noisy. `debug-header` is a failure because a profiler left
enabled in production leaks request internals.

## CORS

| condition | id | status | severity |
|---|---|---|---|
| no `Access-Control-Allow-Origin` | — | no check emitted | — |
| `*` and `Allow-Credentials: true` | `cors` | fail | critical (25) |
| `*` alone | `cors` | warn | medium (4) |
| any specific origin | `cors` | info | low (0 penalty) |

A specific origin cannot be judged from a response alone; see
[../notes/17-cors-limits.md](../notes/17-cors-limits.md).

## Cookies

| id | condition | status | severity |
|---|---|---|---|
| `cookie-httponly-session` | session-shaped name without `HttpOnly` | fail | high (15) |
| `cookie-httponly` | other cookie without `HttpOnly` | warn | low (1.5) |
| `cookie-secure` | any cookie without `Secure` | warn | medium (4) |
| `cookie-samesite-none` | `SameSite=None` without `Secure` | fail | medium (8) |
| `cookie-samesite` | no `SameSite` | warn | low (1.5) |

Session-shaped names contain `session`, `sess`, `sid`, `auth`, `token`, `jwt`,
`remember`, `login` or `csrf`. Cookie names are listed; values are not printed.

## Parsing the input

`parse_raw_response` tolerates:

- a leading request line and its headers (the first `HTTP/x.y NNN` line wins);
- CRLF, CR or LF line endings;
- repeated headers (`Set-Cookie` twice is two cookies);
- obsolete line folding: a continuation line starting with space or tab is
  appended to the previous value;
- a body after the blank line, which is kept but not audited.

It raises — and the command exits 2 — when no status line is present, or the file
is not readable text.

## Weights at a glance

| severity | fail | warn |
|---|---|---|
| critical | 25 | 12.5 |
| high | 15 | 7.5 |
| medium | 8 | 4 |
| low | 3 | 1.5 |

`info` rows never change the score. The maximum possible deduction is bounded
only by the number of checks; the floor is 0.
