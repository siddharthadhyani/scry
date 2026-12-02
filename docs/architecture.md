# Architecture

`scry` is a set of independent analysis modules behind one CLI. Every module is
a pure function of text or a path: no sockets, no global state, no ordering
dependencies between modules except the one below.

```text
                    files.py          (walk + read artifacts)
                        │
        ┌───────────────┼────────────────┬──────────────┐
        ▼               ▼                ▼              ▼
  endpoints.py      secrets.py       headers.py      codec.py, hashid.py
        │               │                │
        ▼               ▼                ▼
   snapshot.py       report.py  ────────┘
        │
        ▼
      cli.py  ──► text / JSON / Markdown
```

## Module responsibilities

| module | does | does not |
|---|---|---|
| `files.py` | walk paths, skip binaries, cap size | parse anything |
| `scope.py` | parse rules, decide host in/out | decide what is authorised |
| `endpoints.py` | extract and normalise URLs | resolve or fetch them |
| `secrets.py` | match rules, score entropy, redact | store or transmit values |
| `headers.py` | parse captured responses, grade headers | send a request |
| `perms.py` | generate candidate hostnames | resolve candidates |
| `codec.py` | peel encodings, read JWT claims | verify a signature |
| `hashid.py` | rank algorithms by shape | crack anything |
| `snapshot.py` | persist and diff inventories | talk to a database |
| `report.py` | render strings | print or write files |

## Data flow for `extract`

1. `files.iter_files` walks the path, keeping only known text suffixes under
   the size cap.
2. `files.read_text` decodes each file, replacing invalid bytes instead of
   raising — a single bad byte should not hide the rest of a response.
3. `endpoints.extract_endpoints` finds absolute URLs plus quoted relative routes
   (the latter only when `--base` is given), then normalises each one.
4. `scope.Scope.allows` filters by host; the dropped count is preserved.
5. `snapshot.Snapshot.from_endpoints` optionally writes the inventory.

## Decisions worth knowing

**Normalise on the way in, not out.** Endpoints are canonicalised when they are
extracted, so dedupe, snapshots and diffs all operate on the same string. A URL
that survives to the report has already been stripped of default ports,
fragments, tracking parameters and query ordering.

**Redact at creation.** `Finding.preview` is produced by `secrets.redact` before
the object exists. There is no code path that carries a raw credential into a
renderer, which makes "did we leak in the report" a property of the type rather
than of reviewer attention.

**Two kinds of de-duplication.** Rules are specific-first, and any file region
already claimed by an earlier rule is closed to later ones. That is why a
`postgres://` URL is reported once, as a database connection string, rather than
twice with different severities.

**Grading is a subtraction.** `headers.audit` starts at 100 and subtracts a
weight per failed check, half for a warning. The letter grade is derived, never
assigned, so the score in a ticket always explains itself.

**Exit codes are the interface.** `0` clean, `1` gate breached, `2` bad input.
Anything that wants to run `scry` in CI depends on this contract, and the CLI
tests pin it.

## Adding a command

1. Add a handler `cmd_x(args) -> int` in `cli.py` that returns an exit code.
2. Register it with `flags(sub.add_parser(...))` so `--json` works after the
   subcommand too.
3. Add the analysis to a module with tests, not to the handler.
4. Add the handler's output to the JSON payload: a human table and a JSON object
   are both part of the interface.
