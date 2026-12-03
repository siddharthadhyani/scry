# Exit codes

| code | meaning |
|---|---|
| 0 | ran cleanly, nothing worth failing over |
| 1 | a gate was breached |
| 2 | bad input: a file, a flag value, a rules file or a snapshot was unusable |

The three-way split is the interface. A secret scan that always exits 0 is
decoration, and a gate that exits 2 on a finding teaches people to ignore it.
`tests/test_cli.py` pins these codes.

## Per command

| command | 0 | 1 | 2 |
|---|---|---|---|
| `info` | always | — | — |
| `extract` | inventory produced, including empty | — | none of the given paths exist; scope file unreadable |
| `secrets` | no finding at or above `--fail-on`, or `--fail-on never` | at least one finding at or above the threshold | rules file missing, invalid JSON, malformed rule, bad severity |
| `rules` | always | — | — |
| `headers` | score ≥ `--fail-under` (or no gate) **and** no high/critical failure | score below `--fail-under`, **or** any high/critical check failed | file missing, unreadable text, no HTTP status line |
| `perms` | candidates printed (possibly zero) | — | invalid domain, unreadable wordlist |
| `decode` | value decoded, or printed unchanged | — | empty value, malformed JWT |
| `hashid` | at least one candidate | no known shape | — |
| `snapshot diff` | no diff, or diff without `--fail-on-change` | diff present with `--fail-on-change` | snapshot missing, invalid JSON, unsupported version |

Argparse errors (unknown command, missing required argument, bad choice for
`--fail-on`) exit 2 via `SystemExit`, before a handler runs. `--version` and a
bare `scry` with no command exit 0.

## The three that surprise people

**`headers` exits 1 without a gate.** After the `--fail-under` check, the handler
looks for failed checks at high or critical severity and returns 1 if any exist.
A CI job running `scry headers resp.txt` fails on an absent CSP. If that is not
what you want, there is no flag to disable it; parse `--json` and decide yourself.

**`hashid` exits 1 as a gate.** "Could not identify" is treated as worth failing
over, because a pipeline that expects hashes should notice one it cannot read.
An empty input string also lands here.

**`decode` exits 0 on no progress.** A plain value is echoed with "no known
encoding layer was removed" on stderr. The input was readable; it simply had no
layers. Treat the stderr line as the signal, not the exit code.

## Message placement

Every exit-2 cause prints one line to stderr:

```text
scry: error: no such file: saved/nope.txt
scry: error: cannot read scope file scope.txt: …
scry: error: rules.json is not valid JSON: …
```

Gate messages also go to stderr, and `secrets --json` suppresses its gate message
to keep stdout parseable while still exiting 1:

```text
2 finding(s) at or above high
score 36 is below --fail-under 80
1 high-severity failure(s): csp, cookie-httponly-session
```

`snapshot diff --fail-on-change` prints nothing extra; the exit code is the
message.

## Writing a wrapper

```sh
scry secrets saved/ --fail-on high || case $? in
  1) echo "findings above threshold" >&2 ;;
  2) echo "scry could not read its input" >&2 ;;
esac
```

Distinguishing 1 from 2 is why the contract exists: a finding and a broken run
need different responses.
