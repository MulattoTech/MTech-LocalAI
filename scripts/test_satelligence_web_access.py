import base64
import json
import time
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
import satelligence_web_access as access


def enc(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.guard = access.AccessGuard("chat.example.com", "my-team", "aud-tag")
        self.claims = {"iss": "https://my-team.cloudflareaccess.com", "aud": ["aud-tag"],
                       "email": "owner@example.com", "exp": int(time.time()) + 300,
                       "nbf": int(time.time()) - 1}
        self.fetch = patch.object(access, "_fetch_keys", return_value={"current": self.private.public_key()})
        self.mock_fetch = self.fetch.start()
        self.addCleanup(self.fetch.stop)

    def token(self, claims=None, header=None, key=None):
        header = header if header is not None else {"alg": "RS256", "kid": "current"}
        claims = claims if claims is not None else self.claims
        message = (enc(json.dumps(header).encode()) + "." + enc(json.dumps(claims).encode())).encode()
        sig = (key or self.private).sign(message, padding.PKCS1v15(), hashes.SHA256())
        return message.decode() + "." + enc(sig)

    def authorize(self, token=None, host="chat.example.com"):
        return self.guard.authorize({"Host": host, "Cf-Access-Jwt-Assertion": token or self.token()})

    def test_valid_and_fixed_endpoint_cache(self):
        self.assertTrue(self.authorize())
        self.assertTrue(self.authorize())
        self.mock_fetch.assert_called_once_with("https://my-team.cloudflareaccess.com/cdn-cgi/access/certs")

    def test_claim_rejections(self):
        for field, value in [("iss", "https://wrong.cloudflareaccess.com"), ("aud", ["wrong"]),
                             ("exp", int(time.time()) - 1), ("exp", True),
                             ("nbf", int(time.time()) + 100), ("iat", int(time.time()) + 100),
                             ("email", ""), ("email", " owner@example.com")]:
            with self.subTest(field=field, value=value):
                c = dict(self.claims, **{field: value})
                self.assertFalse(self.authorize(self.token(c)))
        for field in ("exp", "email", "iss", "aud"):
            c = dict(self.claims)
            del c[field]
            self.assertFalse(self.authorize(self.token(c)))

    def test_host_signature_and_header_rejections(self):
        self.assertFalse(self.authorize(host="other.example.com"))
        self.assertFalse(self.authorize(host="chat.example.com:443"))
        self.assertFalse(self.authorize(self.token(key=self.other)))
        self.assertFalse(self.authorize(self.token(header={"alg": "none", "kid": "current"})))
        self.assertFalse(self.authorize(self.token(header={"alg": "RS256", "kid": "current", "crit": ["x"]})))
        self.assertFalse(self.guard.authorize({"Host": "chat.example.com", "Cf-Access-Authenticated-User-Email": "owner@example.com"}))
        self.assertFalse(self.guard.authorize({"Host": "chat.example.com", "host": "chat.example.com", "Cf-Access-Jwt-Assertion": self.token()}))
        self.assertFalse(self.authorize("not.a.jwt"))

    def test_key_rotation_refresh_and_failure_cache(self):
        token = self.token(header={"alg": "RS256", "kid": "next"}, key=self.other)
        self.assertFalse(self.authorize(token))
        self.mock_fetch.return_value = {"next": self.other.public_key()}
        self.assertFalse(self.authorize(token))
        self.guard._expires = 0
        self.assertTrue(self.authorize(token))
        self.guard._expires = 0
        self.mock_fetch.side_effect = OSError("offline")
        self.assertFalse(self.authorize(token))
        self.assertFalse(self.authorize(token))
        self.assertEqual(self.mock_fetch.call_count, 3)

    def test_configuration_rejections(self):
        for host in ("localhost", "example.com:443", "https://example.com", "example.com/path"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                access.AccessGuard(host, "team", "aud")
        for team in ("https://evil.example", "team.cloudflareaccess.com", "https://team.cloudflareaccess.com/", "TEAM", "team/evil"):
            with self.subTest(team=team), self.assertRaises(ValueError):
                access.AccessGuard("chat.example.com", team, "aud")
        self.assertEqual(access.AccessGuard("chat.example.com", "https://team.cloudflareaccess.com", "a").issuer, "https://team.cloudflareaccess.com")

    def test_jwks_parsing(self):
        self.fetch.stop()
        numbers = self.private.public_key().public_numbers()
        def integer(n):
            return enc(n.to_bytes((n.bit_length() + 7) // 8, "big"))
        jwks = {"keys": [{"kty": "RSA", "kid": "current", "n": integer(numbers.n), "e": integer(numbers.e)}]}
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, maximum): return json.dumps(jwks).encode()
        with patch.object(access.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = Response()
            keys = access._fetch_keys("https://team.cloudflareaccess.com/cdn-cgi/access/certs")
            self.assertIn("current", keys)
            self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 3)


if __name__ == "__main__":
    unittest.main()
