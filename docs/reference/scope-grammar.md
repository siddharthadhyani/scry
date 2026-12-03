# Scope file grammar

A scope file is UTF-8 text, one rule per line. Blank lines and lines starting
with `#` are ignored. The last rule that matches a host decides it.

## Lines

| line | kind | matches |
|---|---|---|
| `example.com` | exact | that host only |
| `.example.com` | suffix | `example.com` and every subdomain |
| `*.example.com` | subdomain | subdomains only, not the apex |
| `10.0.0.0/8` | network | an IPv4 or IPv6 network |
| `*` | any | everything |
| `!example.com` | negated | removes an earlier match |

A leading `!` negates any of the forms above: `!.example.com`,
`!*.example.com`, `!10.0.0.0/8`, `!*`.

## Matching

- The host is reduced by `host_of` before matching: scheme, userinfo, port,
  path, query, fragment and trailing dot removed, lowercased. IPv6 literals keep
  their colon form.
- `.example.com` matches the apex **and** subdomains; `*.example.com` matches
  only subdomains. `*.example.com` therefore does not cover `example.com`, and a
  scope table that uses only that form silently excludes the root.
- Network rules parse with `ipaddress.ip_network(body, strict=False)`, so
  `10.0.0.1/8` is accepted and normalised to `10.0.0.0/8`.
- A rule that matches nothing (no host) is a parse error: `.` or `*.` or a bare
  `!` raise, and the command exits 2.

## Evaluation

```text
example.com
.example.com
!jump.example.com
```

| host | deciding rule | verdict |
|---|---|---|
| `example.com` | `.example.com` | allowed |
| `www.example.com` | `.example.com` | allowed |
| `jump.example.com` | `!jump.example.com` | denied |
| `elsewhere.test` | none | denied |

Because the last match wins, an inclusion after a negation re-allows the host.
That is what makes the file readable as a table, top to bottom, the way a bounty
programme writes one.

## No scope file

`Scope.open_scope()` is a single `*` rule: everything allowed. This is the
default for local work and a poor default for client work. `extract --json`
reports the source as `<open>` in that case.

## Errors

| input | result |
|---|---|
| unreadable path | exit 2, `cannot read scope file …` |
| `!` | exit 2, `scope rule has no target` |
| `.` or `*.` | exit 2, `scope rule has no host` |
| `999.1.1.1/8` | treated as a host, not a network, and will simply not match |
| uppercase / trailing dot | normalised, matches the lowercase rule |

## Where it applies

Only `extract` and `perms` consult the parsed scope. `--scope` is accepted by
every command, so a `secrets --scope` run parses the file and then ignores it.
That is documented rather than fixed; see
[limitations.md](limitations.md#scope).

## Practical shape

Keep the file in the engagement folder, written before any artifact is opened:

```text
# Engagement: portal, Nov 2026
.portal.example.com
.api.portal.example.com
!legacy.portal.example.com
10.20.0.0/16
```

If the drop count in `extract` is non-zero and you did not expect it, the
artifact links somewhere outside this table. That is a finding about the estate,
not an error in the file.
