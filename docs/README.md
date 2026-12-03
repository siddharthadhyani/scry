# scry documentation

Everything below describes a tool that reads files. No page here assumes a
network request was made, and none of the code paths being described opens a
socket.

The top-level [README](../README.md) is the tour. This directory is the detail.

## Start here

| page | what it covers |
|---|---|
| [architecture.md](architecture.md) | module map and the reasoning behind it |
| [walkthrough.md](walkthrough.md) | one engagement, start to finish, against `examples/` |
| [scope.md](scope.md) | the scope file, and what "out of scope" does to output |

## Notes — how it works

Short pages, one behaviour each, written from the source rather than from
intent.

| note | subject |
|---|---|
| [01-pipeline.md](notes/01-pipeline.md) | what happens between a file on disk and a printed row |
| [02-file-discovery.md](notes/02-file-discovery.md) | which files are read, which are skipped, and why |
| [03-url-extraction.md](notes/03-url-extraction.md) | what the URL patterns match, and what they miss |
| [04-relative-routes.md](notes/04-relative-routes.md) | why `--base` exists and how relative routes resolve |
| [05-url-normalisation.md](notes/05-url-normalisation.md) | canonicalisation, and what it changes about dedupe |
| [06-host-normalisation.md](notes/06-host-normalisation.md) | the single host reduction every rule depends on |
| [07-scope-evaluation.md](notes/07-scope-evaluation.md) | last-match-wins, and which commands enforce it |
| [08-secret-rule-catalog.md](notes/08-secret-rule-catalog.md) | the fourteen built-in rules and their severities |
| [09-entropy.md](notes/09-entropy.md) | how the entropy floor is computed and overridden |
| [10-placeholder-suppression.md](notes/10-placeholder-suppression.md) | the values that are never reported |
| [11-redaction.md](notes/11-redaction.md) | what a preview keeps and what it masks |
| [12-custom-rules.md](notes/12-custom-rules.md) | the engagement rule file and its validation |
| [13-finding-deduplication.md](notes/13-finding-deduplication.md) | why one string produces one finding |
| [14-keyword-lists.md](notes/14-keyword-lists.md) | the keyword file behind the generic rule |
| [15-header-scoring.md](notes/15-header-scoring.md) | the subtraction that produces a grade |
| [16-cookie-checks.md](notes/16-cookie-checks.md) | cookie problems aggregated by issue |
| [17-cors-limits.md](notes/17-cors-limits.md) | what CORS can be judged offline, and what cannot |
| [18-permutation-families.md](notes/18-permutation-families.md) | the three naming families and their ordering |
| [19-decoding-chains.md](notes/19-decoding-chains.md) | layer peeling, its order and its guard |
| [20-snapshot-diff.md](notes/20-snapshot-diff.md) | how churn and parameter changes are defined |

## Reference — lookup tables

| page | subject |
|---|---|
| [cli.md](reference/cli.md) | every command, flag and default |
| [exit-codes.md](reference/exit-codes.md) | the exit code each command returns, and when |
| [json-output.md](reference/json-output.md) | the payload shape of every `--json` mode |
| [file-types.md](reference/file-types.md) | the suffix allow-list and the size cap |
| [scope-grammar.md](reference/scope-grammar.md) | the scope file grammar in full |
| [header-checks.md](reference/header-checks.md) | every header check, weight and verdict |
| [hash-shapes.md](reference/hash-shapes.md) | prefixes, lengths and the confidences attached |
| [snapshot-schema.md](reference/snapshot-schema.md) | the snapshot file format |
| [rendering.md](reference/rendering.md) | text tables, Markdown and JSON rendering rules |
| [limitations.md](reference/limitations.md) | the limits, and the gaps that are known |
| [glossary.md](reference/glossary.md) | the vocabulary used across these pages |
| [faq.md](reference/faq.md) | the questions the design invites |

## Guides — tasks

| page | subject |
|---|---|
| [capturing-artifacts.md](guides/capturing-artifacts.md) | producing the files scry reads |
| [first-triage.md](guides/first-triage.md) | a first pass over a new capture |
| [ci-integration.md](guides/ci-integration.md) | gating a pipeline on scry's exit codes |
| [writing-rules.md](guides/writing-rules.md) | writing an engagement-specific secret rule |
| [monthly-diff.md](guides/monthly-diff.md) | the recurring capture-and-diff routine |
| [reporting-findings.md](guides/reporting-findings.md) | turning output into a defensible write-up |
| [troubleshooting.md](guides/troubleshooting.md) | symptom, cause and fix |
