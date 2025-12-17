from __future__ import annotations

from django.core.management.base import BaseCommand

from api.ai.models import LLMModel, LLMProvider, LLMProviderConfig


class Command(BaseCommand):
    help = "Seed default AI models/configs (LLMModel + LLMProviderConfig) for local/dev environments."

    def handle(self, *args, **options) -> None:  # type: ignore[override]
        """Ensure we have a sane default OpenRouter image model and provider config.

        - Creates LLMModel for provider=openrouter, code="google/gemini-2.5-flash-image-preview" if missing.
        - Ensures there is an active LLMProviderConfig for OpenRouter using this model.

        Idempotent: safe to run multiple times.
        """
        target_code = "google/gemini-2.5-flash-image-preview"
        target_title = "Gemini 2.5 Flash Image Preview (OpenRouter)"

        model, _ = LLMModel.objects.get_or_create(
            code=target_code,
            defaults={
                "provider": LLMProvider.OPENROUTER,
                "title": target_title,
                "is_image": True,
            },
        )

        qs = LLMProviderConfig.objects.filter(provider=LLMProvider.OPENROUTER)

        if not qs.exists():
            cfg = LLMProviderConfig.objects.create(
                name="OpenRouter / Gemini 2.5 Flash Image Preview",
                provider=LLMProvider.OPENROUTER,
                model=model,
                temperature=0.7,
                max_tokens=1024,
                is_active=True,
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Created default OpenRouter LLMProviderConfig id={cfg.id} for model {target_code}",
                ),
            )
            return

        if qs.count() == 1:
            cfg = qs.first()
            assert cfg is not None
            if cfg.model_id != model.id or not cfg.is_active:
                cfg.model = model
                cfg.is_active = True
                cfg.save(update_fields=["model", "is_active", "updated_at"])
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Updated existing OpenRouter LLMProviderConfig id={cfg.id} to use {target_code} and marked active",
                    ),
                )
            else:
                self.stdout.write(
                    "OpenRouter LLMProviderConfig already configured; nothing to update.",
                )
            return

        # Если конфигов несколько, не трогаем их автоматически, чтобы ничего не сломать.
        self.stdout.write(
            self.style.WARNING(
                "Multiple OpenRouter LLMProviderConfig rows found; seed_ai will not modify them automatically.",
            ),
        )
