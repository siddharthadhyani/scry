# The recurring pass

A single inventory is a long list. Two inventories are a short one: what
appeared since last time is the part worth reading. This is the routine that
makes that true.

## Once, at the start

Name the snapshot after the target and the month, and keep the target label
stable:

```sh
scry extract captured/ --base https://portal.example.com/ --scope scope.txt \
  --save snapshots/2026-11-portal.json --target portal.example.com
```

`--target` is the label that appears in every future diff. Changing it later does
not break anything, but it makes old and new files look like different targets
when you read them side by side.

## Every month

```sh
# 1. capture into captured/<month>/ (see capturing-artifacts.md)
scry extract captured/2026-12/ --base https://portal.example.com/ --scope scope.txt \
  --save snapshots/2026-12-portal.json --target portal.example.com

# 2. compare
scry snapshot diff snapshots/2026-11-portal.json snapshots/2026-12-portal.json
```

Read the output in this order:

1. **`added`** — endpoints that did not exist last month. New surface is where
   new mistakes are.
2. **`new params`** — a known route that grew a `debug` or `admin` parameter is
   usually the most interesting line in the report.
3. **`removed`** — decommissioned surface, or a capture that missed something.
   Both are worth knowing before you claim the estate shrank.
4. **`churn`** — added ÷ (added + unchanged). A quarter means a quarter of the
   current inventory is new. It ignores removals, so do not read it as "how much
   changed".

## A status gate, if you want one

```sh
scry snapshot diff before.json after.json --fail-on-change --json > diff.json
```

Exit 1 means something changed; the JSON holds the details. This is most useful
inside CI, where "the surface changed" is the signal and a human reads
`diff.json` afterwards.

## What the diff cannot tell you

- **Header posture.** Snapshots hold endpoints, not responses. Run `headers`
  against each month's captures and compare the scores and failing rows by hand.
- **Credentials.** Findings are not part of a snapshot. Run `secrets` on the new
  capture and compare the counts.
- **Per-endpoint parameter moves.** Parameter names are compared as a global set,
  so a parameter that moved from `/a` to `/b` does not appear in `new_params`.
  The URL appears once in `added` and once in `removed`, which is where to look.

## Keeping the files

Snapshots are JSON and diff cleanly, so committing them under `snapshots/` gives
you a history of the surface in the same repository as the engagement notes. The
default `.gitignore` excludes `*.snapshot.json` and `out/`; the name above
(`2026-12-portal.json`) is deliberately outside that pattern.

If the snapshot contains hosts you cannot commit, keep the directory outside the
repository and archive it with the engagement folder instead. Either way, keep
the raw captures: the snapshot is derived and can be regenerated, the capture
cannot.

## The habit

Capture once, query offline forever. When someone asks "was that endpoint there
last month, and did it take a `debug` parameter then", the answer is a diff of
two files, not a memory of a browser tab.
