# Scope files

`scry` will not tell you whether you are allowed to test a host. What it can do
is make sure the host does not end up in your output by accident. A scope file
is a newline-separated list of what the engagement covers; anything that does
not match is dropped from the report and counted.

```sh
scry --scope scope.txt extract saved/
scry extract saved/ --scope scope.txt      # same thing
```

## Syntax

| line | matches |
|---|---|
| `example.com` | that host, exactly |
| `.example.com` | `example.com` and every subdomain |
| `*.example.com` | subdomains only, **not** the apex |
| `10.0.0.0/8` | an IPv4 or IPv6 network |
| `*` | everything |
| `!jump.example.com` | an exclusion |

Blank lines and `#` comments are ignored.

## Order matters

Rules are evaluated top to bottom and **the last match wins**, so a negation
placed after an inclusion removes that host:

```text
.example.com
!jump.example.com
!internal.example.com
```

This mirrors how a bug bounty scope table reads, and it means you can paste the
table into a file without reordering anything.

## What "dropped" means

An out-of-scope host is *counted, not silently discarded*. Every command that
filters reports the count:

```text
14 endpoint(s) from 3 file(s); 2 out of scope, not shown
```

If that number is not zero when you expected it to be, either your scope file is
narrower than the engagement or your artifact contains a link to somewhere
else. Both are worth knowing before the report is written.

## Practical notes

- **Hosts are normalised before matching.** `https://API.Example.COM:8443/x`
  becomes `api.example.com`. A trailing dot, userinfo, a port and a path are all
  removed first, so a rule written for the bare host still matches a full URL.
- **IP addresses in URLs** are matched against network rules. `10.1.2.3:8080`
  normalises to `10.1.2.3` and matches `10.0.0.0/8`.
- **No scope file means open scope.** That is a deliberate default for local
  work, and a bad one for client work. If you are on an engagement, pass the
  file, and keep it in the engagement folder.
- **A scope file is not a permission slip.** It records a decision you already
  made with the asset owner; it does not make one for you.
