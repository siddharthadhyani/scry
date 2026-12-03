# Using the gates in CI

`scry` is built for pipelines: no network, deterministic output, and an exit code
that distinguishes "a finding" from "a broken run". A job needs nothing beyond
Python and the package.

```sh
python3 -m pip install -e .
```

## The three gates

| gate | command | exits 1 when |
|---|---|---|
| secrets | `scry secrets saved/ --fail-on high` | a finding is at or above the threshold |
| headers | `scry headers resp.txt --fail-under 80` | the score is below the number, or a high/critical check failed |
| change | `scry snapshot diff before.json after.json --fail-on-change` | anything appeared or disappeared |

`--fail-on never` disables the secrets gate without changing the findings list —
useful for a report-only job.

## A job that uses all three

```yaml
name: recon-checks
on: [push]

jobs:
  scry:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.x"
          cache: pip
      - run: python -m pip install -e .
      - name: Inventory
        run: scry extract captured/ --scope scope.txt --json > inventory.json
      - name: Credential scan
        run: scry secrets captured/ --fail-on high
      - name: Header floor
        run: |
          for f in captured/*.response; do
            scry headers "$f" --fail-under 80 || exit 1
          done
```

Two details matter in the loop: `--fail-under` does not suppress the
high/critical failure rule, and a `for` loop should exit explicitly so the last
command's status is the job's status.

## Reading the result as data

```sh
scry secrets captured/ --json > secrets.json || true
jq -r '.findings[] | select(.severity == "critical") | "\(.path):\(.line) \(.rule)"' secrets.json
```

`--json` keeps stdout parseable even when the exit code is 1; the gate message
goes to stderr. The payload shapes are in
[../reference/json-output.md](../reference/json-output.md).

## Gating on the diff

```sh
scry extract captured/ --save after.json --target portal.example.com --json > /dev/null
scry snapshot diff baseline.json after.json --fail-on-change || {
  echo "new surface since baseline" >&2
  exit 1
}
```

Keep `baseline.json` as a committed artifact if the job runs on a fresh runner.
If it is regenerated from the default branch, the gate means "changed relative to
the branch" rather than "changed relative to last release".

## What not to do

- **Do not wire `secrets` at `--fail-on low`.** A low-severity finding is a
  token shape without provider evidence; gating on it trains people to bypass the
  job.
- **Do not treat exit 2 as a finding.** A broken scope file or an unreadable
  snapshot is a configuration error, and the job should fail with a different
  message.
- **Do not commit real captures.** The repository's own CI scans `examples/`,
  which is synthetic. A real engagement's files belong outside the repo, and any
  snapshot of them should be checked for embedded credentials before it is
  committed.

## Determinism

The same input produces byte-identical output: files are read in sorted order,
endpoints keep first-seen order, findings are sorted, JSON keys are sorted. That
is what makes a diff of two runs meaningful, and it is why caching a successful
job by input hash is safe.

## Measured baseline for this repository

```sh
scry secrets examples/ --fail-on critical   # exit 0: four findings, two at high
scry secrets examples/                       # exit 1: default threshold is high
```

The CI workflow uses the first form, which is why the repository's own examples
do not fail the build.
