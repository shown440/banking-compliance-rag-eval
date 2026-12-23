"""Authentication API contracts.

``UserResponse.id`` is typed ``UUID`` rather than ``str`` deliberately: the
ORM yields a ``UUID``, and pydantic v2 does not coerce it to ``str``
silently. Typing it ``str`` made every login fail with a validation error
after the response had already been computed — a bug this project shipped
once and now pins with a test.

``id`` ইচ্ছে করেই ``UUID`` — ORM থেকে UUID-ই আসে, pydantic v2 নিজে থেকে
``str`` বানায় না। আগে ``str`` লেখা ছিল, তাতে প্রতিটা login ব্যর্থ হতো।
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from src.auth.constants import Role
from src.common.schemas.base import _Request, _Response


class LoginRequest(_Request):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class TokenResponse(_Response):
    """Access token only.

    The refresh token is deliberately absent: it is set as an HttpOnly
    cookie so JavaScript cannot read it, which is what limits the damage
    of an XSS flaw to one short-lived access token.
    """

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserResponse


class UserResponse(_Response):
    #: Typed as UUID, not str. The ORM column is a real ``uuid.UUID`` and
    #: pydantic v2 does not coerce it to a string, so declaring ``str``
    #: here made every login fail validation on the way out. Serialising a
    #: UUID to JSON already yields the string form the browser expects.
    id: UUID
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime


class CreateUserRequest(_Request):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=256)
    role: Role = Role.VIEWER

    @field_validator("password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        """Minimum viable complexity, checked server-side.

        Client-side validation is a convenience; this is the enforcement.
        """
        checks = {
            "a lowercase letter": any(c.islower() for c in v),
            "an uppercase letter": any(c.isupper() for c in v),
            "a digit": any(c.isdigit() for c in v),
        }
        missing = [name for name, ok in checks.items() if not ok]
        if missing:
            raise ValueError("Password needs " + ", ".join(missing) + ".")
        return v


class ChangeRoleRequest(_Request):
    role: Role
