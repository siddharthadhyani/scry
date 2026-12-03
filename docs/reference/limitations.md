# Limits

The tool's own README says it organises what you captured rather than finding
bugs. This page is the detail behind that sentence, including the gaps that are
bugs.

## By design

- **Offline.** No sockets, no DNS, no crawling, no signature verification, no
  cracking. `CONTRIBUTING.md` declines features that need the network.
- **Not a scanner.** Patterns and heuristics; no claim of completeness. A host
  absent from an artifact is unobserved, not absent.
- **Text only.** Binary artifacts are skipped, not decoded. An 8 MiB per-file
  cap and a 4 KiB NUL sniff apply to every file.
- **Whole corpus in memory.** `load_corpus` returns every file's text at once.

## Scope

- `--scope` is **only enforced by `extract` and `perms`.** `secrets`, `headers`,
  `decode`, `hashid`, `rules`, `info` and `snapshot diff` accept the flag and
  ignore it. A credential in an out-of-scope host's config is still reported.
- `perms` filters by scope without reporting how many candidates it dropped;
  `extract` counts them.
- A scope file denies hosts with no matching rule. There is no "allow by
  default" mode other than omitting the file.
- IDN hosts are not punycoded, so an ASCII rule will not match a Unicode
  spelling.

## Secrets

- Placeholder suppression is substring-based: a real value containing
  `example`, `sample`, `fake`, `insert` or `<` is silently dropped.
- `--min-entropy` can only **raise** a rule's floor, never lower it, despite the
  help text saying "override".
- Custom rules cannot choose full redaction; the loader ignores a `redaction`
  key, so a captured password gets the partial preview.
- A custom rule with a capture group and no `group` reports the whole match.
- Only 14 shapes are known. Provider tokens outside that list are caught only if
  they look like a high-entropy assignment beside a known keyword.
- `keywords.json` is read once per process and the generic rule is compiled at
  import; no CLI flag selects an alternative file.
- `extract` prints URLs with embedded credentials verbatim. The secrets command
  redacts; the inventory does not.

## Headers

- The body is not inspected; there is no XSS or mixed-content check.
- A specific CORS origin is informational, because the request's `Origin` is not
  in the file. Reflection cannot be detected.
- Two `Access-Control-Allow-Origin` headers are joined with `", "` and then read
  as a specific origin, so a duplicate header is not flagged.
- `grading` is a subtraction from 100; a page with few applicable headers can
  score well, and a well-configured page can score badly for reasons the checks
  cannot see.
- Cookie `Domain`, `Max-Age` and `__Host-` prefixes are not checked, and the
  name lists are truncated at eight.
- Version banners are heuristic: `\d+\.\d+` in one of the listed headers, plus
  any `X-Powered-By`.

## Extraction

- Absolute URLs must start with `http://` or `https://`. Scheme-relative
  (`//host/x`) and other schemes are missed.
- Relative routes must be quoted on both sides; unquoted routes in a stack trace
  or a log are missed.
- A trailing full stop in prose becomes part of the path.
- Static assets are dropped by extension: images, fonts, media, CSS and `.map`.
  A `.js` bundle is kept.
- A quoted `/` resolves to the base root and appears as an endpoint.
- The relative-route regex caps a route at 300 characters.

## Permutations

- Nothing is resolved, so nothing is confirmed. The list is a proposal.
- Output depends entirely on the vocabulary; the default 41 words are a starting
  point, not an estate map.
- `--limit` applies after scope filtering, so it caps visible output, not work.

## Snapshots

- The format is version 1 only; unknown versions are refused.
- Parameter changes are compared as a global set across the snapshot, not per
  endpoint.
- `churn` counts additions only. A pass that only removed endpoints reads 0.0.
- Headers and secrets are not part of a snapshot, so they cannot be diffed with
  `snapshot diff`.

## Decoding and hashes

- `decode` follows at most 6 layers and only accepts layers that produce ≥95%
  printable text.
- JWT claims are decoded, never verified; `signature_present` says nothing about
  validity.
- `decode` prints plaintext to stdout; treat that output as sensitive.
- `hashid` never consults its 8- and 16-hex-character tables, so those values
  report "no known hash shape" and exit 1.
- `hashid` cannot separate algorithms of the same width; confidence is a
  plausibility ranking, not a probability.

## Command surface

- `scry info` lists only `extract` and `info`, missing the other seven commands.
  The list is hard-coded in `cmd_info`.
- There are no config files, profiles or history; every run is fully expressed
  on the command line.
- There is one target per snapshot; comparing different targets is not guarded
  against, and the diff will simply be large.
