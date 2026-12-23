"""Cryptographically strong secret generation.

Lives in ``common/security`` rather than ``auth/`` because it is not an
authentication operation: it is the generator behind ``make secret``, used
to produce a ``JWT_SECRET_KEY`` before any authentication exists at all.
"""

from __future__ import annotations

import secrets


def generate_secret(length: int = 48) -> str:
    """URL-safe random string, for ``make secret``."""
    return secrets.token_urlsafe(length)
