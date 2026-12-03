# JSON output

`--json` prints one object to stdout, sorted by key, indented two spaces. It is
the machine-readable half of the interface; the tables are the human half, and
both are supported.

```sh
scry extract saved/ --json | jq '.endpoints[] | select(.params != [])'
```

`sort_keys=True` means key order is alphabetical, not logical, and that two runs
over the same input are byte-identical. A gate message goes to stderr so stdout
stays parseable even when the exit code is 1.

## `info`

```json
{"commands": ["extract", "info"], "network": false, "tool": "scry", "version": "0.2.0"}
```

## `extract`

```json
{
  "count": 1,
  "endpoints": [{"host": "portal.example.com", "params": ["fields"], "url": "https://portal.example.com/api/v1/me?fields=email,role"}],
  "files_read": 4,
  "out_of_scope": 0,
  "scope": "examples/scope.txt",
  "snapshot": "before.json"
}
```

| key | type | notes |
|---|---|---|
| `count` | int | endpoints kept after scope filtering |
| `endpoints` | list | `{url, host, params}`; `params` is sorted |
| `files_read` | int | files that were read, not files that matched |
| `out_of_scope` | int | dropped by the scope file |
| `scope` | string | the scope source, `<open>` without one |
| `snapshot` | string | present only with `--save`; the path written |

## `secrets`

```json
{
  "breaching": 2,
  "count": 4,
  "fail_on": "high",
  "files_read": 4,
  "findings": [
    {
      "entropy": 4.58,
      "line": 4,
      "name": "High-entropy value assigned to a credential-ish key",
      "path": "examples/leaky-config.json",
      "preview": "Zq8v…9xD3",
      "rule": "generic-assignment",
      "severity": "medium"
    }
  ]
}
```

| key | type | notes |
|---|---|---|
| `count` | int | all findings |
| `breaching` | int | findings at or above `fail_on`; 0 when `fail_on` is `never` |
| `fail_on` | string | the threshold used |
| `findings[].rule` | string | rule id, not the display name |
| `findings[].preview` | string | redacted; the raw value is never present |
| `findings[].entropy` | number | bits per character, two decimals |

## `rules`

```json
{"count": 14, "rules": [{"entropy_min": 0.0, "id": "aws-access-key", "name": "AWS access key ID", "severity": "critical"}]}
```

`entropy_min` is `0.0` for rules without a floor.

## `headers`

```json
{
  "checks": [{"advice": "...", "detail": "...", "id": "csp", "severity": "high", "status": "fail", "title": "Content-Security-Policy"}],
  "counts": {"fail": 5, "info": 0, "pass": 0, "warn": 7},
  "file": "examples/saved-response.txt",
  "grade": "F",
  "score": 36,
  "status": 200
}
```

`status` is the HTTP status code parsed from the response, not the check status;
each check has its own `status` of `pass`, `warn`, `fail` or `info`. `advice` is
empty on a passing check.

## `perms`

```json
{"count": 3, "domain": "example.com", "hosts": ["admin.example.com", "admin-example.example.com", "example-admin.example.com"]}
```

## `decode`

Chain mode:

```json
{"decoded": "hello", "input": "aGVsbG8=", "steps": ["base64"]}
```

`steps` is empty when nothing was removed. JWT mode emits the token's parts
instead, with no `input`/`steps` wrapper:

```json
{"header": {"alg": "HS256"}, "payload": {"sub": "123"}, "signature_present": true}
```

## `hashid`

```json
{"candidates": [{"confidence": 0.55, "name": "MD5", "note": "Most common 32-hex hash."}], "input": "5f4d…cf99"}
```

`candidates` is an empty list on no match, and the command exits 1.

## `snapshot diff`

```json
{
  "added": ["https://example.com/c"],
  "after": "2026-12-03T06:30:00Z",
  "before": "2026-11-03T06:30:00Z",
  "churn": 0.333,
  "gone_params": [],
  "new_params": ["debug"],
  "removed": [],
  "target": "example.com",
  "unchanged": 2
}
```

`before` and `after` are the snapshots' creation timestamps, not file paths.

## Stability

These shapes are what the CLI tests assert. Adding a key is a compatible change;
renaming one is not, and the changelog records either.
