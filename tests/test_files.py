import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401

from scry.files import iter_files, load_corpus, looks_textual, read_text


class FileWalkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "a.js").write_text("fetch('/api/x')")
        (self.root / "b.png").write_bytes(b"\x89PNG\r\n")
        (self.root / "notes.log").write_text("hello")
        sub = self.root / ".hidden"
        sub.mkdir()
        (sub / "c.json").write_text("{}")

    def tearDown(self):
        self.tmp.cleanup()

    def names(self, paths, **kwargs):
        return [p.name for p in iter_files(paths, **kwargs)]

    def test_directory_walk_uses_known_suffixes_and_sorted_order(self):
        self.assertEqual(self.names([self.root]), ["a.js", "notes.log"])

    def test_hidden_directories_are_skipped(self):
        self.assertNotIn("c.json", self.names([self.root]))

    def test_explicitly_named_file_with_odd_suffix_is_read(self):
        odd = self.root / "export.weird"
        odd.write_text("data")
        self.assertIn("export.weird", self.names([odd]))
        self.assertNotIn("export.weird", self.names([self.root]))

    def test_size_cap_excludes_large_files(self):
        big = self.root / "big.log"
        big.write_text("x" * 5000)
        names = self.names([self.root], max_bytes=1000)
        self.assertNotIn("big.log", names)
        self.assertIn("a.js", names)

    def test_missing_path_is_ignored(self):
        self.assertEqual(self.names([self.root / "nope"]), [])


class ReadTextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_utf8(self):
        p = self.root / "café.log"
        p.write_text("café", encoding="utf-8")
        self.assertEqual(read_text(p), "café")

    def test_binary_returns_none(self):
        p = self.root / "x.bin"
        p.write_bytes(b"\x00\x01\x02")
        self.assertIsNone(read_text(p))
        self.assertFalse(looks_textual(p))

    def test_invalid_utf8_is_replaced_not_raised(self):
        p = self.root / "bad.log"
        p.write_bytes(b"ok \xff\xfe done")
        text = read_text(p)
        self.assertIn("done", text)

    def test_load_corpus_pairs_paths_with_text(self):
        (self.root / "a.txt").write_text("alpha")
        corpus = load_corpus([self.root])
        self.assertEqual(len(corpus), 1)
        name, text = corpus[0]
        self.assertTrue(name.endswith("a.txt"))
        self.assertEqual(text, "alpha")


if __name__ == "__main__":
    unittest.main()
