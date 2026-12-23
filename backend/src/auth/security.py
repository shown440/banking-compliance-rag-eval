"""Password hashing — Argon2id.

Deliberately small and dependency-light, because this is the one module
where a clever abstraction is a liability.

Argon2id is the current OWASP recommendation. Parameters come from
configuration so they can be raised as hardware improves without a code
change, and the verifier reports when a stored hash was produced with
weaker parameters, so it can be upgraded on the user's next successful
login.

পাসওয়ার্ড কখনো plain text-এ কোথাও যায় না — না DB-তে, না লগে, না error-এ।

Local accounts are an approved decision for this project (ADR 0003): there
is no external identity provider, so the application owns the credential.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from src.config import get_settings


def _hasher() -> PasswordHasher:
    s = get_settings()
    return PasswordHasher(
        time_cost=s.argon2_time_cost,
        memory_cost=s.argon2_memory_cost_kib,
        parallelism=s.argon2_parallelism,
    )


def hash_password(plain: str) -> str:
    """Argon2id hash, salt included in the returned string."""
    if len(plain) < 8:
        raise ValueError("Password must be at least 8 characters.")
    return _hasher().hash(plain)


def verify_password(plain: str, stored_hash: str) -> bool:
    """Constant-time verification. Never raises on a wrong password.

    Returning ``False`` rather than raising keeps the caller's control
    flow simple, and the caller (``services.auth``) is responsible for the
    uniform-delay and attempt-counting behaviour that actually defeats
    enumeration.
    """
    try:
        return _hasher().verify(stored_hash, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    """True when the hash predates the current cost parameters.

    Lets the application transparently upgrade a user's stored hash on
    their next successful login, so raising the cost parameters does not
    require a password reset for everyone.
    """
    try:
        return _hasher().check_needs_rehash(stored_hash)
    except InvalidHashError:
        return True
