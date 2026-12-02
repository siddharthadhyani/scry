import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401

from scry.perms import DEFAULT_WORDS, load_wordlist, permute, validate_domain


class ValidateDomainTests(unittest.TestCase):
    def test_lowercases_and_strips_trailing_dot(self):
        self.assertEqual(validate_domain("Example.COM."), "example.com")

    def test_accepts_wildcard_prefix(self):
        self.assertEqual(validate_domain("*.example.com"), "example.com")

    def test_rejects_urls_ports_paths_and_single_labels(self):
        for bad in ("https://example.com", "example.com:8443", "example.com/a", "localhost"):
            with self.assertRaises(ValueError, msg=bad):
                validate_domain(bad)


class PermuteTests(unittest.TestCase):
    def test_parent_domain_first_for_each_word(self):
        hosts = permute("example.com", words=["dev"])
        self.assertEqual(hosts[0], "dev.example.com")
        self.assertIn("dev-example.example.com", hosts)
        self.assertIn("example-dev.example.com", hosts)
        self.assertIn("dev.example.example.com", hosts)

    def test_word_equal_to_root_is_not_doubled(self):
        hosts = permute("shop.example.com", words=["shop"])
        self.assertNotIn("shop-shop.example.com", hosts)
        self.assertIn("shop.shop.example.com", hosts)

    def test_output_is_deduplicated_and_stable(self):
        first = permute("example.com", words=["dev", "dev", "DEV"])
        second = permute("example.com", words=["dev"])
        self.assertEqual(first, second)
        self.assertEqual(len(first), len(set(first)))

    def test_default_wordlist_is_applied_when_none_given(self):
        hosts = permute("example.com")
        self.assertIn("admin.example.com", hosts)
        self.assertGreater(len(hosts), len(DEFAULT_WORDS))

    def test_numbers_variants(self):
        hosts = permute("example.com", words=["api"], numbers=2)
        self.assertIn("api1.example.com", hosts)
        self.assertIn("api2.example.com", hosts)
        self.assertNotIn("api3.example.com", hosts)

    def test_no_numbers_by_default(self):
        self.assertNotIn("api1.example.com", permute("example.com", words=["api"]))


class WordlistTests(unittest.TestCase):
    def test_reads_words_skipping_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "words.txt"
            path.write_text("# environments\ndev\n\n  STAGING \n")
            self.assertEqual(load_wordlist(str(path)), ["dev", "staging"])


if __name__ == "__main__":
    unittest.main()
