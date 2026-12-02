import unittest

import _path  # noqa: F401

from scry.endpoints import (
    Endpoint,
    extract_endpoints,
    find_absolute_urls,
    find_relative_paths,
    is_static,
    iter_endpoints,
    normalize_url,
    resolve,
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


class NormalizeTests(unittest.TestCase):
    def test_lowercases_scheme_and_host_only(self):
        self.assertEqual(
            normalize_url("HTTPS://API.Example.COM/V1/Case"),
            "https://api.example.com/V1/Case",
        )

    def test_drops_scheme_default_port(self):
        self.assertEqual(
            normalize_url("https://e.com:443/a"), normalize_url("https://e.com/a")
        )
        self.assertEqual(normalize_url("http://e.com:8080/a"), "http://e.com:8080/a")

    def test_sorts_query_and_drops_fragment(self):
        self.assertEqual(
            normalize_url("https://e.com/a?z=1&a=2#frag"), "https://e.com/a?a=2&z=1"
        )

    def test_empty_path_becomes_root(self):
        self.assertEqual(normalize_url("https://e.com"), "https://e.com/")

    def test_tracking_params_removed_but_kept_on_request(self):
        url = "https://e.com/a?id=7&utm_source=news&fbclid=abc"
        self.assertEqual(normalize_url(url), "https://e.com/a?id=7")
        self.assertIn("utm_source", normalize_url(url, drop_tracking=False))


class StaticAssetTests(unittest.TestCase):
    def test_static_extensions(self):
        self.assertTrue(is_static("https://e.com/logo.PNG?x=1"))
        self.assertTrue(is_static("https://e.com/app.js.map"))
        self.assertFalse(is_static("https://e.com/api/v1/logo"))

    def test_static_assets_are_skipped_by_default(self):
        text = "https://e.com/a.png https://e.com/api/x"
        self.assertEqual(
            [ep.url for ep in extract_endpoints(text)], ["https://e.com/api/x"]
        )
        self.assertEqual(len(extract_endpoints(text, skip_static=False)), 2)


class ResolveTests(unittest.TestCase):
    def test_relative_route_against_base(self):
        self.assertEqual(resolve("/api/v2/x", "https://e.com/app/"), "https://e.com/api/v2/x")
        self.assertEqual(resolve("./y", "https://e.com/app/"), "https://e.com/app/y")

    def test_base_is_required_to_collect_relative_routes(self):
        text = "fetch('/api/v2/orders')"
        self.assertEqual(extract_endpoints(text), [])
        got = extract_endpoints(text, base="https://app.example.com/")
        self.assertEqual([ep.url for ep in got], ["https://app.example.com/api/v2/orders"])

    def test_relative_routes_keep_params(self):
        got = extract_endpoints("'/search?q=1&page=2'", base="https://e.com/")
        self.assertEqual(got[0].params, ("page", "q"))


class IterEndpointTests(unittest.TestCase):
    def test_first_occurrence_wins_across_sources(self):
        result = iter_endpoints(
            [
                ("a.js", "https://e.com/x https://e.com/y"),
                ("b.html", "https://e.com/x https://e.com/z"),
            ]
        )
        self.assertEqual([ep.url for ep in result], ["https://e.com/x", "https://e.com/y", "https://e.com/z"])

    def test_tracking_variants_collapse_to_one_endpoint(self):
        result = iter_endpoints(
            [
                ("mail.html", "https://e.com/p?id=1&utm_source=one"),
                ("ad.html", "https://e.com/p?utm_source=two&id=1"),
            ]
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].params, ("id",))


if __name__ == "__main__":
    unittest.main()
