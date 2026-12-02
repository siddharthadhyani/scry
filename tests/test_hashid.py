import unittest

import _path  # noqa: F401

from scry.hashid import Candidate, identify


class PrefixTests(unittest.TestCase):
    def test_bcrypt_variants(self):
        for prefix in ("$2a$", "$2b$", "$2y$"):
            (c,) = identify(prefix + "12$abcdefghijklmnopqrstuv")
            self.assertEqual(c.name, "bcrypt")
            self.assertGreaterEqual(c.confidence, 0.9)

    def test_argon2(self):
        (c,) = identify("$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$hash")
        self.assertEqual(c.name, "Argon2id")

    def test_shadow_formats(self):
        self.assertEqual(identify("$6$salt$hash")[0].name, "sha512crypt")
        self.assertEqual(identify("$1$salt$hash")[0].name, "md5crypt")

    def test_ldap(self):
        self.assertEqual(identify("{SSHA}abcdef")[0].name, "LDAP SSHA")


class LengthTests(unittest.TestCase):
    def test_md5_is_first_but_not_certain(self):
        candidates = identify("5f4dcc3b5aa765d61d8327deb882cf99")
        self.assertEqual(candidates[0].name, "MD5")
        self.assertLess(candidates[0].confidence, 0.9)
        self.assertIn("SHA-1", identify("a" * 40)[0].name)

    def test_ntlm_is_offered_as_alternative(self):
        names = [c.name for c in identify("0" * 32)]
        self.assertIn("NTLM", names)

    def test_sha256_and_sha512(self):
        self.assertEqual(identify("a" * 64)[0].name, "SHA-256")
        self.assertEqual(identify("a" * 128)[0].name, "SHA-512")

    def test_sha384_and_sha224(self):
        self.assertEqual(identify("a" * 96)[0].name, "SHA-384")
        self.assertEqual(identify("a" * 56)[0].name, "SHA-224")


class NegativeTests(unittest.TestCase):
    def test_random_text_has_no_candidates(self):
        self.assertEqual(identify("this is not a hash"), [])

    def test_empty(self):
        self.assertEqual(identify(""), [])

    def test_uuid_is_not_a_password_hash(self):
        (c,) = identify("123e4567-e89b-12d3-a456-426614174000")
        self.assertIn("UUID", c.name)
        self.assertIn("Not a password hash", c.note)

    def test_numeric_pin(self):
        self.assertEqual(identify("482913")[0].name, "Numeric PIN")

    def test_candidate_dict(self):
        self.assertEqual(set(Candidate("MD5", 0.551, "x").to_dict()), {"name", "confidence", "note"})


if __name__ == "__main__":
    unittest.main()
