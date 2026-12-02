# scry

Offline recon and triage toolkit for **authorized** security testing.

`scry` reads artifacts you already have — saved HTTP responses, exported JS bundles,
`robots.txt`, log files, notes — and turns them into something you can act on:
endpoint inventories, parameter lists, exposed-credential findings, missing security
headers, subdomain candidates, decoded blobs, and diffs between two recon snapshots.

## Why offline

`scry` makes **no network requests**. It never resolves a host, never opens a socket.
Every finding is derived from a file you passed it, which makes the tool safe to run
inside a restricted engagement environment and trivial to reproduce: same input file,
same output, forever.

## Authorization first

These are reconnaissance tools. Use them on systems you own or have written
permission to test. `scry` enforces an optional **scope file** so that a host outside
your engagement cannot silently end up in a report:

```sh
scry --scope scope.txt extract saved-pages/
```

Anything not matched by the scope file is dropped and counted, not silently ignored.
See `docs/scope.md`.

## Install

```sh
python3 -m pip install -e .
```

Requires Python 3.9+. No third-party dependencies.

## Use

```sh
scry extract saved/                 # endpoints + parameters found in files
scry secrets saved/                 # credential-shaped strings, redacted
scry headers saved/login.response   # security header audit + grade
scry perms example.com              # subdomain candidates
scry decode 'aGVsbG8='              # peel encoding layers
scry hashid 5f4dcc3b5aa765d61d8327deb882cf99
scry snapshot diff before.json after.json
```

Every subcommand accepts `--json`. Nothing is transmitted.
