from __future__ import annotations

from django.apps import AppConfig
from django.core.exceptions import SynchronousOnlyOperation
from django.db.utils import IntegrityError, OperationalError, ProgrammingError


class AiConfig(AppConfig):
    name = "api.ai"
    verbose_name = "AI / LLM"

    def ready(self) -> None:  # pragma: no cover - побочный сид
        # Ленивая и идемпотентная инициализация базовых моделей LLM.
        # Пропускаем в async контексте (ASGI) - данные создадутся через миграцию.
        try:
            from .models import LLMModel, LLMProvider

            defaults = [
                (
                    LLMProvider.OPENROUTER,
                    "google/gemini-2.5-flash-image",
                    "Gemini 2.5 Flash Image (OpenRouter)",
                    True,
                ),
                (
                    LLMProvider.OPENROUTER,
                    "black-forest-labs/flux.2-pro",
                    "FLUX.2 Pro (image)",
                    True,
                ),
                (
                    LLMProvider.OPENROUTER,
                    "black-forest-labs/flux.2-flex",
                    "FLUX.2 Flex (image)",
                    True,
                ),
                (
                    LLMProvider.GEMINI,
                    "google/gemini-2.5-flash-image",
                    "Gemini 2.5 Flash Image",
                    True,
                ),
                (
                    LLMProvider.GEMINI,
                    "google/gemini-2.5-flash-image-preview",
                    "Gemini 2.5 Flash Image Preview",
                    True,
                ),
            ]

            for provider, code, title, is_image in defaults:
                # code уникален, поэтому ищем только по нему, а provider/прочее кладём в defaults.
                # Если запись уже есть с другим provider, не трогаем provider, только можем
                # обновить заголовок/флаг is_image при желании.
                obj, created = LLMModel.objects.get_or_create(
                    code=code,
                    defaults={
                        "provider": provider,
                        "title": title,
                        "is_image": is_image,
                    },
                )
                if not created and (
                    obj.title != title or obj.is_image != is_image
                ):
                    obj.title = title
                    obj.is_image = is_image
                    obj.save(update_fields=["title", "is_image"])
        except (
            OperationalError,
            ProgrammingError,
            IntegrityError,
            SynchronousOnlyOperation,
        ):
            # Таблицы ещё не созданы, конфликт целостности, или async контекст (ASGI).
            # Сид сработает после миграций или через management command.
            return
