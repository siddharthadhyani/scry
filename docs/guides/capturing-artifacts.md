# Producing the artifacts

`scry` is only as good as what you hand it. These are the captures that work
well, and the ones that quietly produce empty output.

## A saved response

```sh
curl -isS https://portal.example.com/login > saved/portal-login.response
```

`-i` includes the status line and headers, which `headers` requires. `-sS` keeps
progress out of the file and still shows errors. Without `-i` the file is a body
with no status line, and `scry headers` exits 2 with "no HTTP status line found
in input".

A redirect is worth capturing twice:

```sh
curl -isS https://portal.example.com/        > saved/portal-root.response   # the 302
curl -isSL https://portal.example.com/       > saved/portal-followed.response
```

`-L` follows, so the two files are different findings.

## A page and its bundle

Saving from the browser (View Source, Save Page) gives `.html`; the scripts are
usually separate. Fetch the bundle with the same headers the browser sent when
you are authorised to, and save it as `.js`:

```sh
curl -sS https://portal.example.com/static/app.js > saved/app.js
scry extract saved/ --base https://portal.example.com/
```

The `--base` is what turns `"/api/v1/me"` inside the bundle into a URL. Without
it, the bundle contributes nothing but absolute URLs.

## A HAR export

DevTools and proxy tools export `.har`. It is JSON, and `.har` is on the
allow-list, so the absolute-URL pattern finds every URL in it. Two caveats:

- A URL split by JSON escaping (`https:\/\/…`) will not match the pattern.
- Headers in a HAR are structured data, not raw text, so `headers` cannot audit
  a HAR. Export the single response you care about as raw text instead.

## `robots.txt` and logs

Both are plain text and both are on the allow-list:

```sh
curl -sS https://portal.example.com/robots.txt > saved/robots.txt
```

`robots.txt` yields absolute and relative paths; logs yield whatever the server
wrote, which is often a path without a host. Pass `--base` only if you know the
host the log belongs to.

## Keep the capture honest

- **Do not paste a response into an editor that rewraps lines.** A folded header
  is tolerated, but a rewritten body is not what the server sent.
- **Do not save a compressed body.** A gzip file has NUL bytes in the first
  4 KiB and is skipped as binary. Let curl decompress, or capture the headers
  separately.
- **Keep the original bytes.** `scry` never modifies an artifact; a capture you
  edited is no longer evidence.
- **Name by host, path and time.** `saved/<host>-<path>-<date>.response` reads
  well in a diff and sorts predictably.

## Directory shape that works

```text
engagement/
  scope.txt
  saved/
    portal-login.response
    portal-root.response
    app.js
    robots.txt
  snapshots/
    2026-11-portal.json
```

`scry extract engagement/saved/ --base https://portal.example.com/ --scope engagement/scope.txt`
then reads four files, and `.gitignore` keeps `snapshots/` out of the repository
only if you name them `*.snapshot.json` or put them under `out/`.

## What to capture before you need it

The header posture, the parameter names and the endpoint list all come from the
same files. Capturing once, thoroughly, is what makes the second pass a diff
instead of another day of clicking.
