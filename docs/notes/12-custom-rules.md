# Rules for one engagement

Built-in patterns cover providers. Engagements have their own token shapes, and
`--rules FILE` is how those get in without editing the tool.

```sh
scry secrets saved/ --rules engagement-rules.json
```

## File shape

Either a bare list or an object under `rules`:

```json
{
  "rules": [
    {
      "id": "acme-session",
      "name": "Acme session token",
      "pattern": "acme_sess_[a-f0-9]{32}",
      "severity": "critical",
      "group": 0,
      "entropy_min": 0.0
    }
  ]
}
```

| key | required | default | meaning |
|---|---|---|---|
| `id` | yes | — | stable identifier in output and tests |
| `pattern` | yes | — | a Python regular expression, compiled with no flags |
| `name` | no | the id | human label in the table |
| `severity` | no | `medium` | one of `low`, `medium`, `high`, `critical` |
| `group` | no | `0` | capture group to report; `0` is the whole match |
| `entropy_min` | no | `0.0` | bits per character required before reporting |

`pattern` is compiled without `re.IGNORECASE` or any other flag, so write
`(?i)` into the pattern when case should not matter.

## Precedence

Custom rules are **prepended** to the built-in tuple, so they are tried first.
That is what lets an engagement rule claim its own token before a generic
built-in reports the same value under a vaguer name. The practical effect:

```text
custom rule matches "acme_sess_…"        → reported as acme-session
generic-assignment would also match       → blocked, span already claimed
```

If you want to *replace* a built-in rule rather than precede it, you cannot:
`--rules` adds. Set `--fail-on never` and filter the JSON, or keep the built-in's
severity in mind when reading the output.

## What a custom rule cannot set

The loader reads six keys and ignores the rest. In particular there is no
`redaction` key, so a custom rule always uses the default partial redaction:
four characters either side for values of 16 or more. If the captured group is a
password rather than a token, that is too much, and the value will be partly
visible in the report. The only full-redaction rule in the tool is
`db-connection-string`, which is built in.

## Validation

`load_rules` raises `ValueError`, which the handler turns into exit 2, for:

- a file that cannot be read;
- invalid JSON (`"not valid JSON"` names the file);
- a document whose top level is neither a list nor an object with `rules`;
- a rule entry that is not an object;
- a rule missing `id` or `pattern`;
- a pattern that does not compile (the message includes the rule id);
- an unknown `severity`, raised when the `Rule` is constructed.

The failure is reported before any file is scanned, so a broken rules file never
produces a partial report.

## Writing one

See [../guides/writing-rules.md](../guides/writing-rules.md) for the design
questions — how narrow the pattern should be, when to use a capture group, and
what a severity is claiming.
