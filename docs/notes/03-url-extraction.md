# What the URL patterns actually match

`endpoints.py` runs two regular expressions over each file. Neither validates a
URL; both are shaped by where a URL ends in prose, JavaScript and HTML, which is
a different problem from parsing a request line.

## Absolute URLs

```python
re.compile(r"""\bhttps?://[^\s"'<>(){}\[\],;|\\^`]+""", re.IGNORECASE)
```

The scheme is required and must be `http` or `https`. After that the pattern
takes every character that cannot plausibly end a URL:

| excluded | why |
|---|---|
| whitespace | the URL is a token in text |
| `"` `'` | the URL is a JS or HTML attribute value |
| `<` `>` | the URL is inside a tag |
| `(` `)` `{` `}` `[` `]` | the URL is inside source code |
| `,` `;` `|` | punctuation in prose or a CSS/shell list |
| `\` `^` `` ` `` | shell, regex and template literals |

Consequences worth knowing:

- A trailing full stop in prose (`see https://example.com/a.`) is part of the
  match, because `.` is a legal path character. The path keeps the dot.
- A URL wrapped in parentheses loses its closing bracket but keeps the rest;
  an unbalanced `)` inside a path is cut.
- `mailto:`, `ftp:`, `ws:` and scheme-relative `//host/path` are not matched as
  absolute URLs. A quoted `//host/path` is not a relative route either, so it is
  invisible to `extract`.
- Matching is case-insensitive for the scheme only; `HTTPS://X` is found and then
  normalised (see [05-url-normalisation.md](05-url-normalisation.md)).
- No Unicode and no percent-decoding happen here. A URL with a `%2F` in the path
  keeps it, and `_params_of` reads the encoded text.

## Relative routes

```python
re.compile(r"""["'`]((?:\.{0,2}/)[A-Za-z0-9._~%!$&'()*+,;=:@/?\-]{0,300})["'`]""")
```

This matches a quoted string that starts with `/`, `./` or `../`, up to 300
characters. It is deliberately narrow:

- The quote (single, double or backtick) on **both** sides is required. An
  unquoted route in a stack trace is not collected.
- Because the route body may be empty, a bare quoted `"/"` matches and resolves
  to the base URL's root. That is one row you may not expect.
- The character class includes `?`, `&` and `=`, so a quoted
  `"/api/v1/x?debug=1"` keeps its query and its parameter names.

Relative routes are useless without a host, so they are only collected when
`--base` is supplied — see [04-relative-routes.md](04-relative-routes.md).

## Dedupe is by canonical URL

`extract_endpoints` de-duplicates on the normalised URL, not the raw match. Two
different spellings of the same resource — `?b=2&a=1` and `?a=1&b=2` — collapse
to one row, and the *first* spelling encountered wins the position. `cmd_extract`
then dedupes again across files with the same rule, which is why the same URL in
a page and in a bundle appears once.
