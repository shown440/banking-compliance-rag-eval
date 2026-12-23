"""Authentication endpoints.

The refresh token is delivered as an **HttpOnly cookie** and never in a
JSON body. JavaScript therefore cannot read it, which limits the damage
of an XSS flaw to one short-lived access token rather than a seven-day
credential.

refresh token শুধু HttpOnly cookie-তে যায়, JSON-এ কখনো নয় — তাই XSS হলেও
আক্রমণকারী সাত দিনের credential পায় না, শুধু ১৫ মিনিটের access token।
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from src.auth.constants import Role
from src.auth.dependencies import (
    CurrentUser,
    RequireAdmin,
)
from src.auth.schemas import (
    ChangeRoleRequest,
    CreateUserRequest,
    LoginRequest,
    TokenResponse,
    UserResponse,
)
from src.auth.service import AuthService
from src.common.dependencies import (
    DbDep,
    SettingsDep,
    client_ip,
    user_agent,
)
from src.config import Settings

router = APIRouter(prefix="/auth", tags=["auth"])

#: Cookie name for the refresh token.
REFRESH_COOKIE = "clauselens_refresh"


def _set_refresh_cookie(response: Response, token: str, settings: Settings) -> None:
    """Attach the refresh cookie with defensive flags.

    ``path`` is scoped to the refresh endpoint, so the cookie is not sent
    on every request to the API — it is only needed by one route, and a
    credential that travels on requests that do not need it is a
    credential with a larger attack surface than necessary.

    cookie-র path শুধু refresh endpoint — যে request-এ দরকার নেই, সেখানে
    credential পাঠানোর কোনো কারণ নেই।
    """
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=settings.refresh_token_ttl_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain or None,
        path=f"{settings.api_v1_prefix}/auth",
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in and receive an access token",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
) -> TokenResponse:
    """Verify credentials, issue an access token and a refresh cookie.

    Every outcome — wrong password, unknown email, deactivated account —
    returns the same 401 with the same message, so this endpoint cannot be
    used to discover which accounts exist.
    """
    service = AuthService(db, settings)
    user, access_token, refresh_token, ttl = service.authenticate(
        payload.email,
        payload.password,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
    )
    db.commit()

    _set_refresh_cookie(response, refresh_token, settings)
    return TokenResponse(
        access_token=access_token,
        expires_in=ttl,
        user=UserResponse.model_validate(user, from_attributes=True),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Exchange the refresh cookie for a new access token",
)
def refresh(
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
    clauselens_refresh: Annotated[str | None, Cookie()] = None,
) -> TokenResponse:
    """Rotate the refresh token and mint a new access token.

    The role is re-read from the database here, which is the point at
    which a role change actually takes effect — the access token embeds
    the role for fast authorisation, so it is only refreshed on rotation.
    """
    from src.exceptions import AuthenticationError

    if not clauselens_refresh:
        raise AuthenticationError("No refresh cookie was sent.")

    service = AuthService(db, settings)
    user, access_token, new_refresh, ttl = service.refresh(
        clauselens_refresh,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
    )
    db.commit()

    _set_refresh_cookie(response, new_refresh, settings)
    return TokenResponse(
        access_token=access_token,
        expires_in=ttl,
        user=UserResponse.model_validate(user, from_attributes=True),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out")
def logout(
    response: Response,
    db: DbDep,
    settings: SettingsDep,
    user: CurrentUser,
    clauselens_refresh: Annotated[str | None, Cookie()] = None,
) -> None:
    """Revoke the refresh token server-side and clear the cookie.

    Both halves are necessary. Clearing the cookie alone would leave a
    valid credential in the database that a copy of the token could still
    redeem.
    """
    AuthService(db, settings).logout(clauselens_refresh, user)
    db.commit()
    response.delete_cookie(
        REFRESH_COOKIE,
        path=f"{settings.api_v1_prefix}/auth",
        domain=settings.cookie_domain or None,
    )


@router.get("/me", response_model=UserResponse, summary="The signed-in user")
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user, from_attributes=True)


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user (admin only)",
)
def create_user(
    payload: CreateUserRequest,
    db: DbDep,
    settings: SettingsDep,
    admin: RequireAdmin,
) -> UserResponse:
    service = AuthService(db, settings)
    user = service.create_user(
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        role=payload.role,
        actor=admin,
    )
    db.commit()
    return UserResponse.model_validate(user, from_attributes=True)


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="List users (admin only)",
)
def list_users(db: DbDep, admin: RequireAdmin) -> list[UserResponse]:
    from sqlalchemy import select

    from src.auth.models import User

    rows = db.execute(select(User).order_by(User.created_at.desc())).scalars().all()
    return [UserResponse.model_validate(row, from_attributes=True) for row in rows]


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="Change a user's role (admin only)",
)
def change_role(
    user_id: str,
    payload: ChangeRoleRequest,
    db: DbDep,
    settings: SettingsDep,
    admin: RequireAdmin,
) -> UserResponse:
    """Change a role and sign the user out of every session.

    Revoking their refresh tokens bounds the window in which the old role
    still applies to the access token's lifetime rather than the refresh
    token's.
    """
    service = AuthService(db, settings)
    user = service.change_role(user_id, payload.role, admin)
    db.commit()
    return UserResponse.model_validate(user, from_attributes=True)


@router.get(
    "/roles",
    summary="Available roles, least to most privileged",
)
def roles() -> dict[str, list[dict[str, str]]]:
    """Describes the role model, so the UI does not hardcode it."""
    descriptions = {
        Role.VIEWER: "Ask questions and read answers",
        Role.ANALYST: "Also ingest the corpus and run retrieval-only evaluation",
        Role.REVIEWER: "Also edit golden labels and run full, LLM-judged evaluation",
        Role.ADMIN: "Also manage users, run ablations, and read the audit trail",
    }
    return {
        "roles": [
            {"value": str(role), "label": str(role).title(), "description": text}
            for role, text in descriptions.items()
        ]
    }
