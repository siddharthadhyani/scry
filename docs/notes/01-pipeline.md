# One artifact, one row

Every command follows the same three stages, even when the details differ:
discover files, run a pure analysis, render. The analysis stage is where the
module boundary lives, and it never prints.

```text
paths ──▶ files.load_corpus ──▶ analysis module ──▶ report renderer ──▶ stdout
                                     │
                                     └──▶ plain dicts (--json)
```

## What each command pulls through

| command | discovery | analysis | renderer |
|---|---|---|---|
| `extract` | `files.load_corpus` | `endpoints.extract_endpoints`, then `Scope.allows` | `report.table` |
| `secrets` | `files.load_corpus` | `secrets.scan_corpus` | `report.table` or `to_markdown_table` |
| `headers` | `files.read_text` (one named file) | `headers.parse_raw_response`, `audit_response` | `report.kv_block` + `table` |
| `perms` | none | `perms.permute`, then `Scope.allows` | printed lines |
| `decode` | stdin when the value is `-` | `codec.decode_chain` or `codec.jwt_decode` | the decoded string |
| `hashid` | none | `hashid.identify` | `report.table` |
| `snapshot diff` | two JSON files | `snapshot.diff` | `report.kv_block` + lists |
| `rules` | none | the `BUILTIN_RULES` tuple | `report.table` |
| `info` | none | constants | `report.kv_block` |

## Two details that shape everything else

**The corpus is a list of pairs, not a tree.** `load_corpus` returns
`[(display_path, text)]`. Analysis functions take text, so they can be tested
with a string literal and reused on a value pasted from somewhere else. It also
means the whole corpus is in memory at once; the 8 MiB per-file cap is what
keeps that bounded. See [02-file-discovery.md](02-file-discovery.md).

**Renderers return strings.** `report.py` has no `print` call in it. The
handler decides whether a result goes to stdout, and tests read the return
value directly instead of capturing output. When a command grows a new output
mode, it is a new renderer, not a new branch inside the analysis.

## Where the exit code is decided

Only the `cmd_*` handlers return exit codes. `main()` does two things: it
dispatches, and it converts a `CliError` into exit 2. An analysis module that
wants to reject input raises `ValueError`; the handler either catches it or
lets `CliError` do it. The full matrix is in
[../reference/exit-codes.md](../reference/exit-codes.md).

## Ordering guarantees

- Files are read in sorted order within each directory, and directories are
  walked in sorted order (`files.iter_files`).
- Endpoints keep first-seen order; duplicates are dropped before rendering.
- Findings are sorted by `(path, line, rule_id)` at the end of `scan_corpus`.
- Host permutations keep a fixed family order and are de-duplicated in place.

Those four guarantees are why two runs over the same input produce byte-identical
output, which is what makes a snapshot diff meaningful.
