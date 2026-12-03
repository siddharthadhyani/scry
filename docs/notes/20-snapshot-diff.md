# What changed is the short list

The whole surface is a long document. The difference between last month's
capture and this one is a page a client can act on. `snapshot.diff` is built
around that asymmetry.

## The inputs

Two snapshot files written by `extract --save`. Each holds canonical URLs,
their parameter names, a target label and a creation timestamp. The format is in
[../reference/snapshot-schema.md](../reference/snapshot-schema.md).

Both sides are normalised again on load, so a hand-edited snapshot that kept a
default port still compares correctly. The comparison is set arithmetic:

```python
added   = sorted(new - old)
removed = sorted(old - new)
unchanged = len(old & new)
```

## Churn

```python
total = len(self.added) + self.unchanged
churn = round(len(self.added) / total, 3)
```

Churn is the fraction of the new surface that is new. It answers "how much of
what I am looking at did I not see last time", which is a more useful number than
"how many endpoints exist". It is 0.0 when nothing was added, and it cannot
exceed 1.0. A churn of 0.25 means a quarter of the current inventory appeared
since the previous capture.

Churn ignores removals. A pass where ten endpoints disappeared and nothing
appeared reads 0.0 — accurate for "nothing new", misleading for "nothing
changed". Read `removed` alongside it.

## Parameters

Parameter names are compared as a **global set**, not per endpoint:

```python
new_params  = sorted(after.param_names - before.param_names)
gone_params = sorted(before.param_names - after.param_names)
```

`param_names` is the union of the parameter lists of every endpoint in the
snapshot. Consequences:

- A parameter that appears on a new endpoint is reported as new even if it
  existed on another endpoint last month.
- A parameter that moves from one endpoint to another does not appear at all,
  because the union is unchanged.
- A parameter that disappears from every endpoint is reported as gone.

Per-endpoint parameter changes live in `added`/`removed`: a URL whose query
changed canonicalises to a different string, so it appears as one removal and one
addition. That is usually the most interesting line in the diff, and it is why
normalisation sorts the query rather than preserving it.

## Emptiness and the gate

`is_empty()` is true only when there are no added URLs, no removed URLs, no new
parameter names and no gone ones. `--fail-on-change` turns a non-empty diff into
exit 1.

A diff that only changed the `created` timestamp is empty. Captures are dated and
the dates differ; the gate ignores them.

## Target and timestamps

- `target` comes from the *after* snapshot, falling back to the before snapshot
  when the new one has none.
- The `before` and `after` fields in the payload are the snapshots' `created`
  timestamps, not file names. A report can say when each capture was taken.

## What is not diffed

- Header posture. Snapshots store endpoints, not responses; run `headers` on each
  capture separately and diff the grades by hand.
- Secrets. Same reason: findings are not part of the snapshot.
- Endpoint ordering. Both sides are sets, so a reordered file produces no diff.
