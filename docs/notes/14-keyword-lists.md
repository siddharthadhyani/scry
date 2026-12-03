# The keyword file

The generic assignment rule needs to know what a credential key is called. That
list lives in `src/scry/data/keywords.json` rather than in Python, so it can grow
without touching code and an engagement can ship its own copy.

## Shape

```json
{
  "version": 1,
  "comment": "Keys that commonly hold a credential…",
  "assignment_keywords": [
    "access_key", "access_token", "api-key", "api_key", "apikey",
    "auth_token", "client_secret", "credential", "credentials",
    "passwd", "password", "private_key", "pwd", "refresh_token",
    "secret", "secret_key", "signing_key", "token"
  ],
  "ignore_values": [
    "false", "n/a", "na", "none", "null", "number",
    "object", "string", "true", "undefined", "unknown", "nullptr"
  ]
}
```

`version` and `comment` are documentation for a human reader; the loader uses
only the two lists. A missing or empty list falls back to a five-keyword set in
`_FALLBACK_KEYWORDS`, so a broken file degrades the generic rule rather than
disabling the tool.

## How the pattern is built

Keywords are escaped and sorted longest-first, so `access_token` is tried before
`token` and the alternation cannot stop early on a prefix:

```text
(?i)["']?(?:access_token|access_key|client_secret|…|token)["']?\s*[:=]\s*["']([A-Za-z0-9_\-./+=]{16,128})["']
```

The value must be quoted, 16–128 characters, and drawn from that alphabet.
The capture group is the value; `group=1` is what the rule reports.

## Loaded once per process

```python
@lru_cache(maxsize=1)
def load_keywords(path: Optional[str] = None) -> Dict[str, List[str]]:
```

and the generic rule is compiled at import time:

```python
GENERIC_RULE: Rule = _generic_rule()
```

Two consequences:

- Editing `keywords.json` requires a new process. A running CLI will not pick it
  up mid-run, and a test that monkeypatches the file must clear the cache.
- There is no CLI flag for an alternative keyword file. `load_keywords(path)`
  accepts one, but no command passes it. A second engagement with different key
  names needs `--rules` with an explicit pattern instead of a new keyword list.

## Why a file at all

The word list is the part most likely to differ between organisations
(`api_key` vs `api-key` vs `apikey`), and the part most likely to be edited by
someone who does not want to read Python. Keeping it in JSON makes that edit a
data change, reviewable in a diff, with no chance of breaking the regex
construction.

## What it does not cover

The keyword list only feeds the generic rule. A provider-shaped token is matched
by its own pattern regardless of the key name beside it, which is why
`session_token: "eyJ…"` is reported by the JWT rule and not by
`generic-assignment`. See [08-secret-rule-catalog.md](08-secret-rule-catalog.md).
