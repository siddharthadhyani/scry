# Writing it up

`scry` produces evidence, not conclusions. The write-up is where evidence becomes
a claim, and the claims that survive review are the ones a reader can re-run.

## Every finding needs three things

1. **The command that produced it**, verbatim, including `--scope` and the file
   path.
2. **The location**: `path:line` for a secret, the response file for a header
   finding, the two snapshots for a diff.
3. **The evidence itself**, redacted.

```text
$ scry secrets engagement/saved/ --fail-on high
high  Credentials embedded in a URL  saved/leaky-config.json:5  http…lue@
```

The preview is enough to find the line and not enough to leak it. Quote the
preview, never the value.

## Do not paste an inventory without reading it

`extract` reports URLs as captured. A URL with `user:password@` is printed in
full, so an extract table can leak a credential that `secrets` would have
redacted. Read the URLs, or run `secrets` first and decide which rows the
inventory needs.

## Say what a header grade is

```text
grade: F (36/100)
  fail high    csp                         Header absent; any injected script runs.
  fail medium  hsts                        Header absent; the first request can be downgraded to http.
  fail high    cookie-httponly-session     Missing HttpOnly on: session_id
  …
```

Quote the failing rows with the advice, not the letter alone. A 36 on a static
marketing page and a 36 on a login form are different problems, and the grade
does not distinguish them. If the response has no CORS header, say that CORS was
not assessed rather than implying it passed.

## Qualify a JWT

`decode --jwt` prints claims and `signature_present`, never a verification
result. Write:

> The token claims `role: admin`. The signature was not verified; the claim
> describes the application's model, not the token's validity.

A confirmed signature is a different tool's job.

## Use the diff as the narrative

For recurring work, the diff is the report:

- what appeared (with the parameter that appeared with it),
- what disappeared (and whether that was a decommission or a capture gap),
- what churn means for the estate.

State the capture dates from the diff payload (`before` and `after` are the
snapshot timestamps), so the reader knows the interval.

## Do not claim completeness

An inventory is what was in the files you gave it. Write "observed", not "all".
A host absent from the capture is unobserved, and the report should say so in one
sentence near the scope statement.

## State the scope enforcement honestly

`--scope` filters `extract` and `perms`. A `secrets` run over the same folder does
not filter by scope, so a credential belonging to another host may appear. If the
report covers an engagement with a narrow scope, say which command was used and
what it covered, rather than implying every command honoured the file.

## Attach the machine-readable copy

```sh
scry extract captured/ --json > report/inventory.json
scry secrets captured/ --json > report/secrets.json || true
scry headers captured/login.response --json > report/login-headers.json
```

Attach or commit these beside the prose. They are the same data the tables were
rendered from, they are redacted where the tables are, and they let a reviewer
check a number without re-running anything.

## A skeleton

```text
Scope
  Hosts in scope; the scope file; the date range.

Method
  Commands run, artifacts used, tools and versions.

Observed surface
  N endpoints from M files; K out of scope.

Findings
  Each with command, location, redacted evidence, impact, and the fix
  suggested by the tool where it suggests one.

Limits
  Offline analysis; no verification; what was not captured.
```
