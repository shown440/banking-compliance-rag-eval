"""The one error shape every failure is rendered into.

Defined once, in ``common``, because a per-domain error body would let two
endpoints disagree about what a failure looks like — and a client would
then need a parser per endpoint.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from src.common.schemas.base import _Response


class ErrorBody(_Response):
    """Uniform error shape for every non-2xx response.

    The frontend branches on ``code``, never on ``message``: the message is
    for a person and may be reworded at any time, the code is a contract.
    """

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str = "-"
