# A worked example, start to finish

This walkthrough uses the synthetic artifacts in `examples/`. Nothing is
fetched; every input is a file in the repository.

```sh
python3 -m pip install -e .     # or: PYTHONPATH=src python3 -m scry ...
```

## 1. Start with what you were given

The engagement folder holds a captured response, an SPA page and a config dump.
Write the scope file first, before looking at anything:

```text
# examples/scope.txt
.example.com
!admin.example.com
```

## 2. Inventory the surface

```sh
scry extract examples/ --base https://portal.example.com/ --scope examples/scope.txt
```

```text
status.example.com          /api/healthz                            -
staging.example.com         /admin/debug?verbose=1                  verbose
portal.example.com          /api/v1/me?fields=email,role            fields
portal.example.com          /api/v1/orders?page=1&per_page=25       page,per_page
portal.example.com          /api/v1/invoices/INV-1042?expand=lines  expand
```

Two things are worth noting, and both are the reason for the flags:

- `--base` is what turned `/api/v1/me` into a URL. Without it, a relative route
  has no host and cannot be attributed to this engagement, so it is skipped.
- The CDN image in the page is absent: static assets are filtered out, because
  an inventory where PNGs outnumber routes is not an inventory.

Save it so the next pass has something to compare against:

```sh
scry extract examples/ --base https://portal.example.com/ --save before.json
```

## 3. Look for credentials in what you have

```sh
scry secrets examples/ --fail-on critical
```

```text
severity  rule                                               location                      value
--------  -------------------------------------------------  ----------------------------  ---------
medium    High-entropy value assigned to a credential-ish …  examples/leaky-config.json:4  Zq8v…9xD3
high      Credentials embedded in a URL                      examples/leaky-config.json:5  http…lue@
high      Database connection string with password           examples/leaky-config.json:6  …
medium    JSON Web Token                                     examples/leaky-config.json:7  eyJh…ZGVy
```

The exit code is 0 here because `--fail-on` is `critical` and nothing reached
it. At the default (`high`) the same run exits 1, which is what a CI step wants.

Note the database password is fully masked while a token keeps four characters
on each side: a preview is for locating a value, not for reading it.

## 4. Grade the response you captured

```sh
scry headers examples/saved-response.txt
```

```text
grade:  F (36/100)
```

`Server: nginx/1.18.0` and `X-Powered-By: PHP/8.1.2` disclose versions, CORS is
wildcard, the session cookie has no `HttpOnly`, and `Referrer-Policy: unsafe-url`
sends the full path everywhere. Each row names the header to send instead.

## 5. Guess the naming convention (and say that you guessed)

```sh
scry perms example.com --limit 8
```

Nothing is resolved. The output is a list of candidates and the assumption
behind them; hand it to whatever resolver the engagement permits, or to the
asset owner to confirm.

## 6. Decode what you cannot read

```sh
scry decode "$(head -c 40 examples/leaky-config.json | tail -c 0)"
scry decode 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.sig' --jwt
```

The JWT mode prints the claims and says on stderr that the signature was not
verified. That sentence belongs in the report too: a claim is not proof.

## 7. Do it again in a month

```sh
scry extract new-capture/ --base https://portal.example.com/ --save after.json
scry snapshot diff before.json after.json
```

What appeared is the interesting list, and a new parameter on a known route is
usually the most interesting line in it.

## The habit this is meant to build

Capture once, query offline forever. When someone asks "was that endpoint there
last month, and did it take a `debug` parameter then", the answer is a diff of
two files, not a memory of a browser tab.
