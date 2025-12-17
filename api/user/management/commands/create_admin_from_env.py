from __future__ import annotations

from os import getenv

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Create or update a superuser from DJANGO_ADMIN_* environment variables."

    def handle(self, *args, **options) -> None:
        User = get_user_model()

        username = getenv("DJANGO_ADMIN_USERNAME", "admin")
        email = getenv("DJANGO_ADMIN_EMAIL", "admin@admin.com")
        password = getenv("DJANGO_ADMIN_PASSWORD", "admin")

        if not password:
            self.stderr.write(
                self.style.ERROR("DJANGO_ADMIN_PASSWORD is empty. Aborting."),
            )
            return

        with transaction.atomic():
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "is_staff": True,
                    "is_superuser": True,
                },
            )

            if not created:
                user.email = email
                user.is_staff = True
                user.is_superuser = True
                user.set_password(password)
                user.save(
                    update_fields=[
                        "email",
                        "is_staff",
                        "is_superuser",
                        "password",
                    ],
                )  # type: ignore[arg-type]
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Updated existing superuser username={user.username} from environment variables.",
                    ),
                )
                return

            user.set_password(password)
            user.save(update_fields=["password"])  # type: ignore[arg-type]
            self.stdout.write(
                self.style.SUCCESS(
                    f"Created superuser username={user.username} from environment variables.",
                ),
            )
