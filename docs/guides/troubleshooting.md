# Symptom, cause, fix

## Exit codes

| symptom | cause | fix |
|---|---|---|
| exit 2, `no such path` | none of the given paths exist | check the path; one bad path among good ones is ignored, so a typo as the only path is the common case |
| exit 2, `cannot read scope file` | missing file, or a permission problem | pass the right path; a scope file is an allow-list, so an empty path is not "open" |
| exit 2, `not valid JSON` | a rules file or snapshot is malformed | the message names the file; validate it with `python -m json.tool` |
| exit 2, `unsupported snapshot version` | the snapshot is from another format version | regenerate it with `extract --save` |
| exit 1 from `headers` with no `--fail-under` | a high or critical check failed | by design; parse `--json` if you want a different policy |
| exit 1 from `hashid` | no shape matched | check for 8 or 16 hex characters: those tables are not consulted (known gap) |
| exit 2, `nothing to decode` | the value was empty or whitespace | pass a value, or `-` with stdin content |
| exit 2, `not a JWT` | wrong number of dot-separated parts, or a part is not base64 JSON | confirm you passed the token, not the header alone |

## Empty or short results

**`no endpoints found in 4 file(s)`**

The four files were read and produced nothing. In order of likelihood:

1. No `--base`, and the artifact contains only relative routes.
2. Every URL is a static asset (images, fonts, CSS, `.map`).
3. The files are over 8 MiB and were skipped — then the file count would be
   lower than what you copied in, so check the `from N file(s)` number.
4. The URLs are scheme-relative (`//host/x`) or use a non-http scheme.

**A host I expected is missing, and `out of scope` is 0**

It never became an endpoint. Quoted relative routes without `--base`, unquoted
paths in logs, and `//host` forms are all invisible to the extractor.

**`out of scope` is higher than expected**

The artifact links to hosts outside the file. Compare the count with the table
you expected; a CDN, a status page or an SSO host is the usual cause. The count is
a property of the artifact, not an error.

**`perms` prints nothing after `--scope`**

Scope filtering runs before `--limit`, and it is silent. The candidate list was
generated and then reduced to nothing by a scope that does not cover the domain.

## Secrets

**A real-looking credential is not reported**

Work through the suppression layers:

- Is the value a placeholder? Substring checks include `example`, `sample`,
  `dummy`, `fake`, `insert`, `<` and `{{`.
- Is it shorter than 8 characters, or made of one or two distinct characters?
- Does it sit beside a keyword from `data/keywords.json`? The generic rule only
  fires on those keys.
- Is it a provider shape outside the fourteen built-ins? Check with
  `scry rules`.
- Is an entropy floor blocking it? `bearer-token` needs 3.2 bits per character,
  `generic-assignment` 3.4.

If it is engagement-specific, write a rule rather than lowering a floor — and
remember that `--min-entropy` cannot lower one.

**A custom rule never matches**

- `group` defaults to `0`; a pattern with a capture group and no `group: 1`
  reports the whole match, which is usually fine but changes the preview.
- The pattern is compiled without flags: `acme_[A-Z]` will not match lowercase
  without `(?i)`.
- The custom rule is prepended, so it is tried first — if it still does not
  match, the pattern is wrong, not the order.

## Headers

**`no HTTP status line found in input`**

The file is a body without headers. Capture with `curl -i`, or export the
response rather than the preview.

**A check I expected is absent**

CORS emits no check when `Access-Control-Allow-Origin` is missing. Cookie checks
emit nothing when there is no `Set-Cookie`. `version-banner` emits a row only
when a noisy value is present.

**The table shows `…` mid-URL**

The table is capped at 100 characters and shrinks the widest column. Use
`--json` for the full value.

## Decoding

**`no known encoding layer was removed`**

The value is not URL-, base64- or hex-encoded in a way that produces printable
text. Hex shorter than six characters is below the three-byte minimum. This is
exit 0, not an error.

**The decoded text is gibberish**

The printable gate is 95%, so a mostly-printable binary can pass. Check the
`steps` output to see which layer was applied and in what order.

## Files

**A file was skipped**

It is over 8 MiB, has a NUL byte in its first 4 KiB, or — when walking a
directory — has a suffix outside the allow-list. Name it explicitly to bypass the
suffix rule; the size and binary rules still apply.

**`.git`, `.venv` and hidden folders were ignored**

Dot-directories are never descended. That is deliberate; pass the folder by name
if you need it.

## When the message is not enough

```sh
scry <command> --json > out.json
echo $?
```

The JSON usually contains the count that explains the table, and the exit code
tells you whether you are looking at a finding (1) or a broken input (2).
