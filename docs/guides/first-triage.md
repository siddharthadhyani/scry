# A first pass over a new capture

This is the order that produces a usable picture fastest. It assumes the
artifacts already exist — see
[capturing-artifacts.md](capturing-artifacts.md) if they do not.

## 0. Write the scope file first

Before opening anything:

```text
# engagement, <date>
.example.com
!legacy.example.com
```

Writing it after you have looked at the output is how an out-of-scope host ends
up in a report. The file is an allow-list: a host with no matching rule is
dropped.

## 1. Inventory

```sh
scry extract saved/ --base https://portal.example.com/ --scope scope.txt
```

Read the summary line, not just the table:

```text
7 endpoint(s) from 4 file(s)
```

- Seven from four files is plausible. Two from four files is not — check the
  file count and the `--base`.
- If `out of scope` is non-zero, the artifact links to another host. That is
  worth a line in the notes before it is worth a filter change.

Then save the snapshot immediately, so the next pass has something to compare:

```sh
scry extract saved/ --base https://portal.example.com/ --scope scope.txt \
  --save snapshots/2026-11-portal.json --target portal.example.com
```

## 2. Credentials

```sh
scry secrets saved/ --fail-on high
```

Exit 1 means at least one finding at or above high. Read the previews, then open
the file at `path:line` to see the real value. The preview is designed to locate,
not to read.

If a finding looks like a documentation example, confirm it against the
suppression list in
[../notes/10-placeholder-suppression.md](../notes/10-placeholder-suppression.md)
before assuming the scanner missed it.

## 3. Header posture, one response at a time

```sh
for f in saved/*.response; do scry headers "$f"; done
```

Record the score **and the failing rows**. The grade is a summary; the rows are
the advice. A 36 on a static page and a 36 on a login form are different
problems.

`scry headers` exits 1 on any high or critical failure, so a loop with `set -e`
will stop at the first one. Use `|| true` and read the output, or `--json` and
collect.

## 4. Values that need decoding

Anything that looks base64, hex or JWT-shaped:

```sh
scry decode '<value>'
scry decode '<token>' --jwt
```

For a JWT, the claims tell you the application's model (`role`, `sub`, `scope`).
They do not prove the token is valid, and the report should say so.

## 5. Hashes

```sh
scry hashid '<value>'
```

Exit 1 means no known shape. Note that 8- and 16-character hex values always
land there: a known gap, not a verdict about your value.

## 6. Candidate hosts, if the engagement allows

```sh
scry perms example.com --words words.txt --numbers 3 --limit 50
```

Nothing is resolved. Treat the list as a question for the asset owner or as
input for whatever resolver the engagement permits.

## 7. Write down the four numbers

Before the details fade:

| fact | value |
|---|---|
| endpoints observed | 7 |
| out-of-scope drops | 0 |
| credential findings | 4 (2 at high) |
| worst header score | 36 (F) |

Those four lines are the executive summary, and all of them are reproducible from
the files in the engagement folder.
