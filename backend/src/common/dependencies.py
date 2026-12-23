"""Dependencies every module needs: settings, a session, request context.

These are domain-agnostic by construction. Anything that knows what a
user or a document *is* belongs in that domain's ``dependencies.py``
instead.

এখানে শুধু সেইসব dependency যেগুলোর কোনো domain-জ্ঞান নেই।
"""

from __future__ import annotations

from ipaddress import ip_address
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.database import get_db_session

log = get_logger(__name__)


# ── Settings and session ──────────────────────────────────────────────


def settings_dep() -> Settings:
    return get_settings()


SettingsDep = Annotated[Settings, Depends(settings_dep)]
DbDep = Annotated[Session, Depends(get_db_session)]


# ── Request context ───────────────────────────────────────────────────

# ── Request context ───────────────────────────────────────────────────


def client_ip(request: Request) -> str | None:
    """Best-effort client address, **validated as an IP address**.

    ``X-Forwarded-For`` is honoured because the service runs behind nginx
    in the shipped deployment. Note the trust assumption: the header is
    client-controlled unless a trusted proxy overwrites it, so the value
    is used for rate limiting and audit context — never for authorisation.

    The validation is not cosmetic. The address is stored in a Postgres
    ``inet`` column, which rejects anything that is not an IP, and the
    header is attacker-controlled. Without this check, a request carrying
    ``X-Forwarded-For: garbage`` makes the audit INSERT fail, which rolls
    back the login it was recording — turning one malformed header into a
    denial of service on authentication. An unparseable value therefore
    becomes ``None`` rather than reaching the database.

    এই যাচাইটা জরুরি: ঠিকানাটা Postgres-এর `inet` কলামে যায়, আর header-টা
    আক্রমণকারী নিজেই পাঠাতে পারে। যাচাই না করলে একটা ভুল header পাঠিয়েই
    প্রতিটা login ব্যর্থ করে দেওয়া সম্ভব — কারণ audit INSERT ভেঙে গেলে
    পুরো transaction rollback হয়।
    """
    candidate: str | None = None

    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # Left-most entry is the originating client; the rest are proxies.
        candidate = forwarded.split(",")[0].strip()
    elif request.client:
        candidate = request.client.host

    if not candidate:
        return None

    try:
        # Normalises as well as validates: "::ffff:127.0.0.1" and
        # "010.1.1.1" become their canonical forms, so the same client
        # cannot occupy two rate-limit buckets.
        return str(ip_address(candidate))
    except ValueError:
        log.debug("Discarding unparseable client address %r", candidate[:64])
        return None


def user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")
