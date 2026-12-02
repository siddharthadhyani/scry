import unittest

import _path  # noqa: F401

from scry.endpoints import (
    Endpoint,
    extract_endpoints,
    find_absolute_urls,
    find_relative_paths,
    iter_endpoints,
)


class AbsoluteUrlTests(unittest.TestCase):
    def test_finds_urls_inside_prose_and_markup(self):
        text = """
        fetch("https://api.example.com/v1/users?page=2&sort=name");
        <img src='http://cdn.example.com/a.png'>
        plain https://example.com/x.
        """
        self.assertEqual(
            find_absolute_urls(text),
            [
                "https://api.example.com/v1/users?page=2&sort=name",
                "http://cdn.example.com/a.png",
                "https://example.com/x.",
            ],
        )

    def test_stops_at_closing_quote_and_angle_bracket(self):
        self.assertEqual(
            find_absolute_urls('<a href="https://a.example.com/x">x</a>'),
            ["https://a.example.com/x"],
        )


class RelativePathTests(unittest.TestCase):
    def test_finds_quoted_js_routes(self):
        text = """var a = "/api/v2/orders"; b = './assets/x.json'; c = "../up" """
        self.assertEqual(
            find_relative_paths(text), ["/api/v2/orders", "./assets/x.json", "../up"]
        )

    def test_ignores_unquoted_paths(self):
        self.assertEqual(find_relative_paths("path /api/v1/x here"), [])


class ExtractEndpointTests(unittest.TestCase):
    def test_params_are_sorted_and_deduped(self):
        (ep,) = extract_endpoints("https://example.com/p?b=1&a=2&b=3")
        self.assertEqual(ep.params, ("a", "b"))
        self.assertEqual(ep.host, "example.com")

    def test_fragment_is_not_a_parameter(self):
        (ep,) = extract_endpoints("https://example.com/p?a=1#frag")
        self.assertEqual(ep.params, ("a",))

    def test_duplicates_are_collapsed(self):
        text = "https://example.com/a https://example.com/a"
        self.assertEqual(len(extract_endpoints(text)), 1)

    def test_to_dict_shape(self):
        ep = Endpoint(url="https://e.com/a?x=1", params=("x",), host="e.com")
        self.assertEqual(
            ep.to_dict(), {"url": "https://e.com/a?x=1", "host": "e.com", "params": ["x"]}
        )


class IterEndpointTests(unittest.TestCase):
    def test_first_occurrence_wins_across_sources(self):
        result = iter_endpoints(
            [
                ("a.js", "https://e.com/x https://e.com/y"),
                ("b.html", "https://e.com/x https://e.com/z"),
            ]
        )
        self.assertEqual([ep.url for ep in result], ["https://e.com/x", "https://e.com/y", "https://e.com/z"])


if __name__ == "__main__":
    unittest.main()
