# Contributing

Thanks for looking. Two rules matter more than the rest.

## 1. Nothing here talks to the network

`scry` is an offline tool. A pull request that adds a socket, an HTTP client, a
DNS lookup or a dependency that does any of those will be declined regardless of
how useful the feature is. The whole safety argument of the tool is that it only
reads files.

That also means: no crawling, no resolution, no "just a quick HEAD request to
check". If a feature needs the network to be useful, it belongs in a different
tool.

## 2. Findings are claims, and claims get evidence

- A test for behaviour, not for implementation. Prefer `assertEqual` on output
  over asserting a private method was called.
- A pattern added to `secrets.py` needs a true positive **and** a false-positive
  case in `tests/test_secrets.py`. Patterns that fire on documentation examples
  are the main reason people stop reading scanner output.
- A severity change needs a sentence in the PR explaining what is made worse by
  getting it wrong.

## Getting set up

```sh
git clone https://github.com/siddharthadhyani/scry
cd scry
make test     # unittest, no dependencies
make demo     # every command against examples/
```

Python 3.9+ is the floor and CI tests it, so avoid syntax newer than that.

## Layout

```text
src/scry/        the package; one module per analysis concern
tests/           unittest modules, one per source module plus test_cli.py
examples/        synthetic artifacts used by the demo and the tests
docs/            scope semantics and the architecture map
```

New analysis belongs in a module with its own test module; the CLI handler
should only format and choose an exit code. See `docs/architecture.md`.

## Adding a command

1. Implement the analysis in `src/scry/<thing>.py`, returning plain data.
2. Test it in `tests/test_<thing>.py`.
3. Add `cmd_<thing>` to `cli.py`, register it with `flags(...)` so `--json`
   works after the subcommand, and return `EXIT_OK` / `EXIT_FINDINGS` /
   `EXIT_ERROR`.
4. Cover the handler and its exit codes in `tests/test_cli.py`.
5. Add the command to the table in `README.md` and an entry to `CHANGELOG.md`.

## Commit messages

`type(scope): imperative summary`, then a paragraph on *why* when it is not
obvious from the diff. Types in use: `feat`, `fix`, `docs`, `test`, `build`,
`ci`, `chore`.

## Reporting a security issue

Open an issue that describes the class of problem without a working exploit, or
contact the maintainer directly for anything sensitive. Please do not attach a
real credential in a report — reproduce with a synthetic value.
