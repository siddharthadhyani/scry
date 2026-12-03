# The fourteen built-in rules

`secrets.py` carries a fixed tuple of rules. Each has an id, a compiled pattern,
a severity, an optional capture group, an optional entropy floor, and a
redaction mode. Rules are tried in tuple order, but the ordering that matters is
that custom rules are **prepended** — see [12-custom-rules.md](12-custom-rules.md).

| id | name | severity | group | entropy floor | redaction |
|---|---|---|---|---|---|
| `aws-access-key` | AWS access key ID | critical | 0 | — | partial |
| `private-key` | Private key block | critical | 0 | — | partial |
| `github-token` | GitHub token | critical | 0 | — | partial |
| `slack-token` | Slack token | critical | 0 | — | partial |
| `stripe-live-key` | Stripe live secret key | critical | 0 | — | partial |
| `google-api-key` | Google API key | high | 0 | — | partial |
| `sendgrid-key` | SendGrid API key | critical | 0 | — | partial |
| `npm-token` | npm token | high | 0 | — | partial |
| `digitalocean-token` | DigitalOcean token | critical | 0 | — | partial |
| `jwt` | JSON Web Token | medium | 0 | — | partial |
| `db-connection-string` | Database connection string with password | high | 1 | — | **full** |
| `bearer-token` | Bearer token | medium | 1 | 3.2 | partial |
| `basic-auth-url` | Credentials embedded in a URL | high | 0 | — | partial |
| `generic-assignment` | High-entropy value assigned to a credential-ish key | medium | 1 | 3.4 | partial |

Severities are a claim about what happens if the value is real, not about how
confident the match is. That confidence lives in the pattern: an `AKIA`-prefixed
20-character string is an AWS key or nothing, while a 20-character high-entropy
assignment is a guess.

## What each shape is anchored on

- **AWS**: one of the prefixes `AKIA`, `ASIA`, `AGPA`, `AIDA`, `AROA`, then
  exactly 16 uppercase letters or digits, word-bounded.
- **Private key**: a `-----BEGIN … PRIVATE KEY-----` header. The block's body is
  not parsed; the header alone is the finding, and the preview shows four
  characters of the header line.
- **GitHub**: `ghp_`, `gho_`, `ghu_`, `ghs_` or `ghr_` then 36–255 characters.
- **Slack**: `xoxb-`, `xoxa-`, `xoxp-`, `xoxr-` or `xoxs-` then 10–250.
- **Stripe**: `sk_live_` then 16–99 characters. Test keys (`sk_test_`) are not
  matched on purpose — they are not a finding.
- **Google**: `AIza` then 35 characters. Severity is high rather than critical
  because a key is often restricted to a referrer or API.
- **SendGrid**: `SG.` + 16–32 + `.` + 16–64.
- **npm**: `npm_` then exactly 36.
- **DigitalOcean**: `dop_v1_` then 64 hex characters.
- **JWT**: three base64url segments, the first starting `eyJ` (the base64 of `{"`).
- **Database URL**: `postgres`, `postgresql`, `mysql`, `mongodb`, `mongodb+srv`,
  `redis` or `amqp` with `user:password@`. The password is the capture group and
  is masked entirely.
- **Bearer**: the literal `Bearer ` then a token of 20+ characters, gated at
  3.2 bits per character so `Bearer null` and `Bearer ${TOKEN}` do not fire.
- **URL credentials**: any scheme, then `user:password@`. Kept at high rather
  than critical because the same pattern catches a documentation example and a
  live credential, and the scope of the URL is unknown.
- **Generic assignment**: a keyword from the keyword file, `:` or `=`, then a
  quoted value of 16–128 characters with an entropy floor of 3.4.

## What is not here

No entropy-only sweep of every long string, no "looks like a password" rule and
no dictionary of common passwords. Those fire on hashes, UUIDs and minified
identifiers, and a scanner that reports everything is read by nobody. Add them
per engagement through a rules file instead.
