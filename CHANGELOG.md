# Changelog

All notable changes to `scry` are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-03

### Added

- `extract` collects absolute URLs and quoted relative routes, normalises them
  (lowercased host, no default port, no fragment, sorted query, tracking
  parameters removed) and reports the parameter names each endpoint carries.
- `extract --save` writes a snapshot; `snapshot diff` reports added, removed and
  changed surface with a churn percentage.
- `secrets` matches provider-shaped tokens plus a general high-entropy
  assignment rule, redacts every value at creation, and supports custom rules
  from JSON. `--fail-on` turns findings into an exit code.
- `rules` lists the built-in detection patterns with their entropy floors.
- `headers` parses captured responses and grades CSP, HSTS, `nosniff`, framing
  protection, `Referrer-Policy`, `Permissions-Policy`, CORS, cookie attributes
  and version banners out of 100, with `--fail-under SCORE` as a CI gate.
- `perms` generates subdomain candidates across prefix, suffix and nested naming
  families, with optional numeric variants and a wordlist file.
- `decode` peels base64, URL and hex layers and reports the steps; `--jwt`
  decodes header and payload without verifying the signature.
- `hashid` ranks candidate algorithms by prefix and shape with a confidence.
- Scope files: last-match-wins allow-lists with `.example.com`, `*.example.com`,
  network ranges and `!` exclusions. Out-of-scope hosts are counted, not
  silently dropped.
- `--json` on every command, `--markdown` on the report-style ones.
- CI on Python 3.9, 3.11 and 3.13; 200+ unit tests; no third-party dependencies.

### Fixed

- A database URL is reported once, as a connection string, instead of also
  matching the generic URL-credentials rule.
- Passwords captured from connection strings are fully masked; partial redaction
  exposed half of a 16-character password.
- A bad `--scope` file exits 2 like every other input error instead of raising a
  `SystemExit` with a string code.
- `--json` and `--scope` are accepted after the subcommand as well as before it.

## [0.1.0] - 2026-12-02

### Added

- Initial package: scope enforcement, endpoint extraction, secret scanning,
  header grading, permutations, codec, hash identification, snapshots and the
  reporting helpers behind the CLI.
