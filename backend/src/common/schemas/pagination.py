"""Page envelope and page parameters.

Models only. Anything that *computes* a page belongs in the service that
runs the query, not here.
"""

from __future__ import annotations

from pydantic import Field

from src.common.schemas.base import _Request, _Response
from src.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE


class PageMeta(_Response):
    total: int
    page: int
    page_size: int
    total_pages: int


class PaginationQuery(_Request):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
