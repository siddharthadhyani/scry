# Writing an engagement rule

A built-in rule is a claim about a provider. An engagement rule is a claim about
this estate's token format, and the same discipline applies: it must be narrow
enough that a reviewer believes it, and it must have a false-positive case in the
tests.

## Start from a real value

```text
acme_sess_9f2c41d7a8b34e60c15d7f92ab4e6031
```

The stable part is the prefix `acme_sess_`. The rest is 32 hex characters. A rule
built from the whole value's shape will survive the next rotation; one built
from the value itself will not.

## Write the narrowest pattern that matches

```json
{"pattern": "\\bacme_sess_[a-f0-9]{32}\\b"}
```

- Anchor with `\\b` when the token sits inside prose or code.
- Pin the alphabet (`[a-f0-9]`) rather than `\\w`: it is what separates a token
  from an identifier.
- Pin the length when you know it. `{32}` will not match a 33-character
  neighbour, which is usually a different value.
- Do not use `.*` to bridge unknowns. A pattern that matches "anything then
  acme_sess_" fires on the documentation for the token.

## Capture group

Use `group` only when the pattern deliberately captures a sub-value:

```json
{"id": "acme-db-password", "pattern": "acme_db://[^:]+:([^@]+)@", "group": 1}
```

With `group: 1` the finding's preview is the captured password; with the default
`0` it is the whole URL, which may be longer than the partial-redaction window
and therefore reveal more of the URL than you intend.

## Severity is a claim about consequences

| severity | use it when |
|---|---|
| critical | the value grants access to production or a third-party account |
| high | the value grants access to a system in scope, or is a credential |
| medium | the value is credential-shaped but may be a test value |
| low | the value is a hint, not a key |

A severity change in the built-ins needs a sentence in the PR explaining what
gets worse if it is wrong. The same standard applies to an engagement rule,
because the number is what a reader uses to decide whether to stop reading.

## Entropy floor

`entropy_min` (bits per character) is a second gate. Set it when the pattern's
alphabet is broad enough that placeholder text could match:

```json
{"entropy_min": 3.2}
```

Leave it at `0.0` for a fixed-length hex token: a 32-hex string is ~3.8 bits per
character, and a floor above that would reject real tokens.

## Redaction

There is no `redaction` key in the rule file. Custom rules always use partial
redaction, so a captured password will show its first and last characters. If
that is unacceptable, match the enclosing structure and let the built-in
database rule claim the password, or accept that the report shows four
characters.

## Validate before scanning

```sh
scry secrets saved/ --rules engagement-rules.json
```

A broken file exits 2 before any scan, with the specific problem: missing `id`,
invalid JSON, a pattern that does not compile, or an unknown severity. Fix the
message, rerun.

## Test the two cases

`CONTRIBUTING.md` requires a true positive and a false positive for a new
pattern, because a rule that fires on documentation is the main reason people
stop reading scanner output. In a test module:

```python
rules = load_rules("engagement-rules.json")
findings = scan_text("acme_sess_" + "9f" * 16, rules=rules)
self.assertEqual(findings[0].rule_id, "acme-session")
self.assertEqual(scan_text("acme_sess_<token>", rules=rules), [])
```

The second case is the one that matters. Write it first.

## When not to write a rule

If the value is high-entropy, assigned to a known key, and already caught by
`generic-assignment`, a new rule only renames the finding. Add a rule when the
shape is recognisable at a glance and a reviewer would want it named.
