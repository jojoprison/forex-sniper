from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from django.urls import resolve

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse

logger = logging.getLogger("api.requests")


class RequestResponseLoggingMiddleware:
    """Простое логирование HTTP-запросов и ответов.

    Оставлено как утилитарный middleware-шаблон по мотивам старого проекта.
    По умолчанию не подключено в MIDDLEWARE, чтобы не менять поведение
    приложения без явной необходимости.
    """

    def __init__(self, get_response) -> None:  # type: ignore[no-untyped-def]
        self.get_response = get_response
        self.logger = logger

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Логируем запрос
        url_name = resolve(request.path_info).url_name
        method = request.method
        path = request.get_full_path()
        ip = request.META.get("REMOTE_ADDR")

        body = None
        if method in ["POST", "PUT", "PATCH"]:
            try:
                if request.content_type == "application/json":
                    body = json.loads(request.body)
                else:
                    body = request.POST.dict()
            except Exception:  # noqa: BLE001
                pass

        self.logger.info(
            "%s %s (url=%s, ip=%s, body=%s)",
            method,
            path,
            url_name,
            ip,
            body,
        )

        # Обрабатываем запрос
        response = self.get_response(request)

        # Логируем ответ (ограниченно)
        status_code = getattr(response, "status_code", 500)
        response_body = None
        if hasattr(response, "content") and status_code != 500:
            try:
                if response.get("Content-Type", "").startswith(
                    "application/json",
                ):
                    parsed = json.loads(response.content)
                    if isinstance(parsed, dict) and len(str(parsed)) > 1000:
                        keys = ["status", "code", "message", "error"]
                        response_body = {"truncated_for_logs": True}
                        response_body.update(
                            {k: v for k, v in parsed.items() if k in keys},
                        )
                    else:
                        response_body = parsed
            except Exception:  # noqa: BLE001
                pass

        self.logger.info(
            "response %s %s -> %s body=%s",
            method,
            path,
            status_code,
            response_body,
        )
        return response
