import base64
import json
import unittest

import _path  # noqa: F401

from scry.codec import (
    DecodeError,
    b64_decode,
    decode_chain,
    encode,
    hex_decode,
    is_jwt,
    jwt_decode,
    rot13,
    url_decode,
)


class Base64Tests(unittest.TestCase):
    def test_standard_and_unpadded(self):
        self.assertEqual(b64_decode("aGVsbG8="), "hello")
        self.assertEqual(b64_decode("aGVsbG8"), "hello")

    def test_urlsafe_alphabet(self):
        raw = "??>>??"
        token = base64.urlsafe_b64encode(raw.encode()).decode()
        self.assertEqual(b64_decode(token), raw)

    def test_rejects_non_base64(self):
        with self.assertRaises(DecodeError):
            b64_decode("not a token!")

    def test_whitespace_is_ignored(self):
        self.assertEqual(b64_decode("aGVs\nbG8="), "hello")


class OtherCodecTests(unittest.TestCase):
    def test_url_decode(self):
        self.assertEqual(url_decode("a%20b+c"), "a b c")

    def test_url_decode_needs_escapes(self):
        with self.assertRaises(DecodeError):
            url_decode("plain")

    def test_hex_decode_with_prefix_and_spaces(self):
        self.assertEqual(hex_decode("0x68 65 6c 6c 6f"), "hello")

    def test_hex_decode_rejects_odd_length(self):
        with self.assertRaises(DecodeError):
            hex_decode("abc")

    def test_rot13_round_trip(self):
        self.assertEqual(rot13(rot13("secret")), "secret")


class ChainTests(unittest.TestCase):
    def test_single_layer(self):
        value, steps = decode_chain(encode("base64", "admin=true"))
        self.assertEqual(value, "admin=true")
        self.assertEqual(steps, ["base64"])

    def test_url_then_base64(self):
        # "hello" -> "aGVsbG8=", whose padding survives URL-encoding as %3D.
        inner = encode("base64", "hello")
        wrapped = encode("url", inner)
        self.assertEqual(wrapped, "aGVsbG8%3D")
        value, steps = decode_chain(wrapped)
        self.assertEqual(value, "hello")
        self.assertEqual(steps, ["url", "base64"])

    def test_plain_text_is_untouched(self):
        value, steps = decode_chain("just words")
        self.assertEqual(value, "just words")
        self.assertEqual(steps, [])

    def test_decode_is_bounded(self):
        # Base64 of base64 of ... should not loop forever.
        value, steps = decode_chain("aGVsbG8=")
        self.assertLessEqual(len(steps), 6)


class JwtTests(unittest.TestCase):
    def make(self):
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {"sub": "1234", "role": "admin"}
        enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
        return f"{enc(header)}.{enc(payload)}.c2lnbmF0dXJl"

    def test_shape_detection(self):
        self.assertTrue(is_jwt(self.make()))
        self.assertFalse(is_jwt("a.b.c"))

    def test_decodes_header_and_payload(self):
        decoded = jwt_decode(self.make())
        self.assertEqual(decoded["header"]["alg"], "HS256")
        self.assertEqual(decoded["payload"]["role"], "admin")
        self.assertTrue(decoded["signature_present"])

    def test_wrong_part_count(self):
        with self.assertRaises(DecodeError):
            jwt_decode("only.two")


if __name__ == "__main__":
    unittest.main()
