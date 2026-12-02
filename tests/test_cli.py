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


if __name__ == "__main__":
    unittest.main()
