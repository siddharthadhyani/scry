"""Command line interface.

Every subcommand returns an exit code: ``0`` clean, ``1`` something worth
failing a pipeline over, ``2`` bad input. That is what makes ``scry`` usable in
CI — a secret-scan step that always exits 0 is decoration.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .endpoints import Endpoint, extract_endpoints
from .codec import DecodeError, decode_chain, is_jwt, jwt_decode
from .files import load_corpus, read_text
from .hashid import identify
from .perms import load_wordlist, permute, validate_domain
from .headers import audit_response, parse_raw_response
from .report import kv_block, table, to_json, to_markdown_table
from .scope import Scope
from .secrets import BUILTIN_RULES, Finding, load_rules, scan_corpus
from .snapshot import Snapshot, diff as diff_snapshots, load_snapshot, save_snapshot

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2

PROG = "scry"


class CliError(Exception):
    """A user-facing failure that should exit 2 with a one-line message."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Offline recon and triage for authorized security testing.",
        epilog="No network requests are made. See docs/scope.md for scope files.",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="emit machine-readable JSON instead of a table",
    )
    parser.add_argument(
        "--scope",
        metavar="FILE",
        help="scope file; hosts outside it are dropped and counted",
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    def flags(target: argparse.ArgumentParser) -> argparse.ArgumentParser:
        """Repeat the global flags after the subcommand.

        ``scry extract dir --json`` is how people actually type it. SUPPRESS
        keeps the subparser from overwriting a value given before the command.
        """
        target.add_argument(
            "--json",
            action="store_true",
            dest="as_json",
            default=argparse.SUPPRESS,
            help=argparse.SUPPRESS,
        )
        target.add_argument(
            "--scope",
            metavar="FILE",
            default=argparse.SUPPRESS,
            help=argparse.SUPPRESS,
        )
        return target

    p_info = flags(sub.add_parser("info", help="show version and available commands"))
    p_info.set_defaults(func=cmd_info)

    p_extract = flags(sub.add_parser("extract", help="find endpoints and parameters in files"))
    p_extract.add_argument("paths", nargs="+", metavar="PATH", help="files or directories")
    p_extract.add_argument("--base", metavar="URL", help="resolve relative routes against this URL")
    p_extract.add_argument("--save", metavar="FILE", help="write a snapshot for later diffing")
    p_extract.add_argument("--target", metavar="NAME", help="label for the snapshot")
    p_extract.set_defaults(func=cmd_extract)

    p_secrets = flags(
        sub.add_parser("secrets", help="find credential-shaped strings, redacted")
    )
    p_secrets.add_argument("paths", nargs="+", metavar="PATH", help="files or directories")
    p_secrets.add_argument(
        "--min-entropy",
        type=float,
        default=None,
        metavar="BITS",
        help="override every rule's entropy floor (values are bits per character)",
    )
    p_secrets.add_argument(
        "--fail-on",
        choices=("never", "low", "medium", "high", "critical"),
        default="high",
        help="exit 1 when a finding at or above this severity is present (default: high)",
    )
    p_secrets.add_argument("--markdown", action="store_true", help="emit a Markdown table")
    p_secrets.add_argument(
        "--rules", metavar="FILE", help="extra detection rules as JSON (checked before built-ins)"
    )
    p_secrets.set_defaults(func=cmd_secrets)

    p_rules = flags(sub.add_parser("rules", help="list the built-in detection rules"))
    p_rules.set_defaults(func=cmd_rules)

    p_headers = flags(
        sub.add_parser("headers", help="audit the security headers of a captured response")
    )
    p_headers.add_argument("path", metavar="FILE", help="saved raw HTTP response")
    p_headers.add_argument("--markdown", action="store_true", help="emit a Markdown table")
    p_headers.add_argument(
        "--fail-under",
        type=int,
        default=None,
        metavar="SCORE",
        help="exit 1 when the score is below this number (0-100)",
    )
    p_headers.set_defaults(func=cmd_headers)

    p_perms = flags(
        sub.add_parser("perms", help="generate subdomain candidates for a domain")
    )
    p_perms.add_argument("domain", metavar="DOMAIN", help="bare domain, e.g. example.com")
    p_perms.add_argument("--words", metavar="FILE", help="one word per line; # comments allowed")
    p_perms.add_argument(
        "--numbers", type=int, default=0, metavar="N", help="also emit word1..wordN variants"
    )
    p_perms.add_argument("--limit", type=int, default=0, metavar="N", help="cap the output")
    p_perms.set_defaults(func=cmd_perms)

    p_decode = flags(
        sub.add_parser("decode", help="peel encoding layers, or decode a JWT")
    )
    p_decode.add_argument("value", metavar="VALUE", help="value to decode, or - for stdin")
    p_decode.add_argument("--jwt", action="store_true", help="treat the value as a JWT")
    p_decode.set_defaults(func=cmd_decode)

    p_hashid = flags(sub.add_parser("hashid", help="identify a hash by shape and prefix"))
    p_hashid.add_argument("value", metavar="HASH")
    p_hashid.set_defaults(func=cmd_hashid)

    p_snap = flags(sub.add_parser("snapshot", help="inspect and compare endpoint snapshots"))
    snap_sub = p_snap.add_subparsers(dest="snapshot_command", metavar="SUBCOMMAND")
    p_diff = flags(snap_sub.add_parser("diff", help="compare two snapshots"))
    p_diff.add_argument("before", metavar="BEFORE")
    p_diff.add_argument("after", metavar="AFTER")
    p_diff.add_argument("--markdown", action="store_true", help="emit Markdown lists")
    p_diff.add_argument(
        "--fail-on-change",
        action="store_true",
        help="exit 1 when the surface changed, for use as a CI gate",
    )
    p_diff.set_defaults(func=cmd_snapshot_diff)

    return parser


def _scope_from_args(args) -> Scope:
    if args.scope:
        try:
            return Scope.from_file(args.scope)
        except ValueError as exc:
            raise CliError(str(exc)) from exc
    return Scope.open_scope()


def _emit(text: str, payload: object, as_json: bool) -> None:
    print(to_json(payload) if as_json else text)


def cmd_info(args) -> int:
    payload = {
        "tool": PROG,
        "version": __version__,
        "network": False,
        "commands": ["extract", "info"],
    }
    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK
    print(
        kv_block(
            [
                ("tool", PROG),
                ("version", __version__),
                ("network", "none — offline only"),
                ("commands", ", ".join(payload["commands"])),
            ]
        )
    )
    return EXIT_OK


def cmd_extract(args) -> int:
    if not Path(args.paths[0]).exists() and not any(Path(p).exists() for p in args.paths):
        print(f"{PROG}: error: no such path: {args.paths[0]}", file=sys.stderr)
        return EXIT_ERROR

    scope = _scope_from_args(args)
    corpus = load_corpus(args.paths)

    found: List[Endpoint] = []
    seen: set = set()
    for _path, text in corpus:
        for ep in extract_endpoints(text, base=args.base):
            if ep.url in seen:
                continue
            seen.add(ep.url)
            found.append(ep)

    kept = [ep for ep in found if scope.allows(ep.host)]
    dropped = len(found) - len(kept)

    payload = {
        "files_read": len(corpus),
        "endpoints": [ep.to_dict() for ep in kept],
        "count": len(kept),
        "out_of_scope": dropped,
        "scope": scope.source,
    }

    if args.save:
        snapshot = Snapshot.from_endpoints(
            kept, target=args.target or (args.base or "unspecified")
        )
        path = save_snapshot(snapshot, args.save)
        payload["snapshot"] = str(path)

    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK

    if not kept:
        print(f"no endpoints found in {len(corpus)} file(s)")
    else:
        rows = [[ep.host, _path_of(ep.url), ",".join(ep.params) or "-"] for ep in kept]
        print(table(["host", "path", "params"], rows))
    summary = f"{len(kept)} endpoint(s) from {len(corpus)} file(s)"
    if dropped:
        summary += f"; {dropped} out of scope, not shown"
    print(f"\n{summary}")
    if args.save:
        print(f"snapshot: {payload['snapshot']}")
    return EXIT_OK


SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def cmd_secrets(args) -> int:
    rules = list(BUILTIN_RULES)
    if getattr(args, "rules", None):
        try:
            rules = list(load_rules(args.rules))
        except ValueError as exc:
            print(f"{PROG}: error: {exc}", file=sys.stderr)
            return EXIT_ERROR

    corpus = load_corpus(args.paths)
    findings: List[Finding] = scan_corpus(corpus, rules=rules, min_entropy=args.min_entropy)

    threshold = SEVERITY_RANK.get(args.fail_on, 4)
    breaching = [f for f in findings if SEVERITY_RANK[f.severity] >= threshold]

    payload = {
        "files_read": len(corpus),
        "count": len(findings),
        "fail_on": args.fail_on,
        "breaching": len(breaching) if args.fail_on != "never" else 0,
        "findings": [f.to_dict() for f in findings],
    }

    if args.as_json:
        _emit("", payload, True)
    elif args.markdown:
        rows = [[f.severity, f.rule_name, f"{f.path}:{f.line}", f.preview] for f in findings]
        print(to_markdown_table(["severity", "rule", "location", "value"], rows) or "No findings.")
    elif not findings:
        print(f"no findings in {len(corpus)} file(s)")
    else:
        rows = [[f.severity, f.rule_name, f"{f.path}:{f.line}", f.preview] for f in findings]
        print(table(["severity", "rule", "location", "value"], rows))
        print(f"\n{len(findings)} finding(s) in {len(corpus)} file(s); values are redacted")

    if args.fail_on != "never" and breaching:
        if not args.as_json:
            print(
                f"{len(breaching)} finding(s) at or above {args.fail_on}",
                file=sys.stderr,
            )
        return EXIT_FINDINGS
    return EXIT_OK


def cmd_headers(args) -> int:
    path = Path(args.path)
    if not path.is_file():
        print(f"{PROG}: error: no such file: {path}", file=sys.stderr)
        return EXIT_ERROR
    raw = read_text(path)
    if raw is None:
        print(f"{PROG}: error: {path} is not readable text", file=sys.stderr)
        return EXIT_ERROR
    try:
        response = parse_raw_response(raw)
    except ValueError as exc:
        print(f"{PROG}: error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    result = audit_response(response)
    payload = {
        "file": str(path),
        "status": response.status_code,
        **result.to_dict(),
    }

    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK

    counts = result.counts()
    print(
        kv_block(
            [
                ("file", path),
                ("status", response.status_line),
                ("grade", f"{result.grade} ({result.score}/100)"),
                ("checks", f"{counts['pass']} pass, {counts['warn']} warn, {counts['fail']} fail"),
            ]
        )
    )
    rows = [[c.status, c.severity, c.title, c.detail] for c in result.checks]
    print()
    if args.markdown:
        print(to_markdown_table(["status", "severity", "check", "detail"], rows))
    else:
        print(table(["status", "severity", "check", "detail"], rows))

    if args.fail_under is not None and result.score < args.fail_under:
        print(
            f"score {result.score} is below --fail-under {args.fail_under}",
            file=sys.stderr,
        )
        return EXIT_FINDINGS

    failing = result.failing()
    if failing:
        crit = [c for c in failing if c.severity in ("critical", "high")]
        if crit:
            print(
                f"\n{len(crit)} high-severity failure(s): " + ", ".join(c.id for c in crit),
                file=sys.stderr,
            )
            return EXIT_FINDINGS
    return EXIT_OK


def cmd_perms(args) -> int:
    try:
        domain = validate_domain(args.domain)
    except ValueError as exc:
        print(f"{PROG}: error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    words = None
    if args.words:
        try:
            words = load_wordlist(args.words)
        except OSError as exc:
            print(f"{PROG}: error: cannot read wordlist: {exc}", file=sys.stderr)
            return EXIT_ERROR

    hosts = permute(domain, words=words, numbers=max(args.numbers, 0))
    scope = _scope_from_args(args)
    if args.scope:
        hosts = [h for h in hosts if scope.allows(h)]
    if args.limit > 0:
        hosts = hosts[: args.limit]

    payload = {"domain": domain, "count": len(hosts), "hosts": hosts}
    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK
    for host in hosts:
        print(host)
    print(f"\n{len(hosts)} candidate(s) for {domain}; none were resolved", file=sys.stderr)
    return EXIT_OK


def cmd_decode(args) -> int:
    value = sys.stdin.read() if args.value == "-" else args.value
    value = value.strip()
    if not value:
        print(f"{PROG}: error: nothing to decode", file=sys.stderr)
        return EXIT_ERROR

    if args.jwt or is_jwt(value):
        try:
            decoded = jwt_decode(value)
        except DecodeError as exc:
            print(f"{PROG}: error: {exc}", file=sys.stderr)
            return EXIT_ERROR
        if args.as_json:
            _emit("", decoded, True)
            return EXIT_OK
        print(to_json(decoded))
        print("\nsignature not verified: these are the token's claims, not proof of them.", file=sys.stderr)
        return EXIT_OK

    decoded, steps = decode_chain(value)
    payload = {"input": value, "decoded": decoded, "steps": steps}
    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK
    print(decoded)
    if steps:
        print(f"\ndecoded via: {' -> '.join(steps)}", file=sys.stderr)
    else:
        print("\nno known encoding layer was removed", file=sys.stderr)
    return EXIT_OK


def cmd_hashid(args) -> int:
    candidates = identify(args.value)
    payload = {"input": args.value.strip(), "candidates": [c.to_dict() for c in candidates]}

    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK if candidates else EXIT_FINDINGS

    if not candidates:
        print("no known hash shape matched")
        return EXIT_FINDINGS
    rows = [
        [str(i + 1), c.name, f"{c.confidence:.0%}", c.note] for i, c in enumerate(candidates)
    ]
    print(table(["#", "algorithm", "confidence", "note"], rows))
    if len(candidates) > 1:
        print("\nambiguous by design: shape alone cannot separate these; check the source system.")
    return EXIT_OK


def cmd_snapshot_diff(args) -> int:
    try:
        before = load_snapshot(args.before)
        after = load_snapshot(args.after)
    except ValueError as exc:
        print(f"{PROG}: error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    result = diff_snapshots(before, after)
    payload = result.to_dict()

    if args.as_json:
        _emit("", payload, True)
    elif args.markdown:
        print(kv_block([
            ("target", result.target),
            ("before", f"{result.before} ({len(before.endpoints)} endpoints)"),
            ("after", f"{result.after} ({len(after.endpoints)} endpoints)"),
            ("churn", f"{result.churn:.1%}"),
        ]))
        for title, items in (
            ("Added", result.added),
            ("Removed", result.removed),
            ("New parameters", result.new_params),
        ):
            print(f"\n### {title} ({len(items)})\n")
            for item in items:
                print(f"- `{item}`")
    else:
        print(kv_block([
            ("target", result.target),
            ("before", f"{result.before} ({len(before.endpoints)} endpoints)"),
            ("after", f"{result.after} ({len(after.endpoints)} endpoints)"),
            ("unchanged", result.unchanged),
            ("churn", f"{result.churn:.1%}"),
        ]))
        if result.is_empty():
            print("\nno change in surface")
        else:
            for title, items in (("added", result.added), ("removed", result.removed)):
                if items:
                    print(f"\n{title} ({len(items)}):")
                    for item in items:
                        print(f"  + {item}" if title == "added" else f"  - {item}")
            if result.new_params:
                print("\nnew params: " + ", ".join(result.new_params))
            if result.gone_params:
                print("gone params: " + ", ".join(result.gone_params))

    if args.fail_on_change and not result.is_empty():
        return EXIT_FINDINGS
    return EXIT_OK


def cmd_rules(args) -> int:
    payload = {
        "count": len(BUILTIN_RULES),
        "rules": [r.to_dict() for r in BUILTIN_RULES],
    }
    if args.as_json:
        _emit("", payload, True)
        return EXIT_OK
    rows = [
        [r.id, r.name, r.severity, f"{r.entropy_min:.1f}" if r.entropy_min else "-"]
        for r in BUILTIN_RULES
    ]
    print(table(["id", "name", "severity", "entropy floor"], rows))
    print(f"\n{len(BUILTIN_RULES)} built-in rule(s); add your own with --rules FILE", file=sys.stderr)
    return EXIT_OK


def _path_of(url: str) -> str:
    """Path plus query, for the table. The host already has its own column."""
    without_scheme = url.split("://", 1)[-1]
    slash = without_scheme.find("/")
    return without_scheme[slash:] if slash != -1 else "/"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return EXIT_OK
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return EXIT_OK
    try:
        return int(func(args))
    except CliError as exc:
        print(f"{PROG}: error: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
