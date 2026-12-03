# Glossary

| term | meaning here |
|---|---|
| **artifact** | a file you already captured: a saved response, a JS bundle, a config dump, a log, a `robots.txt` |
| **corpus** | the files `load_corpus` read for one command, as `(path, text)` pairs |
| **endpoint** | a canonical URL plus its parameter names and host |
| **canonical URL** | the output of `normalize_url`: lowercase scheme and host, no default port, no fragment, sorted query, tracking keys removed |
| **surface** | the set of endpoints an engagement has observed; what a snapshot records |
| **scope rule** | one line of a scope file: exact, suffix, subdomain, network or any, optionally negated |
| **open scope** | the default when no scope file is given: a single `*` rule |
| **dropped** | an endpoint or candidate host removed by scope filtering; `extract` counts these |
| **finding** | one redacted match with a rule id, severity, path, line and entropy |
| **rule** | a regex plus severity, capture group, entropy floor and redaction mode |
| **preview** | the redacted form of a matched value, safe to paste into a ticket |
| **placeholder** | a value that looks like a credential but is documentation; suppressed |
| **entropy floor** | the bits-per-character a value must reach before a rule reports it |
| **partial redaction** | keeps the first and last characters of a value; the default |
| **full redaction** | replaces the value with `…`; used for database passwords |
| **check** | one header verdict: id, status, severity, detail and advice |
| **grade** | the letter derived from the header score: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, F below |
| **penalty** | the weight subtracted for a failed check, or half of it for a warning |
| **gate** | a flag that turns a result into exit 1: `--fail-on`, `--fail-under`, `--fail-on-change` |
| **churn** | added endpoints ÷ (added + unchanged), rounded to three decimals |
| **snapshot** | the JSON inventory written by `extract --save` |
| **target** | the label a snapshot carries, used by a diff |
| **permutation** | a generated candidate hostname; never resolved |
| **family** | a naming convention for permutations: prefix, suffix, reverse suffix or nested |
| **layer** | one encoding removed by `decode`: url, base64 or hex |
| **claims** | the decoded payload of a JWT; not proof of anything |
| **base** | the URL that relative routes resolve against (`--base`) |
| **exit 1 / exit 2** | a gate was breached / the input was unusable |

## Notation used in these pages

- `monospace` names a file, flag, function or literal value.
- A line like `scry: error: …` is stderr output, verbatim.
- Tables of severities use the tool's own four levels: `low`, `medium`, `high`,
  `critical`.
- "Measured" means the number came from running the tool, not from reading the
  code.
