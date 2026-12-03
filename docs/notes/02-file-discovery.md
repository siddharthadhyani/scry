# What counts as an artifact

Saved recon output is a junk drawer. `files.py` is the filter between that
drawer and every analysis module, and it errs towards reading text and skipping
everything else without complaining.

## The three checks

1. **Suffix.** A directory walk keeps only files whose lowercase suffix is in
   `TEXT_SUFFIXES`. The list is in
   [../reference/file-types.md](../reference/file-types.md).
2. **Size.** `DEFAULT_MAX_BYTES` is 8 MiB. A file larger than that is skipped,
   not truncated, because half a minified bundle is a misleading inventory.
3. **Binary sniff.** The first 4096 bytes are checked for a NUL byte. A NUL
   byte means "not text", and the file is dropped.

A path you name explicitly is treated differently: it is yielded whatever its
extension, because naming a file is a statement of intent. It still has to pass
the size check and the NUL sniff, so `scry extract ./dump.bin` does not read a
binary.

## Two failure modes that are deliberately silent

- An unreadable file (`OSError` on open or stat) is skipped. One bad file should
  not abort a run over a directory of good ones.
- Undecodable bytes are replaced rather than raised: `read_text` decodes UTF-8
  with `errors="replace"`. A single broken byte in a captured response should
  not hide the rest of the file from a regex scan.

Silence is a trade. The summary line reports how many files were read
(`N endpoint(s) from 4 file(s)`), so a corpus smaller than what you copied in is
visible even though the individual skips are not. If that number surprises you,
the cause is nearly always size, then suffix.

## Walk order

```python
for root, dirs, names in os.walk(p):
    dirs[:] = sorted(d for d in dirs if not d.startswith("."))
```

- Dot-directories (`.git`, `.venv`) are never descended.
- Directories and file names are sorted, so the corpus order is stable.
- Symlinked directories are not followed (`os.walk` default); a symlinked file
  reached inside a real directory is read normally.

## What this module does not do

It does not parse. It has no idea whether a `.json` file is valid JSON or a
`.response` file contains a status line. Deciding that belongs to
`endpoints`, `headers` and the rest — and each of them treats unparseable input
as "nothing found" rather than as an error, with the one exception of
`headers`, where a missing status line is an exit-2 input error.

## Sizing a run

Because the corpus is held in memory, the practical ceiling is the sum of the
files rather than the largest one. A directory of 200 saved responses at a few
hundred KiB each is trivial; a directory of 8 MiB HAR exports is 200 buckets of
memory. Point `scry` at the folder you need, not at the whole engagement drive,
and let `extract --save` accumulate across runs instead.
