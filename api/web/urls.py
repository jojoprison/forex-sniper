from __future__ import annotations

import logging
import os

import requests
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpRequest, JsonResponse
from django.shortcuts import redirect
from django.urls import include, path
from django.views.decorators.http import require_GET
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from api.config.silk import USE_SILK
from api.config.storage import (
    USE_S3_FOR_MEDIA,
    USE_S3_FOR_STATIC,
)

logger = logging.getLogger(__name__)


@require_GET
def ctrader_oauth_callback(request: HttpRequest) -> JsonResponse:
    environment = os.getenv("ENVIRONMENT")
    if environment not in ("local",) and not settings.DEBUG:
        return JsonResponse({"detail": "Not found"}, status=404)

    code = request.GET.get("code")
    if not code:
        return JsonResponse({"error": "Missing code"}, status=400)

    client_id = os.getenv("CTRADER_CLIENT_ID", "")
    client_secret = os.getenv("CTRADER_CLIENT_SECRET", "")

    if not client_id or not client_secret:
        return JsonResponse(
            {
                "error": "Missing CTRADER_CLIENT_ID / CTRADER_CLIENT_SECRET",
            },
            status=400,
        )

    redirect_uri = os.getenv(
        "CTRADER_REDIRECT_URI", request.build_absolute_uri("/callback")
    )

    try:
        token_res = requests.post(
            "https://openapi.ctrader.com/apps/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": client_id,
                "client_secret": client_secret,
            },
            timeout=15,
        )
    except requests.RequestException as exc:
        logger.exception("cTrader token exchange request failed")
        return JsonResponse({"error": str(exc)}, status=502)

    if token_res.status_code != 200:
        return JsonResponse(
            {
                "error": "Token exchange failed",
                "status_code": token_res.status_code,
                "body": token_res.text,
            },
            status=400,
        )

    token_payload = token_res.json()
    access_token = token_payload.get("access_token")
    if not access_token:
        return JsonResponse(
            {
                "error": "No access_token in response",
                "token_payload": token_payload,
            },
            status=400,
        )

    try:
        accounts_res = requests.get(
            "https://api.spotware.com/connect/tradingaccounts",
            params={"access_token": access_token},
            timeout=15,
        )
    except requests.RequestException as exc:
        logger.exception("cTrader tradingaccounts request failed")
        return JsonResponse({"error": str(exc)}, status=502)

    accounts_payload: dict[str, object]
    if accounts_res.status_code == 200:
        accounts_payload = accounts_res.json()
    else:
        accounts_payload = {
            "error": "Failed to fetch tradingaccounts",
            "status_code": accounts_res.status_code,
            "body": accounts_res.text,
        }

    host_type = os.getenv("CTRADER_HOST_TYPE", "demo").lower()
    want_live = host_type == "live"

    accounts = []
    if isinstance(accounts_payload, dict) and isinstance(accounts_payload.get("data"), list):
        accounts = accounts_payload.get("data")

    matched_account = None
    for acc in accounts:
        if isinstance(acc, dict) and acc.get("live") is want_live:
            matched_account = acc
            break
    if matched_account is None and accounts:
        matched_account = accounts[0] if isinstance(accounts[0], dict) else None

    account_id = matched_account.get("accountId") if matched_account else None

    masked_access_token = f"{access_token[:6]}...{access_token[-4:]}"
    logger.warning(
        "cTrader OAuth callback success. account_id=%s access_token=%s",
        account_id,
        masked_access_token,
    )

    env_snippet = "\n".join(
        [
            f"CTRADER_ACCESS_TOKEN={access_token}",
            f"CTRADER_ACCOUNT_ID={account_id or ''}",
        ]
    )

    return JsonResponse(
        {
            "CTRADER_ACCESS_TOKEN": access_token,
            "CTRADER_ACCOUNT_ID": account_id,
            "token_payload": token_payload,
            "accounts_payload": accounts_payload,
            "env_snippet": env_snippet,
        }
    )

_swagger_urlpatterns = [
    path(
        "api/v1/schema/",
        extend_schema(exclude=True)(SpectacularAPIView).as_view(),
        name="schema",
    ),
    path(
        "docs/",
        extend_schema(exclude=True)(SpectacularSwaggerView).as_view(
            url_name="schema",
        ),
        name="swagger-ui",
    ),
    path(
        "redoc/",
        extend_schema(exclude=True)(SpectacularRedocView).as_view(
            url_name="schema",
        ),
        name="redoc",
    ),
]

urlpatterns = [
    *_swagger_urlpatterns,
    path("callback", ctrader_oauth_callback, name="ctrader-oauth-callback"),
    path("callback/", ctrader_oauth_callback),
    path("", lambda _request: redirect("docs/"), name="home"),
    path("admin/", admin.site.urls),
    path("", include("api.user.urls")),
    path("api/v1/trading/", include("api.trading.urls")),
]

if USE_SILK:
    urlpatterns.append(path("silk/", include("silk.urls")))

if not USE_S3_FOR_STATIC:
    urlpatterns += static(
        settings.STATIC_URL,
        document_root=settings.STATIC_ROOT,
    )

if not USE_S3_FOR_MEDIA:
    logger.warning(
        "S3 is disabled, serving media files locally. Consider using S3.",
    )
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
