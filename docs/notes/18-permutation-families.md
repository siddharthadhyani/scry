# Three naming families, one list

Real estates name hosts in at least three conventions, and forgotten hosts live
in the gaps between them. `permute` produces all three from the same vocabulary,
in a fixed order, with no resolution and no guesses about what exists.

## The families

For a base domain, with `root` being its first label:

| family | pattern | example (`dev`, `example.com`) |
|---|---|---|
| prefix | `word.base` | `dev.example.com` |
| suffix | `word-root.base` | `dev-example.example.com` |
| suffix (reverse) | `root-word.base` | `example-dev.example.com` |
| nested | `word.root.base` | `dev.example.example.com` |
| numbering | `wordN.base` | `dev1.example.com` |

Ordering is per word and then per family; numbering is appended after every word
has produced its four names. That order is stable across versions, which matters
when a candidate list is compared between runs.

## The count

With the 41 default words and a root that is not itself in the list, each word
contributes four names, so:

```text
41 × 4 = 164 candidates
```

Measured: `scry perms example.com --json` returns `"count": 164`, starting:

```text
admin.example.com
admin-example.example.com
example-admin.example.com
admin.example.example.com
api.example.com
```

`--numbers N` adds `word1` … `wordN` for every word, after the families, so
`--numbers 3` adds 123 more names.

## Special cases

- If a vocabulary word equals the root label, the plain `word.base` name is
  still emitted but the three hyphen/nested variants are skipped. For
  `api.example.com`, `api` does not produce `api-api.example.com`.
- Duplicates are dropped in place, keeping the first occurrence, so an
  overlapping custom word list cannot double the output.
- `--limit N` is applied **after** scope filtering, so the cap counts names you
  will actually see, not names that were dropped.
- `--scope` filters quietly. Unlike `extract`, `perms` has no "dropped" counter
  in its output; the summary says only how many candidates remain. This is
  recorded in [../reference/limitations.md](../reference/limitations.md).

## Domain validation

`validate_domain` lowercases, strips a trailing dot, strips a leading `*.`, then
rejects:

| input | message |
|---|---|
| `https://example.com` | `pass a bare domain, not a URL` |
| `example.com/api` | `pass a domain without a path or port` |
| `example.com:8080` | the same, because any `:` is rejected |
| `localhost` | `not a valid domain`, since two labels are required |
| `example..com` | `not a valid domain` |

Two labels are required on purpose: `scry perms` is about a registrable domain,
and a single label is a hostname whose parent is unknown.

## What the output is for

The printed list is a proposal, and the tool says so on stderr: "none were
resolved". Hand it to whatever resolver the engagement permits, or to the asset
owner to confirm the convention. `scry` will not tell you which names exist, and
the candidate list is only as good as the vocabulary you gave it.
