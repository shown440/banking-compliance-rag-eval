"""Who is calling, and may they do this?

Every protected route states its requirement by picking one of the
``Require*`` annotations below. The checks are written once here instead
of being re-queried inside each handler, so a route cannot forget one and
a role change does not need a sweep through the routers.

প্রতিটা সুরক্ষিত route শুধু বলে তার কী দরকার — যাচাই এখানে একবারই লেখা।

Authorisation is **default deny**: ``require_role`` raises unless the
caller's role is at least the minimum, and there is no code path that
returns a user without having compared roles.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header

from src.auth.constants import Role, role_at_least
from src.auth.models import User
from src.auth.tokens import decode_token
from src.common.dependencies import DbDep
from src.common.logging import actor_var, get_logger
from src.exceptions import AuthenticationError, AuthorizationError

log = get_logger(__name__)


# ── Authentication ────────────────────────────────────────────────────


def _bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise AuthenticationError("Missing Authorization header.")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthenticationError("Authorization header must be 'Bearer <token>'.")
    return token.strip()


def current_user(
    db: DbDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    """Resolve the authenticated user from the access token.

    The user row is loaded rather than trusted from the token. The token's
    claims are signed and therefore authentic, but they are a snapshot:
    an account deactivated thirty seconds ago still has a valid token, and
    a deactivated account must not be able to act.

    token-এর দাবি সত্য, কিন্তু পুরোনো হতে পারে — তাই DB থেকে user পড়া হয়,
    নইলে বন্ধ করা অ্যাকাউন্টও টোকেনের মেয়াদ শেষ হওয়া পর্যন্ত কাজ করতো।
    """
    claims = decode_token(_bearer_token(authorization), "access")
    try:
        user_id = uuid.UUID(str(claims.get("sub")))
    except (TypeError, ValueError) as exc:
        raise AuthenticationError("Malformed token subject.") from exc

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("Account no longer exists.")
    if not user.is_active:
        raise AuthenticationError("Account is deactivated.")

    # Makes the actor available to every log line emitted for this request.
    actor_var.set(user.email)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def optional_user(
    db: DbDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User | None:
    """The user if authenticated, otherwise ``None``. Never raises.

    Used by endpoints that are public but behave differently when signed
    in, such as branding and health.
    """
    if not authorization:
        return None
    try:
        return current_user(db, authorization)
    except AuthenticationError:
        return None


OptionalUser = Annotated[User | None, Depends(optional_user)]


# ── Authorisation ─────────────────────────────────────────────────────


def require_role(minimum: Role):
    """Build a dependency enforcing a minimum role.

    Comparison is by privilege ORDER, not equality, so an admin
    automatically satisfies ``require_role(Role.ANALYST)``. Enumerating
    allowed roles at each call site is how a new role ends up locked out
    of endpoints it should reach.

    সমতা নয়, ক্রম অনুসারে তুলনা — তাই admin স্বয়ংক্রিয়ভাবে analyst-এর
    অধিকার পায়, আর নতুন role যোগ করলে প্রতিটা endpoint ছুঁতে হয় না।
    """

    def dependency(user: CurrentUser) -> User:
        if not role_at_least(user.role, minimum):
            raise AuthorizationError(required=str(minimum), actual=user.role)
        return user

    return dependency


RequireViewer = Annotated[User, Depends(require_role(Role.VIEWER))]
RequireAnalyst = Annotated[User, Depends(require_role(Role.ANALYST))]
RequireReviewer = Annotated[User, Depends(require_role(Role.REVIEWER))]
RequireAdmin = Annotated[User, Depends(require_role(Role.ADMIN))]
