import json
import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401

from scry.endpoints import Endpoint
from scry.snapshot import (
    Diff,
    Snapshot,
    diff,
    load_snapshot,
    save_snapshot,
)


def snap(target, urls, created="2026-01-01T00:00:00Z"):
    endpoints = [Endpoint(url=u, params=(), host="example.com") for u in urls]
    return Snapshot.from_endpoints(endpoints, target=target, created=created)


class SnapshotTests(unittest.TestCase):
    def test_from_endpoints_normalises_and_records_params(self):
        ep = Endpoint(url="https://EXAMPLE.com/a?z=1&a=2", params=("a", "z"), host="example.com")
        s = Snapshot.from_endpoints([ep], target="example.com")
        self.assertEqual(s.endpoints, ["https://example.com/a?a=2&z=1"])
        self.assertEqual(s.params["https://example.com/a?a=2&z=1"], ["a", "z"])
        self.assertEqual(s.param_names, {"a", "z"})

    def test_duplicate_urls_are_kept_once(self):
        s = snap("example.com", ["https://example.com/a", "https://example.com/a"])
        self.assertEqual(len(s.endpoints), 1)

    def test_round_trip_through_dict(self):
        s = snap("example.com", ["https://example.com/a"])
        again = Snapshot.from_dict(s.to_dict())
        self.assertEqual(again.endpoints, s.endpoints)
        self.assertEqual(again.target, "example.com")

    def test_bad_version_is_rejected(self):
        with self.assertRaises(ValueError):
            Snapshot.from_dict({"version": 99, "endpoints": []})

    def test_endpoints_must_be_a_list(self):
        with self.assertRaises(ValueError):
            Snapshot.from_dict({"version": 1, "endpoints": "nope"})

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "snap.json"
            save_snapshot(snap("example.com", ["https://example.com/a"]), path)
            loaded = load_snapshot(path)
            self.assertEqual(loaded.endpoints, ["https://example.com/a"])
            self.assertEqual(json.loads(path.read_text())["count"], 1)

    def test_invalid_json_is_a_value_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{not json")
            with self.assertRaises(ValueError):
                load_snapshot(path)


class DiffTests(unittest.TestCase):
    def test_added_removed_and_unchanged(self):
        before = snap("example.com", ["https://e.com/a", "https://e.com/b"])
        after = snap("example.com", ["https://e.com/b", "https://e.com/c"], "2026-02-01T00:00:00Z")
        d = diff(before, after)
        self.assertEqual(d.added, ["https://e.com/c"])
        self.assertEqual(d.removed, ["https://e.com/a"])
        self.assertEqual(d.unchanged, 1)
        self.assertEqual(d.before, "2026-01-01T00:00:00Z")
        self.assertEqual(d.after, "2026-02-01T00:00:00Z")

    def test_tracking_param_difference_is_not_a_change(self):
        before = snap("e.com", ["https://e.com/a?id=1"])
        after = snap("e.com", ["https://e.com/a?id=1&utm_source=x"])
        d = diff(before, after)
        self.assertEqual(d.added, [])
        self.assertEqual(d.removed, [])

    def test_new_parameter_names_are_reported(self):
        before = Snapshot.from_endpoints(
            [Endpoint("https://e.com/a?x=1", ("x",), "e.com")], target="e.com"
        )
        after = Snapshot.from_endpoints(
            [Endpoint("https://e.com/a?x=1&debug=1", ("debug", "x"), "e.com")], target="e.com"
        )
        d = diff(before, after)
        self.assertEqual(d.new_params, ["debug"])
        self.assertEqual(d.gone_params, [])

    def test_churn_is_share_of_new_surface(self):
        before = snap("e.com", ["https://e.com/a"])
        after = snap("e.com", ["https://e.com/a", "https://e.com/b", "https://e.com/c"])
        self.assertEqual(diff(before, after).churn, 0.667)

    def test_empty_diff(self):
        before = snap("e.com", ["https://e.com/a"])
        d = diff(before, snap("e.com", ["https://e.com/a"]))
        self.assertTrue(d.is_empty())
        self.assertEqual(d.churn, 0.0)

    def test_diff_dict_shape(self):
        d = diff(snap("e.com", []), snap("e.com", ["https://e.com/a"]))
        self.assertEqual(
            set(d.to_dict()),
            {
                "target",
                "before",
                "after",
                "added",
                "removed",
                "unchanged",
                "new_params",
                "gone_params",
                "churn",
            },
        )


if __name__ == "__main__":
    unittest.main()
