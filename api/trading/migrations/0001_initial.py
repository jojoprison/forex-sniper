from __future__ import annotations

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Candle",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("symbol", models.CharField(db_index=True, max_length=10)),
                ("timestamp", models.DateTimeField(db_index=True)),
                ("open", models.DecimalField(decimal_places=5, max_digits=12)),
                ("high", models.DecimalField(decimal_places=5, max_digits=12)),
                ("low", models.DecimalField(decimal_places=5, max_digits=12)),
                ("close", models.DecimalField(decimal_places=5, max_digits=12)),
                ("volume", models.PositiveIntegerField()),
            ],
            options={
                "verbose_name": "Candle",
                "verbose_name_plural": "Candles",
                "ordering": ["-timestamp"],
                "unique_together": {("symbol", "timestamp")},
            },
        ),
        migrations.CreateModel(
            name="EventLog",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "event_id",
                    models.CharField(db_index=True, max_length=36, unique=True),
                ),
                (
                    "correlation_id",
                    models.CharField(
                        blank=True, db_index=True, max_length=36, null=True
                    ),
                ),
                ("event_type", models.CharField(db_index=True, max_length=64)),
                ("source", models.CharField(default="unknown", max_length=64)),
                ("payload", models.JSONField()),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
            ],
            options={
                "verbose_name": "Event Log",
                "verbose_name_plural": "Event Logs",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="SupportResistanceLevel",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("symbol", models.CharField(db_index=True, max_length=10)),
                (
                    "level_type",
                    models.CharField(
                        choices=[("support", "Support"), ("resistance", "Resistance")],
                        max_length=16,
                    ),
                ),
                ("price", models.DecimalField(decimal_places=5, max_digits=12)),
                ("formed_at", models.DateTimeField()),
                ("broken_at", models.DateTimeField(blank=True, null=True)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                (
                    "source_candle",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="levels",
                        to="trading.candle",
                    ),
                ),
            ],
            options={
                "verbose_name": "Support/Resistance Level",
                "verbose_name_plural": "Support/Resistance Levels",
                "ordering": ["-formed_at"],
            },
        ),
        migrations.AddIndex(
            model_name="candle",
            index=models.Index(
                fields=["symbol", "timestamp"], name="trading_can_symbol_a1b2c3_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="candle",
            index=models.Index(
                fields=["symbol", "-timestamp"], name="trading_can_symbol_d4e5f6_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="eventlog",
            index=models.Index(
                fields=["event_type", "created_at"], name="trading_eve_event_t_g7h8i9_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="eventlog",
            index=models.Index(
                fields=["correlation_id", "created_at"],
                name="trading_eve_correla_j0k1l2_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="supportresistancelevel",
            index=models.Index(
                fields=["symbol", "is_active"], name="trading_sup_symbol_m3n4o5_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="supportresistancelevel",
            index=models.Index(
                fields=["symbol", "level_type", "is_active"],
                name="trading_sup_symbol_p6q7r8_idx",
            ),
        ),
    ]
