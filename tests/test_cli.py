import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401

from scry import __version__
from scry.cli import main


def run(*argv):
    """Run the CLI, returning ``(exit_code, stdout, stderr)``."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main([str(a) for a in argv])
        except SystemExit as exc:  # --version and argparse errors
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


class TempTree(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path


class InfoTests(TempTree):
    def test_info_prints_version(self):
        code, out, _ = run("info")
        self.assertEqual(code, 0)
        self.assertIn(__version__, out)

    def test_info_json(self):
        code, out, _ = run("--json", "info")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["network"] is False)

    def test_no_command_prints_help_and_succeeds(self):
        code, out, _ = run()
        self.assertEqual(code, 0)
        self.assertIn("usage: scry", out)


class ExtractTests(TempTree):
    def test_extracts_from_a_directory(self):
        self.write(
            "page.html",
            '<a href="https://api.example.com/v1/users?id=7">x</a>'
            "<script src='/app.js'></script>",
        )
        code, out, _ = run("extract", self.root, "--base", "https://example.com/")
        self.assertEqual(code, 0)
        self.assertIn("api.example.com", out)
        self.assertIn("/v1/users?id=7", out)
        self.assertIn("2 endpoint(s)", out)

    def test_json_payload_shape(self):
        self.write("a.html", "https://example.com/x")
        code, out, _ = run("extract", self.root, "--json")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["out_of_scope"], 0)
        self.assertEqual(payload["files_read"], 1)

    def test_scope_file_drops_and_counts_outside_hosts(self):
        self.write("a.html", "https://inside.example.com/x https://outside.test/y")
        scope = self.write("scope.txt", ".example.com\n")
        code, out, _ = run("extract", self.root, "--scope", scope, "--json")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["out_of_scope"], 1)
        self.assertEqual(payload["endpoints"][0]["host"], "inside.example.com")

    def test_save_writes_a_snapshot(self):
        self.write("a.html", "https://example.com/x")
        target = self.root / "snap.json"
        code, out, _ = run(
            "extract", self.root, "--save", target, "--target", "example.com", "--json"
        )
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertTrue(target.exists())
        self.assertEqual(json.loads(target.read_text())["count"], 1)
        self.assertEqual(payload["snapshot"], str(target))

    def test_scope_flag_after_subcommand(self):
        self.write("a.html", "https://outside.test/y")
        scope = self.write("scope.txt", ".example.com\n")
        code, out, _ = run("extract", self.root, "--scope", scope, "--json")
        self.assertEqual(json.loads(out)["count"], 0)

    def test_missing_path_is_an_error(self):
        code, _, err = run("extract", self.root / "does-not-exist")
        self.assertEqual(code, 2)
        self.assertIn("no such path", err)

    def test_empty_directory_reports_no_endpoints(self):
        code, out, _ = run("extract", self.root)
        self.assertEqual(code, 0)
        self.assertIn("no endpoints found", out)

    def test_bad_scope_file_is_an_error(self):
        self.write("a.html", "https://example.com/x")
        code, _, err = run("extract", self.root, "--scope", self.root / "nope.txt")
        self.assertEqual(code, 2)
        self.assertIn("cannot read scope file", err)


class SecretsTests(TempTree):
    def test_high_severity_finding_exits_one(self):
        self.write("env.txt", "KEY=AKIAZ7Q2LMN4PQRSTUVW")
        code, out, err = run("secrets", self.root)
        self.assertEqual(code, 1)
        self.assertIn("AWS access key ID", out)
        self.assertIn("at or above high", err)

    def test_fail_on_never_always_exits_zero(self):
        self.write("env.txt", "KEY=AKIAZ7Q2LMN4PQRSTUVW")
        code, _, _ = run("secrets", self.root, "--fail-on", "never")
        self.assertEqual(code, 0)

    def test_low_severity_findings_do_not_breach_the_default_gate(self):
        self.write("jwt.txt", "token=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMiJ9.abc12345")
        code, _, _ = run("secrets", self.root)
        self.assertEqual(code, 0)

    def test_json_output_never_contains_the_full_secret(self):
        secret = "AKIAZ7Q2LMN4PQRSTUVW"
        self.write("env.txt", f"KEY={secret}")
        _, out, _ = run("secrets", self.root, "--json")
        self.assertNotIn(secret, out)
        self.assertEqual(json.loads(out)["count"], 1)

    def test_clean_directory_exits_zero(self):
        self.write("notes.txt", "nothing to see")
        code, out, _ = run("secrets", self.root)
        self.assertEqual(code, 0)
        self.assertIn("no findings", out)

    def test_custom_rules_file(self):
        rules = self.write(
            "rules.json",
            json.dumps(
                {"rules": [{"id": "acme", "name": "Acme", "pattern": "(acme_[a-z0-9]{8,})", "severity": "critical", "group": 1}]}
            ),
        )
        self.write("a.txt", "k=acme_a1b2c3d4e5")
        code, out, _ = run("secrets", self.root, "--rules", rules)
        self.assertEqual(code, 1)
        self.assertIn("Acme", out)

    def test_broken_rules_file_is_an_error(self):
        rules = self.write("rules.json", "{not json")
        code, _, err = run("secrets", self.root, "--rules", rules)
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_markdown_output(self):
        self.write("env.txt", "KEY=AKIAZ7Q2LMN4PQRSTUVW")
        _, out, _ = run("secrets", self.root, "--markdown")
        self.assertIn("| severity |", out)

    def test_rules_command_lists_builtins(self):
        code, out, _ = run("rules")
        self.assertEqual(code, 0)
        self.assertIn("aws-access-key", out)


class HeadersTests(TempTree):
    GOOD = (
        "HTTP/1.1 200 OK\n"
        "Content-Security-Policy: default-src 'self'; frame-ancestors 'none'\n"
        "Strict-Transport-Security: max-age=31536000; includeSubDomains\n"
        "X-Content-Type-Options: nosniff\n"
        "X-Frame-Options: DENY\n"
        "Referrer-Policy: strict-origin-when-cross-origin\n"
        "Permissions-Policy: camera=()\n"
        "\n"
    )

    def test_clean_response_grades_a_and_exits_zero(self):
        path = self.write("resp.txt", self.GOOD)
        code, out, _ = run("headers", path)
        self.assertEqual(code, 0)
        self.assertIn("A (100/100)", out)

    def test_high_severity_failure_exits_one(self):
        path = self.write("resp.txt", "HTTP/1.1 200 OK\n\n")
        code, out, err = run("headers", path)
        self.assertEqual(code, 1)
        self.assertIn("grade:", out)
        self.assertIn("high-severity failure", err)

    def test_json_output(self):
        path = self.write("resp.txt", self.GOOD)
        _, out, _ = run("headers", path, "--json")
        payload = json.loads(out)
        self.assertEqual(payload["grade"], "A")
        self.assertEqual(payload["status"], 200)

    def test_markdown_output(self):
        path = self.write("resp.txt", "HTTP/1.1 200 OK\n\n")
        _, out, _ = run("headers", path, "--markdown")
        self.assertIn("| status |", out)

    def test_fail_under_gate_catches_a_low_score(self):
        path = self.write("resp.txt", "HTTP/1.1 200 OK\n\n")
        code, _, err = run("headers", path, "--fail-under", 80)
        self.assertEqual(code, 1)
        self.assertIn("below --fail-under", err)

    def test_fail_under_gate_passes_a_clean_response(self):
        path = self.write("resp.txt", self.GOOD)
        code, _, _ = run("headers", path, "--fail-under", 90)
        self.assertEqual(code, 0)

    def test_missing_file_is_an_error(self):
        code, _, err = run("headers", self.root / "nope.txt")
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)

    def test_non_response_text_is_an_error(self):
        path = self.write("notes.txt", "just some notes")
        code, _, err = run("headers", path)
        self.assertEqual(code, 2)
        self.assertIn("no HTTP status line", err)


class PermsTests(TempTree):
    def test_prints_bare_hosts(self):
        code, out, err = run("perms", "example.com", "--limit", 2)
        self.assertEqual(code, 0)
        self.assertEqual(len([l for l in out.splitlines() if l]), 2)
        self.assertIn("none were resolved", err)

    def test_rejects_a_url(self):
        code, _, err = run("perms", "https://example.com")
        self.assertEqual(code, 2)
        self.assertIn("bare domain", err)

    def test_wordlist_and_numbers(self):
        words = self.write("words.txt", "dev\n")
        _, out, _ = run("perms", "example.com", "--words", words, "--numbers", 1)
        self.assertIn("dev1.example.com", out)

    def test_json_output(self):
        _, out, _ = run("perms", "example.com", "--limit", 3, "--json")
        payload = json.loads(out)
        self.assertEqual(payload["count"], 3)
        self.assertEqual(len(payload["hosts"]), 3)

    def test_missing_wordlist_is_an_error(self):
        code, _, _ = run("perms", "example.com", "--words", self.root / "nope.txt")
        self.assertEqual(code, 2)


class DecodeTests(TempTree):
    def test_base64(self):
        code, out, err = run("decode", "aGVsbG8gd29ybGQ=")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "hello world")
        self.assertIn("base64", err)

    def test_json_payload_includes_steps(self):
        _, out, _ = run("decode", "aGVsbG8=", "--json")
        payload = json.loads(out)
        self.assertEqual(payload["decoded"], "hello")
        self.assertEqual(payload["steps"], ["base64"])

    def test_jwt_mode(self):
        code, out, err = run(
            "decode",
            "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.sig",
        )
        self.assertEqual(code, 0)
        self.assertIn("\"sub\"", out)
        self.assertIn("signature not verified", err)

    def test_plain_text_is_returned_unchanged(self):
        code, out, err = run("decode", "plain words")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "plain words")
        self.assertIn("no known encoding", err)

    def test_empty_value_is_an_error(self):
        code, _, _ = run("decode", "   ")
        self.assertEqual(code, 2)


class HashidTests(TempTree):
    def test_known_hash(self):
        code, out, _ = run("hashid", "5f4dcc3b5aa765d61d8327deb882cf99")
        self.assertEqual(code, 0)
        self.assertIn("MD5", out)

    def test_unrecognised_value_exits_one(self):
        code, out, _ = run("hashid", "definitely not a hash")
        self.assertEqual(code, 1)
        self.assertIn("no known hash shape", out)

    def test_json_shape(self):
        _, out, _ = run("hashid", "$2b$12$abcdefghijklmnopqrstuv", "--json")
        payload = json.loads(out)
        self.assertEqual(payload["candidates"][0]["name"], "bcrypt")


class SnapshotTests(TempTree):
    def snapshots(self, before_urls, after_urls):
        self.write("before/a.html", " ".join(before_urls))
        self.write("after/a.html", " ".join(after_urls))
        before = self.root / "before.json"
        after = self.root / "after.json"
        run("extract", self.root / "before", "--save", before, "--target", "example.com")
        run("extract", self.root / "after", "--save", after, "--target", "example.com")
        return before, after

    def test_reports_added_and_removed(self):
        before, after = self.snapshots(
            ["https://example.com/a", "https://example.com/b"],
            ["https://example.com/b", "https://example.com/c"],
        )
        code, out, _ = run("snapshot", "diff", before, after)
        self.assertEqual(code, 0)
        self.assertIn("+ https://example.com/c", out)
        self.assertIn("- https://example.com/a", out)

    def test_fail_on_change_gate(self):
        before, after = self.snapshots(
            ["https://example.com/a"], ["https://example.com/a", "https://example.com/b"]
        )
        code, _, _ = run("snapshot", "diff", before, after, "--fail-on-change")
        self.assertEqual(code, 1)

    def test_no_change_does_not_gate(self):
        before, after = self.snapshots(["https://example.com/a"], ["https://example.com/a"])
        code, out, _ = run("snapshot", "diff", before, after, "--fail-on-change")
        self.assertEqual(code, 0)
        self.assertIn("no change", out)

    def test_missing_snapshot_is_an_error(self):
        code, _, err = run("snapshot", "diff", self.root / "a.json", self.root / "b.json")
        self.assertEqual(code, 2)
        self.assertIn("cannot read snapshot", err)


if __name__ == "__main__":
    unittest.main()
