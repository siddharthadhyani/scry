# Rendering

`report.py` turns data into strings. It prints nothing and writes nothing, so
the same renderer serves the CLI and the tests. There is no colour and no
assumption that stdout is a terminal.

## `table(headers, rows, max_width=100)`

An ASCII table with a `-` rule under the header.

- Column widths are the widest cell, then shrunk to fit 100 characters total.
- Shrinking always touches the widest column, and stops shrinking a column at 8
  characters. A table with many columns may still exceed 100.
- A cell wider than its column is cut and ends with `…`.
- Rows are padded on the right and the line is right-stripped, so trailing
  whitespace never appears.

The truncation is deliberately on the right: in a URL table the path is more
interesting than the end of the query string.

## `kv_block(pairs)`

Aligned `key: value` lines, used for report headers:

```text
file:    examples/saved-response.txt
status:  HTTP/1.1 200 OK
grade:   F (36/100)
checks:  0 pass, 7 warn, 5 fail
```

The key column is padded to the longest key plus its colon. An empty list
returns an empty string.

## `to_markdown_table(headers, rows)`

A standard Markdown table with a `---` rule row. Pipes inside cells are escaped
as `\|`, so a URL with a `|` does not break the table. No alignment markers are
emitted. An empty row list still produces the header and rule, which is why
`secrets --markdown` prints "No findings." instead of a bare table.

## `to_json(payload, indent=2)`

`json.dumps` with `sort_keys=True`, `indent=2` and `ensure_ascii=False`. Sorting
makes output stable and diffable; non-ASCII is kept as UTF-8 rather than escaped.

## Where each is used

| command | text | markdown | json |
|---|---|---|---|
| `extract` | `kv_block`-less `table` | — | yes |
| `secrets` | `table` | `to_markdown_table` | yes |
| `headers` | `kv_block` + `table` | table only | yes |
| `perms` | one host per line | — | yes |
| `decode` | raw value | — | yes |
| `hashid` | `table` | — | yes |
| `snapshot diff` | `kv_block` + lists | `kv_block` + bullets | yes |
| `rules` | `table` | — | yes |
| `info` | `kv_block` | — | yes |

A command without a Markdown mode has no `--markdown` flag; there is no silent
fallback to text.

## Output streams

- Results go to stdout, including decoded plaintext and redacted previews.
- Summaries and advisory lines go to **stderr**: `7 endpoint(s) from 4 file(s)`,
  `none were resolved`, `signature not verified`, `decoded via: base64`.
- Errors always go to stderr with a `scry: error:` prefix.

The split is what allows `scry extract … > inventory.txt` to produce a clean
table and still show the counts.

## What is not rendered

No progress bars, no spinners, no terminal-width detection, no ANSI escapes. A
run over a large directory prints nothing until it finishes, because every
renderer is called once at the end.
