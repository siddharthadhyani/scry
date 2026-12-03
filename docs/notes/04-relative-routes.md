# Relative routes need a host

A minified bundle is mostly relative routes: `"/api/v1/me"`, `"./config.json"`,
`"../admin"`. They are the interesting half of a front-end inventory, and they
are the half that cannot be attributed to anything on their own. `/api/v1/me`
exists on every site you have ever saved.

So `extract` collects them only when you say which host they belong to:

```sh
scry extract frontend/ --base https://portal.example.com/app/
```

## Resolution rules

Resolution uses `urllib.parse.urljoin`, which follows RFC 3986. The cases that
matter in practice:

| route | base | resolved |
|---|---|---|
| `/api/v1/me` | `https://portal.example.com/app/` | `https://portal.example.com/api/v1/me` |
| `./config.json` | `https://portal.example.com/app/` | `https://portal.example.com/app/config.json` |
| `../admin` | `https://portal.example.com/app/` | `https://portal.example.com/admin` |
| `//cdn.example.net/x.js` | any | not matched (the regex wants `/`, not `//`) |

A root-relative route discards the base path; a dot-relative route is resolved
against the base directory, not the base itself. If you pass a bare host
(`--base https://portal.example.com`) the base path is `/`, so `./x` and `/x`
resolve to the same place.

After joining, the scheme must be `http` or `https`, or the candidate is
dropped. `urljoin` will happily produce a `javascript:` URL from a hostile
string; `resolve()` refuses it.

## Order of operations

1. Absolute URLs are collected first, then resolved relative routes. A file that
   contains both puts its absolute URLs earlier in the output.
2. Static-asset filtering runs on the resolved URL.
3. Normalisation runs, then dedupe.
4. Scope filtering runs last, on the endpoint's host.

Because scope runs last, the `out of scope` count includes relative routes that
resolved to another host — which is exactly how a stray `/api` in a copied
snippet ends up counted rather than silently attributed to your target.

## What `--base` is not

It is not a crawler seed and it is not a scope declaration. It has no effect on
which hosts are allowed; that is the scope file's job
([07-scope-evaluation.md](07-scope-evaluation.md)). It is also not applied to
absolute URLs — a full URL in the artifact is kept with its own host and then
subject to scope filtering.

## When to omit it

Omitting `--base` is the right call when the artifact is server-side: a saved
response, a log, an OpenAPI document. Those contain absolute URLs or paths you
cannot attribute, and inventing a host for them would produce confident rows
that are wrong. `extract` without `--base` reports only what the artifact
actually claimed.
