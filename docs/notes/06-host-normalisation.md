# One host reduction, used everywhere

`scope.host_of` is the only place a host string is reduced. Scope matching,
endpoint attribution and the `host` column in `extract` all call it, so a rule
written against one spelling matches every spelling.

## The reductions

| input | output | rule |
|---|---|---|
| `https://user:pw@API.Example.COM:8443/v1/x` | `api.example.com` | scheme, userinfo, port, path, casing |
| `//api.example.com/x` | `api.example.com` | protocol-relative |
| `api.example.com.` | `api.example.com` | trailing root dot |
| `api.example.com/path?q=1#f` | `api.example.com` | first of `/`, `?`, `#` ends the authority |
| `api.example.com:8443` | `api.example.com` | a single colon is a port |
| `[::1]:8080` | `::1` | bracketed IPv6 literal |
| `2001:db8::1` | `2001:db8::1` | several colons, no port to strip |

The order matters: the path is cut first, then userinfo is removed with
`rsplit("@", 1)`, then brackets or a port are handled. Cutting the path first is
what stops a `:` inside a query value from being read as a port.

## What it does not handle

- **IDN.** `münchen.example` is returned as written; matching an ASCII scope
  rule requires the punycode spelling (`xn--mnchen-3ya.example`).
- **Zone identifiers.** `fe80::1%en0` keeps the `%en0`, which will not match an
  `ipaddress` network rule.
- **Trailing colon with no port.** `example.com:` loses the colon and becomes
  `example.com`; the empty port is treated as absent.
- **Non-numeric ports.** `example.com:https` becomes `example.com`, because any
  single colon is treated as a port separator. A URL in that shape is
  malformed, and the reduced host is still the useful part.

## Why a single function

The alternative — normalising in the extractor, again in the scope matcher, and
once more in the snapshot — is three chances to disagree, and disagreement shows
up as a host that is dropped by one stage and reported by another. `endpoints.py`
imports `host_of` locally inside `_host_of` to keep module import order free;
the function itself is shared, not copied.

## The empty answer

`host_of("")` and `host_of("/relative")` return `""`. `Scope.decision` returns
`None` for an empty host, which means *unscoped*: with a scope file open, an
endpoint whose host could not be determined is dropped like any other
unmatched host. `extract` only creates endpoints from absolute URLs, so this is
a guard rather than a common path.
