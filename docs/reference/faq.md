# Questions the design invites

**Does `scry` scan a target?**
No. It reads files. There is no socket, no DNS lookup and no crawler, and a
change that adds one is declined by `CONTRIBUTING.md`.

**Why would I want that?**
Because a finding derived from a saved artifact is reproducible: same file, same
output, forever. A live request can behave differently tomorrow, and a report
that cannot be re-run is harder to defend.

**Can I use it in CI?**
Yes, that is what the exit codes are for. See
[../guides/ci-integration.md](../guides/ci-integration.md).

**Why did `scry headers` exit 1 without `--fail-under`?**
Because a failed high or critical check is treated as a gate on its own. Absent
CSP is a failure at high severity, so the command exits 1. Parse `--json` if you
want a different policy.

**Why is my host missing from the output?**
Three usual causes: it did not match a scope rule (a scope file denies
unmatched hosts), it appears only as a quoted relative route and you did not pass
`--base`, or its URL is a static asset.

**Why is `.map`/`.png`/`.css` not in the inventory?**
Static assets are dropped by extension so that an inventory is routes, not page
weight. `.js` is kept: a bundle is where relative routes live.

**Why did `secrets --scope` not stop an out-of-scope finding?**
Because `--scope` is only enforced by `extract` and `perms`. The artifacts you
pass are the boundary for `secrets`. See
[limitations.md](limitations.md#scope).

**Can I lower the entropy floor with `--min-entropy`?**
No. The effective floor is `max(flag, rule_floor)`, so the flag can only raise it.

**Why is my real credential not reported?**
It may contain a placeholder token (`example`, `sample`, `fake`, `insert`, `<`),
be shorter than 8 characters, be low-entropy for a gated rule, or be a provider
shape that is not in the fourteen built-ins. Add a rule rather than expecting a
guess.

**Why does `extract` show a password in a URL?**
`extract` reports what the artifact said. `secrets` is the command that redacts.
Read the URLs before pasting an inventory into a ticket.

**Why did `hashid` exit 1 on a 32-character string?**
It exits 1 when no shape matched. A 32-hex string matches MD5/NTLM; a
non-hex 32-character string matches nothing. Note that 8- and 16-hex strings
also match nothing — a known gap, see
[hash-shapes.md](hash-shapes.md#known-gap-8-and-16-hex-characters).

**Does `decode --jwt` verify the signature?**
No. It decodes the claims and sets `signature_present`. A `role: admin` claim is
a hint about the application, not proof of a valid token.

**Why did `decode` print my input unchanged?**
No known layer was removed. That is exit 0, with the reason on stderr. If the
value is hex shorter than six characters, it is below the three-byte minimum.

**What is churn?**
The fraction of the current surface that is new: `added ÷ (added + unchanged)`.
It ignores removals, so read the removed list as well.

**Can I compare two different targets?**
Technically yes; the diff will be large and meaningless. Snapshots are per
target for a reason.

**Why does `info` list only two commands?**
Because its command list is hard-coded. It is a documentation bug, recorded in
[limitations.md](limitations.md), not a statement about what is installed.

**Does it store or transmit anything?**
No. Reports are written where you point `--save`; everything else is stdout and
stderr.
