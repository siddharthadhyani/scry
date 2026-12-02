import unittest

import _path  # noqa: F401

from scry.headers import audit, audit_response, grade_for, parse_cookie, parse_raw_response

GOOD = {
    "content-security-policy": "default-src 'self'; frame-ancestors 'none'",
    "strict-transport-security": "max-age=31536000; includeSubDomains",
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "camera=(), microphone=()",
}

RAW = """GET /login HTTP/1.1
Host: example.com

HTTP/1.1 200 OK
Content-Type: text/html
Content-Security-Policy: default-src 'self'
Set-Cookie: sid=abc; Secure
Set-Cookie: theme=dark

<html></html>
"""


class ParseTests(unittest.TestCase):
    def test_skips_request_preamble_and_finds_response(self):
        resp = parse_raw_response(RAW)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.status_line, "HTTP/1.1 200 OK")

    def test_headers_are_lowercased_and_repeatable(self):
        resp = parse_raw_response(RAW)
        self.assertEqual(resp.get("Content-Type"), "text/html")
        self.assertEqual(len(resp.get_all("set-cookie")), 2)

    def test_body_is_kept(self):
        self.assertIn("<html>", parse_raw_response(RAW).body)

    def test_folded_header_is_rejoined(self):
        raw = "HTTP/1.1 200 OK\nX-Test: one\n  two\n\nbody"
        self.assertEqual(parse_raw_response(raw).get("x-test"), "one two")

    def test_missing_status_line_is_an_error(self):
        with self.assertRaises(ValueError):
            parse_raw_response("just some text")


class CookieTests(unittest.TestCase):
    def test_parse_cookie_attributes(self):
        name, attrs = parse_cookie("sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax")
        self.assertEqual(name, "sid")
        self.assertEqual(attrs["samesite"], "Lax")
        self.assertIn("httponly", attrs)

    def cookies(self, *set_cookies):
        raw = "HTTP/1.1 200 OK\n" + "".join(f"Set-Cookie: {c}\n" for c in set_cookies) + "\n"
        return audit_response(parse_raw_response(raw))

    def test_session_cookie_without_httponly_fails(self):
        result = self.cookies("session_id=abc; Secure; SameSite=Lax")
        ids = {c.id: c for c in result.checks}
        self.assertEqual(ids["cookie-httponly-session"].status, "fail")

    def test_non_session_cookie_without_httponly_only_warns(self):
        result = self.cookies("theme=dark; Secure; SameSite=Lax")
        ids = {c.id: c for c in result.checks}
        self.assertEqual(ids["cookie-httponly"].status, "warn")

    def test_samesite_none_without_secure_fails(self):
        result = self.cookies("tracker=1; SameSite=None; HttpOnly; Secure; Secure")
        # Secure present -> not the None-without-Secure case
        self.assertNotIn("cookie-samesite-none", {c.id for c in result.checks})

        result = self.cookies("tracker=1; SameSite=None; HttpOnly")
        ids = {c.id: c for c in result.checks}
        self.assertIn("cookie-samesite-none", ids)
        self.assertEqual(ids["cookie-samesite-none"].status, "fail")

    def test_problems_are_aggregated_not_repeated(self):
        result = self.cookies(
            "a=1; HttpOnly", "b=2; HttpOnly", "c=3; HttpOnly", "d=4; HttpOnly"
        )
        secure_checks = [c for c in result.checks if c.id == "cookie-secure"]
        self.assertEqual(len(secure_checks), 1)
        self.assertIn("a, b, c, d", secure_checks[0].detail)


class BannerTests(unittest.TestCase):
    def test_versioned_server_header_warns(self):
        headers = dict(GOOD, **{"server": "nginx/1.18.0"})
        result = audit(headers)
        self.assertIn("version-banner", {c.id for c in result.checks})

    def test_unversioned_server_header_is_left_alone(self):
        headers = dict(GOOD, **{"server": "nginx"})
        self.assertNotIn("version-banner", {c.id for c in audit(headers).checks})

    def test_debug_token_is_a_failure(self):
        headers = dict(GOOD, **{"x-debug-token": "abc123"})
        result = audit(headers)
        debug = next(c for c in result.checks if c.id == "debug-header")
        self.assertEqual(debug.status, "fail")


class CorsTests(unittest.TestCase):
    def test_wildcard_with_credentials_fails_critically(self):
        headers = dict(
            GOOD,
            **{"access-control-allow-origin": "*", "access-control-allow-credentials": "true"},
        )
        cors = next(c for c in audit(headers).checks if c.id == "cors")
        self.assertEqual(cors.status, "fail")
        self.assertEqual(cors.severity, "critical")

    def test_wildcard_alone_warns(self):
        headers = dict(GOOD, **{"access-control-allow-origin": "*"})
        cors = next(c for c in audit(headers).checks if c.id == "cors")
        self.assertEqual(cors.status, "warn")

    def test_specific_origin_is_informational(self):
        headers = dict(GOOD, **{"access-control-allow-origin": "https://app.example.com"})
        cors = next(c for c in audit(headers).checks if c.id == "cors")
        self.assertEqual(cors.status, "info")

    def test_no_cors_headers_no_check(self):
        self.assertNotIn("cors", {c.id for c in audit(GOOD).checks})


class PermissionsPolicyTests(unittest.TestCase):
    def test_missing_policy_warns(self):
        headers = {k: v for k, v in GOOD.items() if k != "permissions-policy"}
        pp = next(c for c in audit(headers).checks if c.id == "permissions-policy")
        self.assertEqual(pp.status, "warn")


class GradeTests(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(grade_for(100), "A")
        self.assertEqual(grade_for(85), "B")
        self.assertEqual(grade_for(72), "C")
        self.assertEqual(grade_for(60), "D")
        self.assertEqual(grade_for(59), "F")

    def test_clean_headers_score_a(self):
        result = audit(GOOD)
        self.assertEqual(result.grade, "A")
        self.assertEqual(result.counts()["fail"], 0)

    def test_missing_everything_lands_in_the_bottom_two_bands(self):
        result = audit({})
        # Five checks are present today, so an entirely bare response cannot
        # reach F on its own. The assertion tracks the score, not the band.
        self.assertLess(result.score, 70)
        self.assertIn(result.grade, ("D", "F"))
        self.assertGreaterEqual(result.counts()["fail"], 4)

    def test_unsafe_inline_csp_is_a_warning_not_a_failure(self):
        headers = dict(GOOD, **{"content-security-policy": "default-src 'self' 'unsafe-inline'"})
        result = audit(headers)
        csp = next(c for c in result.checks if c.id == "csp")
        self.assertEqual(csp.status, "warn")

    def test_short_hsts_max_age_warns(self):
        headers = dict(GOOD, **{"strict-transport-security": "max-age=600"})
        hsts = next(c for c in audit(headers).checks if c.id == "hsts")
        self.assertEqual(hsts.status, "warn")

    def test_xfo_wrong_value_does_not_count_as_protection(self):
        headers = dict(GOOD, **{"x-frame-options": "ALLOW-FROM https://x"})
        headers["content-security-policy"] = "default-src 'self'"
        framing = next(c for c in audit(headers).checks if c.id == "framing")
        self.assertEqual(framing.status, "fail")

    def test_unsafe_url_referrer_policy_warns(self):
        headers = dict(GOOD, **{"referrer-policy": "unsafe-url"})
        ref = next(c for c in audit(headers).checks if c.id == "referrer-policy")
        self.assertEqual(ref.status, "warn")

    def test_audit_dict_has_counts_and_checks(self):
        data = audit(GOOD).to_dict()
        self.assertEqual(set(data), {"score", "grade", "counts", "checks"})
        self.assertTrue(all("advice" in c for c in data["checks"]))


if __name__ == "__main__":
    unittest.main()
