# Scope decisions are last-match-wins

A scope file is an ordered allow-list. Each line becomes a `Rule`, and the rule
that decides a host is the **last** one that matches it. That is the whole
semantics, and it mirrors how a bug bounty scope table reads: inclusions first,
carve-outs after.

```text
.example.com
!jump.example.com
!internal.example.com
```

`api.example.com` is allowed by line 1. `jump.example.com` matches line 1 and
line 2, so line 2 wins and it is denied.

## Decision procedure

```python
winner = None
for rule in self.rules:
    if rule.matches(name):
        winner = rule
return winner          # None means "no rule matched"
```

`allows()` is `winner is not None and not winner.negated`. Two consequences
follow, and they are the ones that surprise people:

1. **A host with no matching rule is denied.** A scope file is not a filter
   applied on top of an open world; it is the world. Add `*` as the first line
   only when you mean "everything, except…".
2. **Negation only removes what an earlier line added.** `!x.example.com` alone
   denies a host that was already denied. There is no "deny by default, allow
   exceptions" mode, because the file is ordered.

## Which commands enforce it

`--scope` is accepted by every subcommand (`flags()` adds it after the command
as well as before it), but only two handlers consult it:

| command | scope applied? |
|---|---|
| `extract` | yes — endpoints filtered, drops counted |
| `perms` | yes — candidate hosts filtered, drops not counted |
| `secrets` | **no** |
| `headers` | no |
| `decode` | no |
| `hashid` | no |
| `snapshot diff` | no |
| `rules`, `info` | no |

The distinction is meaningful: `secrets` reads files you gave it and reports
what is in them, including a credential that belongs to a host outside the
engagement. If a scan must be scope-limited, the artifacts you pass it are the
boundary. This is recorded under [../reference/limitations.md](../reference/limitations.md)
rather than quietly fixed, because changing it would change the exit code of
existing CI jobs.

## Errors

`Scope.from_file` raises `ValueError` when the file cannot be read; `parse_rule`
raises when a line is `!` with nothing after it, or a `.`/`*.` rule has no host.
Handlers convert that into exit 2 with a one-line message. A file with zero
rules is legal and denies everything.

## The `scope` field in JSON

`extract --json` reports `"scope": "examples/scope.txt"` — the source string,
not the parsed rules. `Scope.to_dict()` can emit the rules, but no CLI command
uses it yet; the payload is meant for a consumer that wants to re-run the same
decision elsewhere.

## Beyond the CLI

The module holds more than the commands use: `explain(host)` (which rule decided
and whether it allowed), `require(host)` (raise `OutOfScope`) and
`partition(hosts)` (split into allowed and rejected). They exist for embedding
`scry` in a larger tool, and they are tested directly.
