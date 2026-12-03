# Snapshot format

A snapshot is the inventory `extract` produced, plus enough metadata to compare
it later. It is plain JSON written with `indent=2, sort_keys=True` and a trailing
newline, so two snapshots diff cleanly in a text viewer as well as through
`scry snapshot diff`.

## Shape

```json
{
  "count": 2,
  "created": "2026-12-03T06:30:00Z",
  "endpoints": [
    "https://portal.example.com/api/v1/me?fields=email,role",
    "https://portal.example.com/api/v1/orders?page=1&per_page=25"
  ],
  "params": {
    "https://portal.example.com/api/v1/me?fields=email,role": ["fields"],
    "https://portal.example.com/api/v1/orders?page=1&per_page=25": ["page", "per_page"]
  },
  "target": "portal.example.com",
  "tool": "scry",
  "version": 1
}
```

| key | type | notes |
|---|---|---|
| `version` | int | format version, currently `1` |
| `tool` | string | `scry`; informational |
| `created` | string | UTC, `YYYY-MM-DDTHH:MM:SSZ` |
| `target` | string | label; `--target`, else `--base`, else `unspecified` |
| `count` | int | length of `endpoints`; not trusted on load |
| `endpoints` | list of strings | canonical URLs, insertion order |
| `params` | object | URL → sorted list of parameter names |

URLs are canonical (`normalize_url`), so the keys of `params` are exactly the
entries in `endpoints`. `count` is written for a human reading the file; the
loader uses the list length.

## Loading

`load_snapshot` raises `ValueError`, which becomes exit 2, when:

- the file cannot be read (`cannot read snapshot …`);
- the content is not valid JSON;
- the top level is not an object;
- `version` is present and not `1` (`unsupported snapshot version`);
- `endpoints` is present and not a list.

Missing keys default: `target` to `""`, `created` to `""`, `tool` to `scry`,
`version` to `1`, `params` to `{}`. A `params` value that is not a dict is
replaced by `{}` rather than rejected, because a diff can still work on URLs
alone.

## Writing

```sh
scry extract capture/ --base https://portal.example.com/ --save snapshots/2026-12.json --target portal.example.com
```

`save_snapshot` creates parent directories, writes the file, and returns the
path, which `extract` prints as `snapshot: …` and reports as `"snapshot"` in
JSON.

The file name is yours. `.gitignore` excludes `*.snapshot.json` and `out/`, so a
convention of `snapshots/<target>-<date>.json` is a deliberate choice either to
commit or to keep out of the repository.

## Ordering

- `endpoints` keeps the order `extract` produced: file order, then first
  occurrence of each canonical URL.
- `params` values are sorted, because `_params_of` sorts.
- `json.dumps(sort_keys=True)` orders the object keys, so the file is stable
  regardless of insertion order.

## Compatibility

`version` is the contract. A future format change bumps it; the loader refuses
unknown versions instead of guessing. There is no reader for older versions
because there are none — `1` is the first.
