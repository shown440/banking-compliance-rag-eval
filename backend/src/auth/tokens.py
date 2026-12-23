"""JWT issuing and verification — claims in, ``Principal`` material out.

Every token carries ``iss``, ``aud``, ``exp``, ``iat``, ``jti`` and a
``typ`` claim. ``typ`` is the important one: it prevents a refresh token
from being replayed as an access token, which is a real and
frequently-shipped vulnerability.

``typ`` claim-টাই আসল সুরক্ষা — refresh token-কে access token হিসেবে চালিয়ে
দেওয়া যায় না।
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any, Literal

import jwt

from src.common.clock import now
from src.config import get_settings
from src.exceptions import AuthenticationError, TokenExpiredError

TokenType = Literal["access", "refresh"]


def _encode(claims: dict[str, Any]) -> str:
    s = get_settings()
    if not s.jwt_secret_key:
        raise AuthenticationError(
            "JWT_SECRET_KEY is not set. Run `make secret` and put the value "
            "in backend/.env — tokens cannot be issued without it."
        )
    return jwt.encode(claims, s.jwt_secret_key, algorithm=s.jwt_algorithm)


def _base_claims(subject: str, token_type: TokenType, ttl: timedelta) -> dict[str, Any]:
    s = get_settings()
    issued = now()
    return {
        "sub": subject,
        "typ": token_type,
        "iss": s.jwt_issuer,
        "aud": s.jwt_audience,
        "iat": int(issued.timestamp()),
        "exp": int((issued + ttl).timestamp()),
        # Unique id, so a specific token can be revoked server-side and so
        # two tokens issued in the same second are distinguishable.
        "jti": uuid.uuid4().hex,
    }


def create_access_token(subject: str, role: str, email: str) -> tuple[str, int]:
    """Short-lived bearer token. Returns ``(token, expires_in_seconds)``.

    The role is embedded so an ordinary request needs no database read to
    authorise. The trade-off is explicit: a role change does not take
    effect until the access token expires, which is why the TTL is 15
    minutes rather than hours.
    """
    s = get_settings()
    ttl = timedelta(minutes=s.access_token_ttl_minutes)
    claims = _base_claims(subject, "access", ttl)
    claims.update({"role": role, "email": email})
    return _encode(claims), int(ttl.total_seconds())


def create_refresh_token(subject: str) -> tuple[str, str, int]:
    """Long-lived token, delivered as an HttpOnly cookie.

    Returns ``(token, jti, ttl_seconds)``. The ``jti`` is stored server-side
    so the token can be revoked on logout — a JWT with no server record is
    unrevokable, which is unacceptable for a refresh credential.

    Carries no role: a refresh token's only power is to mint an access
    token, and the role is re-read from the database at that moment, which
    is what makes a role change take effect.
    """
    s = get_settings()
    ttl = timedelta(days=s.refresh_token_ttl_days)
    claims = _base_claims(subject, "refresh", ttl)
    return _encode(claims), claims["jti"], int(ttl.total_seconds())


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    """Verify signature, standard claims and token type.

    ``expected_type`` is enforced here rather than by the caller, because
    "the caller remembered to check" is not a security property.
    """
    s = get_settings()
    try:
        claims = jwt.decode(
            token,
            s.jwt_secret_key,
            algorithms=[s.jwt_algorithm],
            audience=s.jwt_audience,
            issuer=s.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "typ", "jti"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError("Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        # One generic message: distinguishing "bad signature" from "wrong
        # audience" only helps an attacker probe the configuration.
        raise AuthenticationError("Invalid authentication token.") from exc

    if claims.get("typ") != expected_type:
        raise AuthenticationError(
            f"Expected a {expected_type} token, received '{claims.get('typ')}'."
        )
    return claims
