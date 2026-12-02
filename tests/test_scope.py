import unittest

import _path  # noqa: F401  (adds src/ to sys.path)

from scry.scope import OutOfScope, Scope, host_of, parse_rule


class HostOfTests(unittest.TestCase):
    def test_strips_scheme_userinfo_port_and_path(self):
        self.assertEqual(
            host_of("https://user:pw@API.Example.COM:8443/v1/x?y=1#z"),
            "api.example.com",
        )

    def test_protocol_relative_url(self):
        self.assertEqual(host_of("//cdn.example.com/a.js"), "cdn.example.com")

    def test_bare_host_and_trailing_dot(self):
        self.assertEqual(host_of("  Example.com.  "), "example.com")

    def test_ipv6_literal_with_port(self):
        self.assertEqual(host_of("[2001:db8::1]:443"), "2001:db8::1")

    def test_bare_ipv6_literal_is_not_truncated(self):
        self.assertEqual(host_of("2001:db8::1"), "2001:db8::1")

    def test_empty(self):
        self.assertEqual(host_of(""), "")


class ParseRuleTests(unittest.TestCase):
    def test_comment_and_blank_are_skipped(self):
        self.assertIsNone(parse_rule("# assets"))
        self.assertIsNone(parse_rule("   "))

    def test_kinds(self):
        self.assertEqual(parse_rule("example.com").kind, "exact")
        self.assertEqual(parse_rule(".example.com").kind, "suffix")
        self.assertEqual(parse_rule("*.example.com").kind, "subdomain")
        self.assertEqual(parse_rule("10.0.0.0/8").kind, "network")
        self.assertEqual(parse_rule("*").kind, "any")

    def test_negation_flag(self):
        rule = parse_rule("!internal.example.com")
        self.assertTrue(rule.negated)
        self.assertEqual(rule.value, "internal.example.com")

    def test_rule_without_target_is_an_error(self):
        with self.assertRaises(ValueError):
            parse_rule("!")


class ScopeEvaluationTests(unittest.TestCase):
    def scope(self, *lines):
        return Scope.from_lines(lines)

    def test_suffix_covers_apex_and_children(self):
        s = self.scope(".example.com")
        self.assertTrue(s.allows("example.com"))
        self.assertTrue(s.allows("deep.api.example.com"))
        self.assertFalse(s.allows("example.com.evil.net"))

    def test_subdomain_wildcard_excludes_apex(self):
        s = self.scope("*.example.com")
        self.assertFalse(s.allows("example.com"))
        self.assertTrue(s.allows("api.example.com"))

    def test_exact_rule_is_exact(self):
        s = self.scope("api.example.com")
        self.assertTrue(s.allows("api.example.com"))
        self.assertFalse(s.allows("other.example.com"))

    def test_negation_wins_over_earlier_inclusion(self):
        s = self.scope(".example.com", "!internal.example.com")
        self.assertTrue(s.allows("api.example.com"))
        self.assertFalse(s.allows("internal.example.com"))
        self.assertIn("denied", s.explain("internal.example.com"))

    def test_unscoped_host_is_denied(self):
        s = self.scope(".example.com")
        self.assertFalse(s.allows("evil.net"))
        self.assertIn("no matching scope rule", s.explain("evil.net"))

    def test_network_rule(self):
        s = self.scope("10.0.0.0/8")
        self.assertTrue(s.allows("10.1.2.3"))
        self.assertFalse(s.allows("11.1.2.3"))
        self.assertFalse(s.allows("example.com"))

    def test_partition_preserves_order(self):
        s = self.scope(".example.com")
        allowed, rejected = s.partition(
            ["api.example.com", "evil.net", "www.example.com"]
        )
        self.assertEqual(allowed, ["api.example.com", "www.example.com"])
        self.assertEqual(rejected, ["evil.net"])

    def test_require_raises_outside_scope(self):
        s = self.scope(".example.com")
        self.assertEqual(s.require("https://API.example.com/x"), "api.example.com")
        with self.assertRaises(OutOfScope):
            s.require("evil.net")

    def test_open_scope_allows_everything(self):
        self.assertTrue(Scope.open_scope().allows("anything.example"))


class ScopeLoadingTests(unittest.TestCase):
    def test_from_file_reads_comments_and_rules(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.txt"
            path.write_text("# engagement\n.example.com\n!jump.example.com\n")
            s = Scope.from_file(path)
        self.assertEqual(len(s.rules), 2)
        self.assertEqual(s.source, str(path))
        self.assertFalse(s.allows("jump.example.com"))

    def test_missing_scope_file_is_a_value_error(self):
        with self.assertRaises(ValueError):
            Scope.from_file("/nonexistent/scope.txt")

    def test_to_dict_round_trips_rule_metadata(self):
        data = Scope.from_lines([".example.com", "!x.example.com"]).to_dict()
        self.assertEqual(data["rules"][1]["negated"], True)


if __name__ == "__main__":
    unittest.main()
