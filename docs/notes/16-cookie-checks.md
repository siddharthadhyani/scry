# Cookie problems, grouped by issue

A page that sets forty cookies should not produce forty rows. `_cookie_checks`
parses every `Set-Cookie` header and then aggregates by problem, so the output
has at most five cookie checks no matter how many cookies exist. A per-cookie
table buries the one that matters.

## Parsing

```python
def parse_cookie(set_cookie: str) -> Tuple[str, Dict[str, str]]:
```

The value is split on `;`, the first part gives the name, and every later part
becomes a lowercased attribute key. Flag attributes map to `""` (`HttpOnly`;
`Secure`), valued attributes keep their text (`SameSite=Lax`). Cookie values are
never printed — only names are.

## The five checks

| id | trigger | status | severity | weight |
|---|---|---|---|---|
| `cookie-httponly-session` | a session-shaped cookie without `HttpOnly` | fail | high | 15 |
| `cookie-httponly` | any other cookie without `HttpOnly` | warn | low | 1.5 |
| `cookie-secure` | any cookie without `Secure` | warn | medium | 4 |
| `cookie-samesite-none` | `SameSite=None` without `Secure` | fail | medium | 8 |
| `cookie-samesite` | no `SameSite` at all | warn | low | 1.5 |

The split between the first two rows is the only place a cookie's *name* changes
the verdict. Names containing any of `session`, `sess`, `sid`, `auth`, `token`,
`jwt`, `remember`, `login` or `csrf` are treated as session-carrying, and losing
one of those to script is account takeover. Losing `theme` is not.

## One cookie, several rows

`session_id=…; Path=/; Secure` in the example produces two rows: it lacks
`HttpOnly` (fail, high) and lacks `SameSite` (warn, low). It has `Secure`, so
`cookie-secure` does not list it. That is intentional — each row names the
attribute to add, and fixing one attribute should remove one row.

## The truncation at eight names

Each check's `detail` lists at most eight cookie names:

```python
", ".join(sorted(no_secure)[:8])
```

The cap keeps a session with dozens of cookies readable. The count is not shown,
so a check that lists eight may represent more; the table is a prompt to look,
not a complete census. If you need the full list, parse the response yourself —
`headers` does not emit it.

## `SameSite=None` is a hard failure

```python
elif samesite.lower() == "none" and "secure" not in attrs:
```

Modern browsers reject `SameSite=None` without `Secure`, so the cookie is
silently dropped and the session silently breaks. It is graded as a failure at
medium rather than as a warning because the response is already broken; the row
says so.

## What is not checked

- `Domain` scope (a cookie set for a parent domain is not flagged).
- `Max-Age` / `Expires` (a session cookie and a one-year cookie grade the same).
- `__Host-` / `__Secure-` prefixes.
- The cookie's value. A JWT in a cookie is left to the `secrets` command on a
  captured header, which is where redaction lives.
