# scry

Offline recon and triage toolkit for **authorized** security testing.

`scry` reads artifacts you already have — saved HTTP responses, exported JS
bundles, config dumps, `robots.txt`, logs — and turns them into something you
can act on: endpoint inventories, parameter lists, exposed-credential findings,
missing security headers, subdomain candidates, decoded blobs, and diffs between
two recon snapshots.

```text
$ scry extract examples/ --base https://portal.example.com/ --scope examples/scope.txt
host                        path                                    params
--------------------------  --------------------------------------  -------------
status.example.com          /api/healthz                            -
staging.example.com         /admin/debug?verbose=1                  verbose
portal.example.com          /static/app.js                          -
portal.example.com          /api/v1/me?fields=email,role            fields
portal.example.com          /api/v1/orders?page=1&per_page=25       page,per_page

7 endpoint(s) from 4 file(s)
```

## Why offline

`scry` makes **no network requests**. It never resolves a host and never opens a
socket. Every finding is derived from a file you passed it, which makes the tool
safe to run inside a restricted engagement environment and trivial to
reproduce: same input file, same output, forever.

The corollary is that `scry` is not a scanner. It does not find your bugs; it
organises what you already captured so the bugs are visible.

## Authorization first

These are reconnaissance tools. Use them on systems you own or have written
permission to test. `scry` enforces an optional **scope file** so that a host
outside your engagement cannot silently end up in a report:

```sh
scry --scope scope.txt extract saved/
```

Anything not matched by the scope file is dropped and **counted**, not silently
ignored. See [docs/scope.md](docs/scope.md).

## Install

```sh
python3 -m pip install -e .
```

Python 3.9+, standard library only. No dependencies, no build step.

Or skip the install and run from the source tree:

```sh
PYTHONPATH=src python3 -m scry.cli --help
```

## Commands

| command | what it answers |
|---|---|
| `extract PATH…` | What endpoints and parameters are in these files? |
| `secrets PATH…` | Where are credential-shaped strings, and how bad? |
| `headers FILE` | How well is this response configured? |
| `perms DOMAIN` | What hostnames might this estate be using? |
| `decode VALUE` | What is under these encoding layers? |
| `hashid HASH` | What might this hash be? |
| `snapshot diff A B` | What changed between two recon passes? |
| `rules` | What patterns does `secrets` look for? |
| `info` | Version and command list. |

Every command accepts `--json`. `extract`, `secrets` and `headers` also accept
`--markdown` for pasting into a ticket.

### extract

```sh
scry extract saved/ --base https://app.example.com/ --save before.json
```

Relative routes are only collected when `--base` is given: an unresolvable
`/api/v1/x` cannot be attributed to a host. Static assets and click-tracking
parameters are dropped by default because they drown the API surface.

`--save` writes a snapshot you can diff later.

### secrets

```sh
scry secrets saved/ --fail-on critical
```

Values are redacted before a finding exists — a report can be attached to a
ticket without becoming the leak it documents. Provider-specific patterns run
first; a general high-entropy assignment rule catches the rest, gated on entropy
so `password = "changeme"` does not arrive as a critical finding.

Add your own patterns (they are checked before the built-ins):

```json
{"rules": [{"id": "acme-token", "name": "Acme API token",
            "pattern": "(acme_[a-z0-9]{32})", "severity": "critical", "group": 1}]}
```

```sh
scry secrets saved/ --rules engagement-rules.json
```

### headers

```sh
scry headers saved/login.response
scry headers saved/login.response --markdown
```

CSP, HSTS, `X-Content-Type-Options`, framing protection, `Referrer-Policy`,
`Permissions-Policy`, CORS, cookie attributes and version banners, each graded
and scored out of 100. `--fail-under SCORE` turns the score into a CI gate.

### perms

```sh
scry perms example.com --words envs.txt --numbers 3
```

Three naming families — prefix, suffix and nested — because forgotten hosts sit
in the gap between whatever convention a team thought it was using. No
resolution is attempted.

### decode

```sh
scry decode 'aGVsbG8gd29ybGQ='
scry decode eyJhbGciOi... --jwt
```

`decode` follows base64, URL-encoding and hex layers, and reports which steps it
took. JWT mode decodes header and payload **without** verifying the signature.

### snapshot diff

```sh
scry extract today/ --save after.json
scry snapshot diff before.json after.json --fail-on-change
```

The second recon pass is where the value is: what appeared since the last capture
is a shorter, more interesting list than the whole surface.

## Exit codes

| code | meaning |
|---|---|
| `0` | ran cleanly, nothing at the gate threshold |
| `1` | a gate was breached (secret at/above `--fail-on`, high-severity header failure or `--fail-under`, unknown hash, `--fail-on-change`) |
| `2` | bad input: missing file, unparseable response, invalid domain, broken rules file |

That contract is what makes `scry` usable in CI.

## What this does not do

- No requests, no DNS, no crawling. Nothing live.
- No signature verification, no decryption, no cracking.
- No claim of completeness: an inventory is what was in the files you gave it.
  A host that is not in the artifact is not absent, it is unobserved.
- Header grades are heuristics. A well-configured app can score badly for
  reasons the grade cannot see, and a badly configured one can score A.

## Development

```sh
make test        # python3 -m unittest discover -s tests
make check       # compile every module, then run the tests
```

The suite is `unittest` with no dependencies; 200+ tests, no network.

## License

MIT. See [LICENSE](LICENSE).
