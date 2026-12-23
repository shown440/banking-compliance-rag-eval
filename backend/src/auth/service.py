"""Authentication: login, token lifecycle, lockout, role changes.

Security properties implemented here, each for a stated reason:

**Uniform failure.** A wrong password, an unknown email and a deactivated
account all produce the same 401 with the same message. Distinguishing
them turns the login endpoint into an account-enumeration oracle.

**Uniform timing.** A password hash is verified even when the email does
not exist, against a throwaway hash. Without that, "unknown email"
returns in 2 ms and "wrong password" in 60 ms, and the difference is a
perfectly usable enumeration signal.

**Refresh-token rotation with reuse detection.** Refreshing issues a new
token and marks the old one used. Presenting a used token means either a
replay or a stolen token, so the entire token family is revoked — the
legitimate user is logged out, which is the correct outcome when a
credential is known to have leaked.

**Lockout on both email and IP.** Counting failures per email alone lets
an attacker lock out any user they can name. Counting per IP alone is
defeated by rotation. Both are tracked.

ব্যর্থ লগইনের উত্তর সবসময় একই — ভুল পাসওয়ার্ড, অজানা ইমেইল, বন্ধ অ্যাকাউন্ট,
সব ক্ষেত্রে একই বার্তা আর প্রায় একই সময়। আলাদা হলে কোন ইমেইল আছে সেটা
বাইরে থেকে বের করা যায়।
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.audit.service import AuditService
from src.auth.constants import Role
from src.auth.models import LoginAttempt, RefreshToken, User
from src.auth.security import (
    hash_password,
    needs_rehash,
    verify_password,
)
from src.auth.tokens import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from src.common.clock import now
from src.common.logging import get_logger
from src.common.security.audit_schemas import AuditAction
from src.config import Settings, get_settings
from src.exceptions import (
    AccountLockedError,
    AuthenticationError,
    ConflictError,
    NotFoundError,
)

log = get_logger(__name__)

#: Verified against when the email is unknown, so the timing of a failed
#: login does not reveal whether the account exists. Generated once per
#: process at import time.
_DECOY_HASH: str | None = None


def _decoy_hash() -> str:
    global _DECOY_HASH
    if _DECOY_HASH is None:
        _DECOY_HASH = hash_password(uuid.uuid4().hex + "Aa1!")
    return _DECOY_HASH


class AuthService:
    def __init__(self, session: Session, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.audit = AuditService(session)

    # ── Login ────────────────────────────────────────────────────────

    def authenticate(
        self,
        email: str,
        password: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[User, str, str, int]:
        """Verify credentials and issue tokens.

        Returns ``(user, access_token, refresh_token, access_ttl_seconds)``.
        """
        normalised_email = email.strip().lower()
        self._enforce_rate(normalised_email, ip_address)

        user = self.session.execute(
            select(User).where(User.email == normalised_email)
        ).scalar_one_or_none()

        if user is None:
            # Burn the same time a real verification would take.
            verify_password(password, _decoy_hash())
            self._record_attempt(normalised_email, False, ip_address, user_agent, "unknown_email")
            raise AuthenticationError("Incorrect email or password.")

        if user.locked_until and user.locked_until > now():
            self._record_attempt(normalised_email, False, ip_address, user_agent, "locked")
            remaining = int((user.locked_until - now()).total_seconds() / 60) + 1
            raise AccountLockedError(
                f"Account is locked after repeated failed attempts. "
                f"Try again in about {remaining} minute(s)."
            )

        if not verify_password(password, user.password_hash):
            user.failed_login_count += 1
            if user.failed_login_count >= self.settings.login_max_attempts:
                user.locked_until = now() + timedelta(minutes=self.settings.login_lockout_minutes)
                log.warning(
                    "Account %s locked for %d minutes after %d failed attempts",
                    normalised_email,
                    self.settings.login_lockout_minutes,
                    user.failed_login_count,
                )
            self._record_attempt(normalised_email, False, ip_address, user_agent, "bad_password")
            raise AuthenticationError("Incorrect email or password.")

        if not user.is_active:
            # Same message as a bad password: whether an account exists
            # but is disabled is not information a caller needs.
            self._record_attempt(normalised_email, False, ip_address, user_agent, "inactive")
            raise AuthenticationError("Incorrect email or password.")

        # ── Success ──
        user.failed_login_count = 0
        user.locked_until = None
        user.last_login_at = now()

        # Transparently upgrade a hash made with weaker parameters, so
        # raising the Argon2 cost does not require a password reset.
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
            log.info("Upgraded password hash parameters for %s", normalised_email)

        access_token, ttl = create_access_token(str(user.id), user.role, user.email)
        refresh_token, jti, refresh_ttl = create_refresh_token(str(user.id))
        self._store_refresh(user, jti, refresh_ttl, ip_address, user_agent)

        self._record_attempt(normalised_email, True, ip_address, user_agent, None)
        self.audit.record(
            AuditAction.LOGIN_SUCCEEDED,
            actor_id=str(user.id),
            actor_email=user.email,
            actor_role=user.role,
            ip_address=ip_address,
            user_agent=user_agent,
            summary=f"{user.email} signed in",
        )
        return user, access_token, refresh_token, ttl

    # ── Refresh ──────────────────────────────────────────────────────

    def refresh(
        self,
        refresh_token: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[User, str, str, int]:
        """Rotate a refresh token, detecting reuse.

        The role is re-read from the database here rather than taken from
        the token. That is what makes a role change take effect: the
        access token embeds the role for fast authorisation, and this is
        the point at which a changed role propagates.
        """
        claims = decode_token(refresh_token, "refresh")
        jti = claims["jti"]

        stored = self.session.execute(
            select(RefreshToken).where(RefreshToken.jti == jti)
        ).scalar_one_or_none()

        if stored is None:
            raise AuthenticationError("Unrecognised refresh token.")
        if stored.revoked_at is not None:
            raise AuthenticationError("This session has been revoked. Sign in again.")

        if stored.used_at is not None:
            # Token reuse: either a replay or a stolen credential. Revoke
            # the whole family — logging the real user out is the correct
            # response to a credential known to be compromised.
            log.error(
                "Refresh token reuse detected for user %s (jti %s) — revoking "
                "every active session for that user.",
                stored.user_id,
                jti,
            )
            self.revoke_all_for_user(str(stored.user_id))
            raise AuthenticationError(
                "This refresh token has already been used. All sessions have "
                "been signed out as a precaution."
            )

        if stored.expires_at <= now():
            raise AuthenticationError("Refresh token has expired. Sign in again.")

        user = self.session.get(User, stored.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Account is no longer active.")

        access_token, ttl = create_access_token(str(user.id), user.role, user.email)
        new_token, new_jti, refresh_ttl = create_refresh_token(str(user.id))

        stored.used_at = now()
        stored.replaced_by_jti = new_jti
        self._store_refresh(user, new_jti, refresh_ttl, ip_address, user_agent)

        self.audit.record(
            AuditAction.TOKEN_REFRESHED,
            actor_id=str(user.id),
            actor_email=user.email,
            actor_role=user.role,
            ip_address=ip_address,
            summary=f"{user.email} refreshed their session",
        )
        return user, access_token, new_token, ttl

    # ── Logout ───────────────────────────────────────────────────────

    def logout(self, refresh_token: str | None, user: User | None = None) -> None:
        """Revoke the presented refresh token.

        Server-side revocation is why refresh tokens are stored at all. A
        JWT with no server record cannot be revoked, and an unrevokable
        long-lived credential is not acceptable.
        """
        if refresh_token:
            try:
                claims = decode_token(refresh_token, "refresh")
                stored = self.session.execute(
                    select(RefreshToken).where(RefreshToken.jti == claims["jti"])
                ).scalar_one_or_none()
                if stored and stored.revoked_at is None:
                    stored.revoked_at = now()
            except AuthenticationError:
                # Logging out with an already-invalid token is not an
                # error — the desired end state is reached either way.
                pass

        if user is not None:
            self.audit.record(
                AuditAction.LOGOUT,
                actor_id=str(user.id),
                actor_email=user.email,
                actor_role=user.role,
                summary=f"{user.email} signed out",
            )

    def revoke_all_for_user(self, user_id: str) -> int:
        """Revoke every active refresh token for one user."""
        tokens = (
            self.session.execute(
                select(RefreshToken).where(
                    RefreshToken.user_id == uuid.UUID(user_id),
                    RefreshToken.revoked_at.is_(None),
                )
            )
            .scalars()
            .all()
        )
        for token in tokens:
            token.revoked_at = now()
        self.session.flush()
        return len(tokens)

    # ── User management ──────────────────────────────────────────────

    def create_user(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        role: Role | str = Role.VIEWER,
        actor: User | None = None,
    ) -> User:
        normalised_email = email.strip().lower()
        existing = self.session.execute(
            select(User).where(User.email == normalised_email)
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError(f"A user with email {normalised_email} already exists.")

        user = User(
            email=normalised_email,
            full_name=full_name.strip(),
            password_hash=hash_password(password),
            role=str(role),
            is_active=True,
            password_changed_at=now(),
        )
        self.session.add(user)
        self.session.flush()

        self.audit.record(
            AuditAction.USER_CREATED,
            actor_id=str(actor.id) if actor else None,
            actor_email=actor.email if actor else "system",
            actor_role=actor.role if actor else None,
            resource_type="user",
            resource_id=str(user.id),
            payload={"email": user.email, "role": user.role},
            summary=f"Created user {user.email} with role {user.role}",
        )
        return user

    def change_role(self, user_id: str, role: Role | str, actor: User) -> User:
        user = self.session.get(User, uuid.UUID(user_id))
        if user is None:
            raise NotFoundError("User", user_id)

        previous = user.role
        user.role = str(role)
        # The existing access token still carries the old role until it
        # expires. Revoking refresh tokens bounds the window to the access
        # token's TTL instead of the refresh token's.
        self.revoke_all_for_user(user_id)

        self.audit.record(
            AuditAction.USER_ROLE_CHANGED,
            actor_id=str(actor.id),
            actor_email=actor.email,
            actor_role=actor.role,
            resource_type="user",
            resource_id=user_id,
            payload={"from": previous, "to": user.role},
            summary=f"Changed {user.email} from {previous} to {user.role}",
        )
        return user

    # ── Internals ────────────────────────────────────────────────────

    def _store_refresh(
        self,
        user: User,
        jti: str,
        ttl_seconds: int,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        self.session.add(
            RefreshToken(
                user_id=user.id,
                jti=jti,
                expires_at=now() + timedelta(seconds=ttl_seconds),
                ip_address=ip_address,
                user_agent=(user_agent or "")[:300] or None,
            )
        )
        self.session.flush()

    def _record_attempt(
        self,
        email: str,
        succeeded: bool,
        ip_address: str | None,
        user_agent: str | None,
        failure_reason: str | None,
    ) -> None:
        self.session.add(
            LoginAttempt(
                email=email,
                succeeded=succeeded,
                ip_address=ip_address,
                user_agent=(user_agent or "")[:300] or None,
                failure_reason=failure_reason,
            )
        )
        if not succeeded:
            self.audit.record(
                AuditAction.LOGIN_FAILED,
                actor_email=email,
                ip_address=ip_address,
                user_agent=user_agent,
                payload={"reason": failure_reason},
                summary=f"Failed sign-in for {email} ({failure_reason})",
            )
        self.session.flush()

    def _enforce_rate(self, email: str, ip_address: str | None) -> None:
        """Block when recent failures exceed the limit, by email or by IP."""
        window_start = now() - timedelta(minutes=self.settings.login_lockout_minutes)
        limit = self.settings.login_max_attempts

        by_email = int(
            self.session.execute(
                select(func.count())
                .select_from(LoginAttempt)
                .where(
                    LoginAttempt.email == email,
                    LoginAttempt.succeeded.is_(False),
                    LoginAttempt.created_at >= window_start,
                )
            ).scalar_one()
        )
        if by_email >= limit * 2:
            raise AccountLockedError(
                "Too many failed sign-in attempts for this account. "
                f"Try again in {self.settings.login_lockout_minutes} minutes."
            )

        if ip_address:
            by_ip = int(
                self.session.execute(
                    select(func.count())
                    .select_from(LoginAttempt)
                    .where(
                        LoginAttempt.ip_address == ip_address,
                        LoginAttempt.succeeded.is_(False),
                        LoginAttempt.created_at >= window_start,
                    )
                ).scalar_one()
            )
            # A more generous IP limit than the per-email one: several
            # people legitimately share an office NAT address.
            if by_ip >= limit * 4:
                raise AccountLockedError(
                    "Too many failed sign-in attempts from this address. "
                    f"Try again in {self.settings.login_lockout_minutes} minutes."
                )
