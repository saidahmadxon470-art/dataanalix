import time
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app.auth.tokens import TokenVerifier
from app.errors import ServiceUnavailable, Unauthorized

ISSUER = "http://auth.test/auth/v1"
KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


class Keys:
    def get_signing_key_from_jwt(self, token):
        jwt.get_unverified_header(token)
        return SimpleNamespace(key=KEY.public_key())


def token(key=KEY, algorithm="ES256", **changes):
    claims = {
        "sub": str(uuid4()),
        "aud": "authenticated",
        "iss": ISSUER,
        "role": "authenticated",
        "exp": int(time.time()) + 60,
    } | changes
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm=algorithm)


def verify(value):
    return TokenVerifier(Keys(), ISSUER).verify(value)


def test_valid_token_gives_the_user_id():
    user_id = uuid4()

    assert verify(token(sub=str(user_id))).user_id == user_id


@pytest.mark.parametrize(
    "bad",
    [
        {"exp": int(time.time()) - 60},
        {"aud": "something-else"},
        {"iss": "http://attacker.test/auth/v1"},
        {"role": "service_role"},
        {"role": "anon"},
        {"is_anonymous": True},
        {"sub": "not-a-uuid"},
        {"sub": None},
        {"exp": None},
        {"key": OTHER_KEY},
        {"key": "a-shared-secret-that-is-long-enough-for-hs256", "algorithm": "HS256"},
    ],
)
def test_unacceptable_tokens_are_rejected(bad):
    with pytest.raises(Unauthorized):
        verify(token(**bad))


def test_garbage_is_rejected():
    with pytest.raises(Unauthorized):
        verify("not.a.token")


def test_unreachable_key_server_is_not_reported_as_a_bad_token():
    class Down:
        def get_signing_key_from_jwt(self, _):
            raise jwt.PyJWKClientConnectionError("down")

    with pytest.raises(ServiceUnavailable):
        TokenVerifier(Down(), ISSUER).verify(token())


def test_email_comes_from_the_token():
    assert verify(token(email="a@example.test")).email == "a@example.test"
    assert verify(token(email=["not", "text"])).email is None
    assert verify(token(email="")).email is None  # signed in with Telegram
