# What `scry` will read

`files.TEXT_SUFFIXES` is the allow-list used when walking a directory. A file
named explicitly bypasses the suffix check but not the size or binary checks.

## Suffixes (31)

| group | suffixes |
|---|---|
| markup and text | `.htm` `.html` `.md` `.txt` `.xml` `.csv` `.svg` |
| data and config | `.json` `.ndjson` `.yaml` `.yml` `.toml` `.ini` `.conf` `.properties` `.env` |
| web and script | `.js` `.mjs` `.jsx` `.ts` `.tsx` `.css` `.php` `.rb` `.py` `.sh` |
| captured traffic | `.har` `.response` `.log` `.pem` |
| query and schema | `.sql` |

The list is a compromise. It covers what recon artifacts actually are, and it
excludes what they are not: no `.zip`, `.pdf`, `.png`, `.exe`, `.sqlite`, no
extensionless files in a walk.

## Limits

| limit | value | applies to |
|---|---|---|
| size cap | 8 MiB (`DEFAULT_MAX_BYTES`) | every file, named or walked |
| binary sniff | 4096 bytes, NUL means binary | every file |
| relative-route length | 300 characters | the regex, not the file |

A file over the cap is skipped, not truncated: half a bundle produces an
inventory that is worse than no inventory, because it looks complete.

## Consequences

- **A `.js` bundle is read; its `.map` source map is not** (`.map` is not in the
  list, and it is also excluded as a static asset by `extract`). Rename it or name
  it explicitly if you need it.
- **A HAR export is read as text.** Its URLs are found by the absolute-URL
  pattern; its JSON structure is not specifically parsed, so a URL split across
  JSON escapes may not be found.
- **A `.sqlite` file is skipped silently**, even though it may hold the most
  interesting data. `scry` is a text reader by design.
- **An extensionless file in a directory is skipped**; pass it by name.
- **A file with a NUL byte in the first 4 KiB is skipped** even if it has a
  `.txt` suffix. This catches mislabelled binaries.

## Changing the list

`iter_files(paths, suffixes=...)` accepts a different list, so an embedding
application can widen it. The CLI does not expose a flag. Adding a suffix is a
one-line change to `files.py` plus a test; adding one that is really binary is a
bug, because every analysis module assumes text.

## Related

- [../notes/02-file-discovery.md](../notes/02-file-discovery.md) — the walk order
  and the silent-skip behaviour
- [../notes/03-url-extraction.md](../notes/03-url-extraction.md) — how the text
  becomes endpoints
