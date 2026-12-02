import json
import unittest

import _path  # noqa: F401

from scry.report import kv_block, table, to_json, to_markdown_table


class TableTests(unittest.TestCase):
    def test_columns_are_padded_to_header_width(self):
        out = table(["id", "url"], [[1, "/a"]])
        lines = out.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn("id", lines[0])
        self.assertTrue(set(lines[1].replace(" ", "")) <= {"-"})
        self.assertIn("/a", lines[2])

    def test_empty_rows_renders_nothing(self):
        self.assertEqual(table(["a"], []), "")

    def test_long_cells_are_truncated_with_ellipsis(self):
        out = table(["url"], [["/" + "x" * 200]], max_width=40)
        body = out.splitlines()[-1]
        self.assertLessEqual(len(body), 40)
        self.assertIn("…", body)

    def test_short_max_width_still_renders(self):
        out = table(["a", "b"], [["x" * 30, "y" * 30]], max_width=12)
        self.assertEqual(len(out.splitlines()), 3)

    def test_rows_shorter_than_headers(self):
        out = table(["a", "b", "c"], [["1"]])
        self.assertIn("1", out.splitlines()[-1])


class JsonTests(unittest.TestCase):
    def test_keys_are_sorted_for_stable_diffs(self):
        first = to_json({"b": 1, "a": 2})
        second = to_json({"a": 2, "b": 1})
        self.assertEqual(first, second)

    def test_round_trip(self):
        self.assertEqual(json.loads(to_json({"a": [1, 2]})), {"a": [1, 2]})


class KvTests(unittest.TestCase):
    def test_values_align(self):
        out = kv_block([("target", "example.com"), ("endpoints", 3)])
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("target:"))
        self.assertEqual(len(lines), 2)

    def test_empty(self):
        self.assertEqual(kv_block([]), "")


class MarkdownTests(unittest.TestCase):
    def test_pipes_are_escaped(self):
        out = to_markdown_table(["a"], [["x|y"]])
        self.assertIn("x\\|y", out)
        self.assertEqual(len(out.splitlines()), 3)


if __name__ == "__main__":
    unittest.main()
