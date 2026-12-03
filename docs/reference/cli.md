# Command line reference

```text
scry [--json] [--scope FILE] COMMAND [ARGS]
```

Every command returns an exit code: 0 clean, 1 a gate was breached, 2 bad input.
The per-command matrix is in [exit-codes.md](exit-codes.md).

## Global flags

| flag | effect |
|---|---|
| `--json` | emit one JSON object instead of a table |
| `--scope FILE` | scope file; enforced by `extract` and `perms` only |
| `--version` | print `scry 0.2.0` and exit 0 |
| `-h`, `--help` | usage, per command as well as globally |

`--json` and `--scope` are also accepted **after** the subcommand, because that
is how people type them. `flags()` in `cli.py` registers them again with
`default=argparse.SUPPRESS`, so a value given before the command is not
overwritten by the subparser's default.

## Commands

### `info`

```sh
scry info
scry --json info
```

Prints the tool name, version, `network: none — offline only`, and a command
list. The list is currently hard-coded to `extract, info`; it does not name the
other seven commands. See [limitations.md](limitations.md).

Payload: `{tool, version, network, commands}`.

### `extract PATH… [--base URL] [--save FILE] [--target NAME]`

Finds endpoints and parameter names in files or directories.

| flag | meaning |
|---|---|
| `PATH…` | one or more files or directories (required) |
| `--base URL` | resolve quoted relative routes against this URL |
| `--save FILE` | write a snapshot after filtering |
| `--target NAME` | label for the snapshot; defaults to `--base`, else `unspecified` |

Relative routes are only collected with `--base`. Static assets and tracking
parameters are dropped. Exit 0 even when nothing is found.

### `secrets PATH… [--fail-on SEV] [--min-entropy BITS] [--rules FILE] [--markdown]`

Finds credential-shaped strings and prints redacted previews.

| flag | default | meaning |
|---|---|---|
| `--fail-on` | `high` | exit 1 when a finding is at or above this severity; `never` disables the gate |
| `--min-entropy` | — | raise every rule's entropy floor to at least this value |
| `--rules FILE` | — | extra rules as JSON, checked before the built-ins |
| `--markdown` | off | Markdown table instead of the text table |

The `--fail-on` message goes to stderr and is suppressed under `--json`; the exit
code is unaffected.

### `rules`

Lists the built-in detection rules: id, name, severity and entropy floor.

### `headers FILE [--fail-under SCORE] [--markdown]`

Audits the security headers of one saved raw HTTP response.

| flag | meaning |
|---|---|
| `FILE` | a `curl -i` style response; a leading request line is skipped |
| `--fail-under SCORE` | exit 1 when the score is below this number |
| `--markdown` | Markdown table for the check rows |

Exits 1 on any high or critical failed check even without `--fail-under`.

### `perms DOMAIN [--words FILE] [--numbers N] [--limit N]`

Generates subdomain candidates. Nothing is resolved.

| flag | default | meaning |
|---|---|---|
| `DOMAIN` | — | bare domain, at least two labels, no scheme/path/port |
| `--words FILE` | built-in 41 words | one word per line, `#` comments |
| `--numbers N` | 0 | also emit `word1` … `wordN` |
| `--limit N` | 0 (no cap) | cap after scope filtering |

### `decode VALUE [--jwt]`

Peels URL, base64 and hex layers, or decodes a JWT.

| flag | meaning |
|---|---|
| `VALUE` | the value, or `-` to read stdin |
| `--jwt` | treat the value as a JWT; also triggered automatically by shape |

Signature is never verified. A value that decodes to itself is printed unchanged
with exit 0.

### `hashid HASH`

Ranks candidate algorithms by prefix and shape. No match prints "no known hash
shape matched" and exits 1.

### `snapshot diff BEFORE AFTER [--fail-on-change] [--markdown]`

Compares two snapshots written by `extract --save`.

| flag | meaning |
|---|---|
| `--fail-on-change` | exit 1 when anything changed |
| `--markdown` | Markdown headers and bullet lists |

## Examples

```sh
scry extract saved/ --base https://portal.example.com/ --scope scope.txt
scry extract today/ --save after.json --target portal.example.com
scry secrets saved/ --fail-on critical --markdown > findings.md
scry headers saved/login.response --json
scry perms example.com --words envs.txt --numbers 3 --limit 40
scry decode 'aGVsbG8gd29ybGQ='
scry snapshot diff before.json after.json --fail-on-change
```

## Related

- [exit-codes.md](exit-codes.md) — the contract CI depends on
- [json-output.md](json-output.md) — payload shapes
- [../notes/07-scope-evaluation.md](../notes/07-scope-evaluation.md) — where
  `--scope` is actually applied
