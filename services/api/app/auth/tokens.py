"""Verification of Supabase Auth access tokens against the project's public signing keys."""

from typing import Any, Protocol
from uuid import UUID

import jwt

from app.errors import ServiceUnavailable, Unauthorized
from app.models import Principal

# Asymmetric only: the API never holds a secret that could create tokens.
ALGORITHMS = ["ES256", "RS256"]


class SigningKeys(Protocol):
    def get_signing_key_from_jwt(self, token: str) -> Any: ...


class TokenVerifier:
    def __init__(self, keys: SigningKeys, issuer: str):
        self._keys = keys
        self._issuer = issuer

    def verify(self, token: str) -> Principal:
        try:
            key = self._keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                audience="authenticated",
                issuer=self._issuer,
                leeway=10,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
            # Rejects other roles (anon, service_role) and anonymous sign-ins.
            if claims.get("role") != "authenticated" or claims.get("is_anonymous"):
                raise Unauthorized()
            email = claims.get("email")  # empty for accounts opened with Telegram
            return Principal(
                user_id=UUID(claims["sub"]),
                email=email if isinstance(email, str) and email else None,
            )
        except jwt.PyJWKClientConnectionError as exc:
            raise ServiceUnavailable("Sign-in keys could not be fetched.") from exc
        except (jwt.PyJWTError, ValueError) as exc:
            raise Unauthorized() from exc
