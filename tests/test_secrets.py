import unittest

import _path  # noqa: F401

from scry.secrets import (
    BUILTIN_RULES,
    Finding,
    is_placeholder,
    redact,
    scan_corpus,
    scan_text,
    shannon_entropy,
)


class EntropyTests(unittest.TestCase):
    def test_repeated_character_is_zero(self):
        self.assertEqual(shannon_entropy("aaaaaaaa"), 0.0)

    def test_random_string_scores_higher_than_a_word(self):
        self.assertGreater(
            shannon_entropy("a8Fd2kLm9QzX"), shannon_entropy("passwordpassword")
        )

    def test_empty_string(self):
        self.assertEqual(shannon_entropy(""), 0.0)


class RedactionTests(unittest.TestCase):
    def test_long_value_keeps_only_head_and_tail(self):
        out = redact("AKIAIOSFODNN7EXAMPLE")
        self.assertTrue(out.startswith("AKIA"))
        self.assertTrue(out.endswith("MPLE"))
        self.assertNotIn("IOSFODNN7EXA", out)

    def test_short_value_is_fully_masked(self):
        self.assertEqual(redact("abc123"), "…")

    def test_mid_length_value_shows_two_each_side(self):
        self.assertEqual(redact("abcdefgh"), "ab…gh")


class PlaceholderTests(unittest.TestCase):
    def test_documentation_values_are_placeholders(self):
        for value in (
            "your-api-key-here",
            "AKIAIOSFODNN7EXAMPLE",
            "xxxxxxxxxxxxxxxx",
            "<token>",
            "changeme123",
        ):
            self.assertTrue(is_placeholder(value), value)

    def test_real_looking_value_is_not(self):
        self.assertFalse(is_placeholder("a8Fd2kLm9QzX7Rt4Vb6N"))


class RuleMatchTests(unittest.TestCase):
    def scan(self, text):
        return scan_text(text, path="saved/env.txt")

    def test_aws_key_detected_and_redacted(self):
        (f,) = self.scan("AWS_ACCESS_KEY_ID=AKIAZ7Q2LMN4PQRSTUVW")
        self.assertEqual(f.rule_id, "aws-access-key")
        self.assertEqual(f.severity, "critical")
        self.assertNotIn("Z7Q2LMN4PQRSTUVW", f.preview)

    def test_documented_aws_example_is_suppressed(self):
        self.assertEqual(self.scan("AKIAIOSFODNN7EXAMPLE"), [])

    def test_private_key_header(self):
        (f,) = self.scan("-----BEGIN RSA PRIVATE KEY-----\nMIIEow")
        self.assertEqual(f.rule_id, "private-key")

    def test_github_token(self):
        token = "ghp_" + "a1B2c3D4" * 5
        (f,) = self.scan(f"GITHUB_TOKEN={token}")
        self.assertEqual(f.rule_id, "github-token")

    def test_jwt_is_medium_not_critical(self):
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dBjftJeZ4CVPmB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        (f,) = self.scan(f"Authorization: Bearer {jwt}")
        self.assertEqual(f.rule_id, "jwt")
        self.assertEqual(f.severity, "medium")

    def test_credentials_in_url(self):
        (f,) = self.scan("conn = 'https://deploy:hunter2hunter2@ci.example.net/hook'")
        self.assertEqual(f.rule_id, "basic-auth-url")

    def test_password_capture_is_fully_masked(self):
        (f,) = self.scan("postgres://reporter:hunter2hunter2@db.internal/x")
        self.assertEqual(f.rule_id, "db-connection-string")
        self.assertEqual(f.preview, "…")
        self.assertNotIn("hunter", f.preview)

    def test_a_url_claimed_by_the_db_rule_is_not_reported_twice(self):
        findings = self.scan("mysql://svc:p4ssw0rd-value@db.internal/app")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "db-connection-string")

    def test_line_numbers_are_one_based(self):
        text = "line one\nline two\nKEY=AKIAZ7Q2LMN4PQRSTUVW\n"
        (f,) = self.scan(text)
        self.assertEqual(f.line, 3)

    def test_same_secret_twice_reports_once(self):
        text = "AKIAZ7Q2LMN4PQRSTUVW AKIAZ7Q2LMN4PQRSTUVW"
        self.assertEqual(len(self.scan(text)), 1)

    def test_entropy_floor_can_veto_a_match(self):
        token = "AAAAAAAAAAAAAAAAAAAAAAAAAAA"  # bearer-shaped but flat
        self.assertEqual(self.scan(f"Bearer {token}"), [])


class GenericAssignmentTests(unittest.TestCase):
    def test_high_entropy_value_beside_credential_key(self):
        (f,) = scan_text('config.api_key = "a8Fd2kLm9QzX7Rt4Vb6Nc3"')
        self.assertEqual(f.rule_id, "generic-assignment")
        self.assertEqual(f.severity, "medium")

    def test_low_entropy_value_is_not_reported(self):
        self.assertEqual(scan_text('password = "passwordpassword"'), [])

    def test_keyword_must_be_present(self):
        self.assertEqual(scan_text('greeting = "a8Fd2kLm9QzX7Rt4Vb6Nc3"'), [])

    def test_ignore_list_suppresses_type_names(self):
        self.assertEqual(scan_text('token_type = "undefinedundefined"'), [])

    def test_keywords_file_is_loadable(self):
        from scry.secrets import load_keywords

        words = load_keywords()["assignment_keywords"]
        self.assertIn("api_key", words)
        self.assertIn("client_secret", words)


class CustomRuleTests(unittest.TestCase):
    def write(self, payload):
        import json
        import tempfile
        from pathlib import Path

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "rules.json"
        path.write_text(json.dumps(payload))
        return path

    def test_custom_rule_fires_before_builtins(self):
        from scry.secrets import load_rules

        path = self.write(
            {
                "rules": [
                    {
                        "id": "acme-token",
                        "name": "Acme token",
                        "pattern": "(acme_[a-z0-9]{8,})",
                        "severity": "high",
                        "group": 1,
                    }
                ]
            }
        )
        rules = load_rules(path)
        (f,) = scan_text("key=acme_a1b2c3d4", rules=rules)
        self.assertEqual(f.rule_id, "acme-token")
        self.assertEqual(f.severity, "high")

    def test_invalid_regex_is_a_value_error_naming_the_rule(self):
        from scry.secrets import load_rules

        path = self.write({"rules": [{"id": "broken", "pattern": "(unclosed"}]})
        with self.assertRaises(ValueError) as ctx:
            load_rules(path)
        self.assertIn("broken", str(ctx.exception))

    def test_missing_required_fields(self):
        from scry.secrets import load_rules

        path = self.write({"rules": [{"name": "no id or pattern"}]})
        with self.assertRaises(ValueError):
            load_rules(path)

    def test_bad_severity_in_file_is_rejected(self):
        from scry.secrets import load_rules

        path = self.write({"rules": [{"id": "x", "pattern": "x", "severity": "urgent"}]})
        with self.assertRaises(ValueError):
            load_rules(path)

    def test_missing_file(self):
        from scry.secrets import load_rules

        with self.assertRaises(ValueError):
            load_rules("/nonexistent/rules.json")


class CorpusTests(unittest.TestCase):
    def test_findings_sorted_by_path_then_line(self):
        corpus = [
            ("b.txt", "AKIAZ7Q2LMN4PQRSTUVW"),
            ("a.txt", "\n\nAKIAQ3W8RTY6PLMKJHGF"),
        ]
        findings = scan_corpus(corpus)
        self.assertEqual([f.path for f in findings], ["a.txt", "b.txt"])

    def test_reported_severities_are_known(self):
        for rule in BUILTIN_RULES:
            self.assertIn(rule.severity, ("low", "medium", "high", "critical"))

    def test_finding_dict_is_json_safe(self):
        f = Finding("r", "Rule", "low", "p.txt", 1, "ab…yz", 3.14159)
        self.assertEqual(f.to_dict()["entropy"], 3.14)


if __name__ == "__main__":
    unittest.main()
