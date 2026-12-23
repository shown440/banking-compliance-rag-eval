"""Users, refresh tokens and login attempts.

Security decisions visible in the schema itself, which is where they
belong — a constraint the database enforces cannot be forgotten by a
future code path:

* ``password_hash`` is NOT NULL and there is no password column. The plain
  password exists only inside one function in ``core.security``.
* Refresh tokens are stored by ``jti`` with a ``revoked_at`` column, so a
  logout genuinely invalidates the credential. A JWT with no server-side
  record cannot be revoked, which is unacceptable for a long-lived token.
* Failed logins are recorded per email AND per IP, so lockout can be
  applied without letting one attacker lock out a legitimate user by
  guessing their address from a different address.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.dialects.postgresql import UUID as PgUUID  # noqa: N811
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.auth.constants import Role
from src.config import get_settings
from src.database import Base, TimestampMixin, UUIDPrimaryKey

_SCHEMA = get_settings().postgres_schema_auth


class User(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('viewer', 'analyst', 'reviewer', 'admin')",
            name="role_is_known",
        ),
        CheckConstraint("char_length(email) >= 5", name="email_plausible"),
        {"schema": _SCHEMA},
    )

    #: Stored lowercased. Case-sensitive email lookups create duplicate
    #: accounts for the same person, which then disagree about role.
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=Role.VIEWER)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<User {self.email} role={self.role}>"


class RefreshToken(UUIDPrimaryKey, TimestampMixin, Base):
    """One row per issued refresh token, so logout can revoke it.

    Rotation: refreshing issues a new token and marks the old one used.
    If a used token is presented again, that is either a replay or a
    stolen token, and ``replaced_by`` makes the whole chain traceable.
    """

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index("ix_refresh_tokens_user_active", "user_id", "revoked_at"),
        {"schema": _SCHEMA},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey(f"{_SCHEMA}.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    #: The JWT's ``jti`` claim. The token itself is never stored — holding
    #: it would turn a database read into a full account takeover.
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_jti: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    ip_address: Mapped[str | None] = mapped_column(INET)

    user: Mapped[User] = relationship(back_populates="refresh_tokens")


class LoginAttempt(TimestampMixin, Base):
    """Append-only record of every authentication attempt.

    Integer primary key here, unlike user-facing tables: these rows are
    never addressed by a client, and a monotonic id makes "everything
    since id N" an index-only scan for the lockout window query.
    """

    __tablename__ = "login_attempts"
    __table_args__ = (
        Index("ix_login_attempts_email_time", "email", "created_at"),
        Index("ix_login_attempts_ip_time", "ip_address", "created_at"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(300))
    #: Why it failed, for the audit trail. Never the attempted password.
    failure_reason: Mapped[str | None] = mapped_column(String(80))
