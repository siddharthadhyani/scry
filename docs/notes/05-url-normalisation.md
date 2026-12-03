# Canonical form on the way in

An inventory is only as useful as its de-duplication, and de-duplication is only
as good as its equality test. `normalize_url` runs once, at extraction time, so
every later stage — dedupe, snapshots, diffs, reports — compares the same
strings.

## What is changed

| step | example |
|---|---|
| scheme lowercased | `HTTPS://` → `https://` |
| default port removed | `https://api.example.com:443/x` → `https://api.example.com/x` |
| host lowercased | `API.Example.COM` → `api.example.com` |
| empty path becomes `/` | `https://example.com` → `https://example.com/` |
| fragment removed | `https://example.com/a#top` → `https://example.com/a` |
| tracking parameters removed | `?utm_source=x&id=7` → `?id=7` |
| query sorted by key, then value | `?b=2&a=1` → `?a=1&b=2` |
| query re-encoded with readable sub-delimiters | `?fields=email%2Crole` → `?fields=email,role` |

Tracking keys are a fixed set: `_ga`, `dclid`, `fbclid`, `gclid`, `igshid`,
`mc_cid`, `mc_eid`, `msclkid`, `ref_src`, `spm`, `utm_*`, `yclid`. They identify
a click, not a resource, so they are removed from the canonical URL rather than
sorted into it.

## What is deliberately preserved

- **Path case.** Servers care about it: `/API` and `/api` are different
  resources and merging them would produce a wrong inventory.
- **Trailing slashes.** `/a` and `/a/` stay distinct. HTTP servers routinely
  treat them differently, and a redirect between them is itself a finding.
- **Query key order of first appearance is lost**, by design: sorted output is
  what makes two captures comparable.
- **Blank values.** `?debug=` is kept as `debug=`; `keep_blank_values=True` means
  a parameter that exists but is empty is still a parameter.
- **Repeated keys with different values.** `?id=1&id=2` sorts to `id=1&id=2`.
  `_params_of` reports `id` once, because it collects names.

## Why the encoding is loosened

`urlencode(..., safe=",:@!$'()*+/")` keeps `fields=email,role` readable in a
report. The alternative is `email%2Crole`, which is the same URL to the server
and worse to read. The consequence is that the printed URL is not
byte-identical to the captured one; it is the URL's canonical spelling.

## The equality this buys

Two artifacts that reference the same resource compare equal:

```text
https://API.example.com:443/v1/orders?utm_source=mail&page=1&per_page=25#top
https://api.example.com/v1/orders?page=1&per_page=25
```

That is what makes `--save` and the next month's capture diffable at all. A
snapshot stores canonical URLs only — see
[20-snapshot-diff.md](20-snapshot-diff.md).

## The equality it does not buy

- Different hosts that serve the same app (`www` vs apex) stay separate rows.
  Merging them is a decision about the estate, not about URL syntax.
- `http` and `https` are different schemes and stay separate rows, even when the
  server redirects one to the other.
- Port `8443` is not a default port, so it is kept; `:80` on http and `:443` on
  https are removed.
