"""Fail-closed Cloudflare Access JWT verification for an explicitly configured host.

The Access application must separately restrict access to the owner's identity.
This module validates a signed email claim; it does not authorize a specific email.
"""
import base64
import binascii
import json
import re
import threading
import time
import urllib.error
import urllib.request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_HOST = re.compile(r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_TEAM = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_B64 = re.compile(r"[A-Za-z0-9_-]+\Z")
_MAX_TOKEN = 16384
_MAX_JWKS = 1048576
_CACHE_SECONDS = 300


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def _decode(value):
    if not isinstance(value, str) or not _B64.fullmatch(value):
        raise ValueError("invalid base64url")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _json(data):
    value = json.loads(data, object_pairs_hook=_object, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid constant")))
    if not isinstance(value, dict):
        raise ValueError("expected object")
    return value


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch_keys(url):
    opener = urllib.request.build_opener(_NoRedirect())
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with opener.open(request, timeout=3) as response:
        raw = response.read(_MAX_JWKS + 1)
    if len(raw) > _MAX_JWKS:
        raise ValueError("JWKS too large")
    data = _json(raw)
    if not isinstance(data.get("keys"), list) or len(data["keys"]) > 100:
        raise ValueError("invalid JWKS")
    keys = {}
    for item in data["keys"]:
        if not isinstance(item, dict) or item.get("kty") != "RSA":
            continue
        if item.get("use", "sig") != "sig" or item.get("alg", "RS256") != "RS256":
            continue
        kid = item.get("kid")
        if not isinstance(kid, str) or not kid or len(kid) > 256 or kid in keys:
            raise ValueError("invalid key id")
        n = int.from_bytes(_decode(item.get("n")), "big")
        e = int.from_bytes(_decode(item.get("e")), "big")
        if n.bit_length() < 2048 or n.bit_length() > 8192 or e < 3 or e > 2**32 or e % 2 == 0:
            raise ValueError("invalid RSA key")
        keys[kid] = rsa.RSAPublicNumbers(e, n).public_key()
    if not keys:
        raise ValueError("no usable signing keys")
    return keys


def _header(headers, name):
    # Reject duplicates even if a mapping preserves different casing.
    if hasattr(headers, "get_all"):
        values = headers.get_all(name, [])
    else:
        values = [value for key, value in headers.items() if isinstance(key, str) and key.lower() == name.lower()]
    if len(values) != 1 or not isinstance(values[0], str):
        return None
    return values[0]


class AccessGuard:
    """Verify requests for one exact public hostname and Access application.

    This does not configure a listener, tunnel or Access policy. Deploy only
    behind a policy restricted to the owner's identity; do not use an email
    request header as identity evidence.
    """

    def __init__(self, host, team, aud):
        if not isinstance(host, str) or not _HOST.fullmatch(host.lower()) or host != host.strip():
            raise ValueError("host must be a public DNS hostname")
        if not isinstance(team, str) or team != team.strip():
            raise ValueError("invalid team")
        suffix = ".cloudflareaccess.com"
        if team.startswith("https://"):
            name = team[len("https://"):]
            if not name.endswith(suffix):
                raise ValueError("invalid team domain")
            name = name[:-len(suffix)]
        else:
            name = team
        if not _TEAM.fullmatch(name):
            raise ValueError("invalid team name")
        if not isinstance(aud, str) or not aud or aud != aud.strip() or len(aud) > 512:
            raise ValueError("invalid audience")
        self.host = host.lower()
        self.issuer = "https://" + name + suffix
        self.audience = aud
        self._keys = {}
        self._expires = 0.0
        self._lock = threading.Lock()

    def _key(self, kid):
        with self._lock:
            now = time.monotonic()
            if now >= self._expires:
                # Cache failures too, preventing repeated outbound fetches on bad requests.
                self._keys = {}
                self._expires = now + _CACHE_SECONDS
                self._keys = _fetch_keys(self.issuer + "/cdn-cgi/access/certs")
            return self._keys.get(kid)

    def authorize(self, headers):
        try:
            host = _header(headers, "host")
            token = _header(headers, "cf-access-jwt-assertion")
            if not host or host.lower() != self.host or not token or len(token) > _MAX_TOKEN:
                return False
            parts = token.split(".")
            if len(parts) != 3:
                return False
            header = _json(_decode(parts[0]))
            claims = _json(_decode(parts[1]))
            kid = header.get("kid")
            if header.get("alg") != "RS256" or not isinstance(kid, str) or not kid or len(kid) > 256:
                return False
            # Reject unsupported critical JWT header extensions.
            if "crit" in header:
                return False
            key = self._key(kid)
            if key is None:
                return False
            key.verify(_decode(parts[2]), (parts[0] + "." + parts[1]).encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
            now = time.time()
            exp = claims.get("exp")
            if type(exp) is not int or exp <= now:
                return False
            for field in ("nbf", "iat"):
                if field in claims and (type(claims[field]) is not int or claims[field] > now):
                    return False
            aud = claims.get("aud")
            if not (aud == self.audience or isinstance(aud, list) and all(isinstance(x, str) for x in aud) and self.audience in aud):
                return False
            email = claims.get("email")
            return (claims.get("iss") == self.issuer and isinstance(email, str)
                    and bool(email) and email == email.strip() and "@" in email
                    and not any(c.isspace() or ord(c) < 32 for c in email))
        except (ValueError, TypeError, KeyError, OverflowError, UnicodeError, binascii.Error,
                InvalidSignature, OSError, urllib.error.URLError, RecursionError):
            return False
