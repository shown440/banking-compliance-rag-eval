"""Authorisation roles and their ordering.

Roles live with the module that enforces them, so adding a role means
editing one package rather than hunting through a shared enum file.

ভূমিকা (role) যে মডিউল প্রয়োগ করে, সেখানেই থাকে।
"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    """Authorisation roles, ordered least to most privileged.

    Compare with :func:`role_at_least` rather than string equality, so a
    new role can be inserted without touching every call site.
    """

    VIEWER = "viewer"
    ANALYST = "analyst"
    REVIEWER = "reviewer"
    ADMIN = "admin"


#: Privilege ordering. Index = rank; a higher index implies every lower one.
ROLE_ORDER: tuple[Role, ...] = (Role.VIEWER, Role.ANALYST, Role.REVIEWER, Role.ADMIN)


def role_at_least(actual: Role | str, required: Role | str) -> bool:
    """True when ``actual`` is at least as privileged as ``required``."""
    order = [r.value for r in ROLE_ORDER]
    try:
        return order.index(str(actual)) >= order.index(str(required))
    except ValueError as exc:  # unknown role string
        raise ValueError(f"Unknown role in comparison: {actual!r} / {required!r}") from exc
