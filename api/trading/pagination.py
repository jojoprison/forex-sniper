from __future__ import annotations

from rest_framework.pagination import CursorPagination, PageNumberPagination


class CandleCursorPagination(CursorPagination):
    """Cursor-based пагинация для свечей (эффективна для больших объёмов)."""

    page_size = 100
    page_size_query_param = "limit"
    max_page_size = 1000
    ordering = "-timestamp"
    cursor_query_param = "cursor"


class LevelPagination(PageNumberPagination):
    """Page-based пагинация для уровней."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200
