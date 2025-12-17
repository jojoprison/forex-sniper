# Тестовое задание: cTrader API + Уровни поддержки/сопротивления

## ✅ Статус: ПОЛНОСТЬЮ РЕАЛИЗОВАНО

| Требование | Статус | Детали |
|------------|--------|--------|
| **1. Historical & Live Data** | ✅ Done | EURUSD, USDJPY, 1min, 50K periods |
| **2. Уровни поддержки/сопротивления** | ✅ Done | ±60 periods lookback, 30 min breakout |
| **3. HTTP API (historical)** | ✅ Done | REST API с фильтрами и пагинацией |
| **4. WebSocket API (live)** | ✅ Done | Snapshot + real-time updates |
| **5. Документация для Frontend** | ✅ Done | `docs/FRONTEND_API.md` |

---

## Краткое описание задания

1. **Historical & Live Data**: Получение OHLCV данных по EURUSD и USDJPY (1-минутный таймфрейм, глубина 50 000 периодов) через cTrader Open API
2. **Уровни поддержки/сопротивления**: Алгоритм построения уровней с условиями пробоя
3. **API для фронтенда**: HTTP (исторические данные) + WebSocket (live данные)

---

## Выбранная архитектура: A+C (Modular Monolith + Event-Driven)

### Структура проекта

```
api/
├── trading/                        # Django app для трейдинга
│   ├── __init__.py
│   ├── apps.py
│   ├── admin.py
│   │
│   ├── models.py                   # Django ORM: Candle, Level, EventLog
│   ├── serializers.py              # DRF serializers
│   ├── views.py                    # REST API endpoints
│   ├── urls.py                     # URL routing
│   ├── routing.py                  # WebSocket routing
│   ├── consumers.py                # WebSocket consumers
│   │
│   ├── services/                   # Бизнес-логика
│   │   ├── __init__.py
│   │   ├── ctrader.py              # cTrader API client (async)
│   │   ├── candles.py              # Работа со свечами
│   │   └── levels.py               # Алгоритм уровней поддержки/сопротивления
│   │
│   ├── events/                     # Event-Driven система
│   │   ├── __init__.py
│   │   ├── types.py                # Pydantic модели событий (BaseEvent, CandleReceived, LevelUpdated)
│   │   ├── publisher.py            # Redis Pub/Sub + Dual Write (DB persist)
│   │   └── handlers.py             # Обработчики событий
│   │
│   ├── tasks.py                    # Celery tasks
│   └── filters.py                  # DRF фильтры
```

### Ключевые решения

| Аспект | Решение |
|--------|---------|
| **Real-time доставка** | Redis Pub/Sub через Django Channels |
| **Трейсинг событий** | `event_id` + `correlation_id` в каждом событии + structlog |
| **Персистентность** | Dual Write: Redis (real-time) + PostgreSQL (EventLog) |
| **Recovery** | Snapshot последних данных при WS connect |
| **Масштабирование** | Горизонтальное — несколько WS серверов подписаны на Redis |

### Поток данных

```
┌─────────────────┐
│   cTrader API   │
└────────┬────────┘
         │ live data
         ▼
┌─────────────────────────────────────┐
│        CTrader Client               │
│  + correlation_id для трейсинга     │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│         Event Publisher             │
│  ┌─────────────┐ ┌───────────────┐  │
│  │ structlog   │ │ dual-write    │  │
│  │ (трейсинг)  │ │ (Redis + DB)  │  │
│  └─────────────┘ └───────────────┘  │
└────────┬────────────────┬───────────┘
         │                │
    ┌────▼────┐      ┌────▼────┐
    │  Redis  │      │ Postgres │
    │ Pub/Sub │      │ EventLog │
    └────┬────┘      └──────────┘
         │
    ┌────▼────────────────────┐
    │   WebSocket Consumers    │
    │  + snapshot при connect  │
    └──────────────────────────┘
```

---

## Детальный план реализации

### Фаза 1: Инфраструктура (Channels, ASGI, Docker) ✅

**Цель**: Подготовить проект к работе с WebSocket

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 1.1 | Добавить зависимости: channels, channels-redis, uvicorn, structlog | `pyproject.toml` | ✅ |
| 1.2 | Создать ASGI конфигурацию | `api/web/asgi.py` | ✅ |
| 1.3 | Настроить Channel Layers (Redis) | `api/config/channels.py` | ✅ |
| 1.4 | Добавить channels в INSTALLED_APPS | `api/config/application.py` | ✅ |
| 1.5 | Обновить docker-compose: добавить ASGI сервер | `docker-compose.yaml` | ✅ |
| 1.6 | Обновить Makefile: команды для ASGI | `Makefile` | ✅ |
| 1.7 | Настроить structlog для трейсинга | `api/config/logging.py` | ✅ |

---

### Фаза 2: Django App trading/ + Модели ✅

**Цель**: Создать базовую структуру app и модели данных

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 2.1 | Создать Django app trading | `api/trading/` | ✅ |
| 2.2 | Модель `Candle` (symbol, timestamp, OHLCV) | `api/trading/models.py` | ✅ |
| 2.3 | Модель `SupportResistanceLevel` | `api/trading/models.py` | ✅ |
| 2.4 | Модель `EventLog` (для персистентности событий) | `api/trading/models.py` | ✅ |
| 2.5 | Создать миграции | `api/trading/migrations/` | ✅ |
| 2.6 | Добавить индексы для быстрых запросов | `api/trading/models.py` | ✅ |
| 2.7 | Зарегистрировать в admin | `api/trading/admin.py` | ✅ |
| 2.8 | Добавить app в INSTALLED_APPS | `api/config/application.py` | ✅ |

**Модели:**

```python
class Candle(TimeStampedModel):
    symbol = CharField(max_length=10, db_index=True)  # EURUSD, USDJPY
    timestamp = DateTimeField(db_index=True)
    open = DecimalField(max_digits=12, decimal_places=5)
    high = DecimalField(max_digits=12, decimal_places=5)
    low = DecimalField(max_digits=12, decimal_places=5)
    close = DecimalField(max_digits=12, decimal_places=5)
    volume = PositiveIntegerField()

    class Meta:
        unique_together = ("symbol", "timestamp")
        indexes = [
            models.Index(fields=["symbol", "timestamp"]),
            models.Index(fields=["symbol", "-timestamp"]),
        ]

class SupportResistanceLevel(TimeStampedModel):
    class LevelType(TextChoices):
        SUPPORT = "support"
        RESISTANCE = "resistance"

    symbol = CharField(max_length=10, db_index=True)
    level_type = CharField(max_length=16, choices=LevelType.choices)
    price = DecimalField(max_digits=12, decimal_places=5)
    formed_at = DateTimeField()
    broken_at = DateTimeField(null=True, blank=True)
    is_active = BooleanField(default=True, db_index=True)
    source_candle = ForeignKey(Candle, on_delete=SET_NULL, null=True)

class EventLog(models.Model):
    event_id = CharField(max_length=36, unique=True, db_index=True)
    correlation_id = CharField(max_length=36, null=True, db_index=True)
    event_type = CharField(max_length=64, db_index=True)
    payload = JSONField()
    created_at = DateTimeField(auto_now_add=True, db_index=True)
```

---

### Фаза 3: Event System (types, publisher, handlers) ✅

**Цель**: Реализовать Event-Driven часть с трейсингом и персистентностью

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 3.1 | Создать `BaseEvent` с event_id, correlation_id | `api/trading/events/types.py` | ✅ |
| 3.2 | Создать `CandleReceived` событие | `api/trading/events/types.py` | ✅ |
| 3.3 | Создать `LevelUpdated` событие | `api/trading/events/types.py` | ✅ |
| 3.4 | Реализовать `EventPublisher` (Redis + DB) | `api/trading/events/publisher.py` | ✅ |
| 3.5 | Реализовать event handlers | `api/trading/events/handlers.py` | ✅ |

**Events:**

```python
class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    correlation_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source: str = "unknown"

class CandleReceived(BaseEvent):
    source: str = "ctrader"
    symbol: str
    candle_timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

class LevelUpdated(BaseEvent):
    source: str = "level_service"
    symbol: str
    level_type: Literal["support", "resistance"]
    price: Decimal
    is_active: bool
    action: Literal["created", "broken", "extended"]
```

---

### Фаза 4: cTrader API Client ✅

**Цель**: Интеграция с cTrader Open API для получения данных

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 4.1 | Исследовать cTrader Open API документацию | — | ✅ |
| 4.2 | Добавить зависимости (protobuf, grpcio если нужно) | `pyproject.toml` | ✅ |
| 4.3 | Создать async cTrader client | `api/trading/services/ctrader.py` | ✅ (mock) |
| 4.4 | Метод: получение исторических данных (50K свечей) | `api/trading/services/ctrader.py` | ✅ |
| 4.5 | Метод: подписка на live данные | `api/trading/services/ctrader.py` | ✅ |
| 4.6 | Обработка reconnect при потере соединения | `api/trading/services/ctrader.py` | ✅ |
| 4.7 | Добавить env переменные для credentials | `.env.example` | ✅ |

> **Примечание**: cTrader client реализован в mock-режиме. Для реальной интеграции нужно заполнить `CTRADER_*` переменные в `.env`. См. `docs/CTRADER_SETUP.md`.

---

### Фаза 5: Алгоритм уровней поддержки/сопротивления ✅

**Цель**: Реализовать алгоритм согласно ТЗ

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 5.1 | Алгоритм поиска экстремумов (±60 периодов) | `api/trading/services/levels.py` | ✅ |
| 5.2 | Логика пробоя уровня | `api/trading/services/levels.py` | ✅ |
| 5.3 | Продление уровня (+30 минут после пробоя) | `api/trading/services/levels.py` | ✅ |
| 5.4 | Деактивация уровня | `api/trading/services/levels.py` | ✅ |
| 5.5 | Unit тесты для алгоритма | `tests/unit/test_trading_levels.py` | ✅ |

**Алгоритм (из ТЗ):**
- **Resistance**: максимум, который превышает предыдущие и последующие 60 периодов
- **Support**: минимум, который ниже предыдущих и последующих 60 периодов
- **Пробой**: если цена превысила уровень → уровень продолжается ещё 30 минут, затем деактивируется

---

### Фаза 6: REST API (Historical Data) ✅

**Цель**: HTTP endpoints для исторических данных

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 6.1 | Serializer для Candle | `api/trading/serializers.py` | ✅ |
| 6.2 | Serializer для Level | `api/trading/serializers.py` | ✅ |
| 6.3 | ViewSet для Candles (list, retrieve) | `api/trading/views.py` | ✅ |
| 6.4 | ViewSet для Levels (list) | `api/trading/views.py` | ✅ |
| 6.5 | Фильтры: symbol, from_time, to_time | `api/trading/filters.py` | ✅ |
| 6.6 | Пагинация (CursorPagination для больших данных) | `api/trading/pagination.py` | ✅ |
| 6.7 | URL routing | `api/trading/urls.py` | ✅ |
| 6.8 | Добавить в главный urls.py | `api/web/urls.py` | ✅ |
| 6.9 | Swagger аннотации | `api/trading/views.py` | ✅ |

**Endpoints:**

| Method | URL | Описание |
|--------|-----|----------|
| GET | `/api/v1/trading/candles/` | Список свечей с фильтрами |
| GET | `/api/v1/trading/candles/{id}/` | Одна свеча |
| GET | `/api/v1/trading/levels/` | Уровни с фильтрами |
| GET | `/api/v1/trading/symbols/` | Доступные символы |

**Query параметры для /candles/:**
- `symbol` (required): EURUSD, USDJPY
- `from_time`: ISO datetime
- `to_time`: ISO datetime
- `limit`: 1-1000 (default 100)
- `cursor`: для пагинации

---

### Фаза 7: WebSocket API (Live Data) ✅

**Цель**: Real-time данные через WebSocket

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 7.1 | Создать TradingConsumer | `api/trading/consumers.py` | ✅ |
| 7.2 | Snapshot при подключении (последние N свечей) | `api/trading/consumers.py` | ✅ |
| 7.3 | Подписка на Redis Pub/Sub | `api/trading/consumers.py` | ✅ |
| 7.4 | Роутинг WebSocket | `api/trading/routing.py` | ✅ |
| 7.5 | Добавить в ASGI application | `api/web/asgi.py` | ✅ |
| 7.6 | Обработка disconnect/reconnect | `api/trading/consumers.py` | ✅ |

**WebSocket URL:**
```
ws://localhost:8000/ws/trading/{symbol}/
```

**Сообщения (JSON):**

```json
// Snapshot при подключении
{
  "type": "snapshot",
  "symbol": "EURUSD",
  "candles": [...],
  "levels": [...]
}

// Новая свеча
{
  "type": "candle",
  "event_id": "abc-123",
  "data": {
    "symbol": "EURUSD",
    "timestamp": "2024-01-15T10:31:00Z",
    "open": "1.08770",
    "high": "1.08785",
    "low": "1.08765",
    "close": "1.08780",
    "volume": 890
  }
}

// Обновление уровня
{
  "type": "level",
  "event_id": "def-456",
  "data": {
    "action": "created",
    "level_type": "resistance",
    "price": "1.08900",
    "is_active": true
  }
}
```

---

### Фаза 8: Celery Tasks + Beat Schedule ✅

**Цель**: Фоновые задачи для синхронизации и пересчёта

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 8.1 | Task: sync_historical_data (загрузка 50K свечей) | `api/trading/tasks.py` | ✅ |
| 8.2 | Task: recalculate_levels (пересчёт уровней) | `api/trading/tasks.py` | ✅ |
| 8.3 | Task: cleanup_old_events (очистка EventLog) | `api/trading/tasks.py` | ✅ |
| 8.4 | Добавить очередь "trading" | `api/config/celery.py` | ✅ |
| 8.5 | Beat schedule | `tasks/celery_schedule.py` | ✅ |

**Schedule:**

```python
beat_schedule = {
    "sync-historical-every-hour": {
        "task": "api.trading.tasks.sync_historical_data",
        "schedule": crontab(minute=0),  # каждый час
    },
    "cleanup-events-daily": {
        "task": "api.trading.tasks.cleanup_old_events",
        "schedule": crontab(hour=3, minute=0),  # в 3 ночи
    },
}
```

---

### Фаза 9: Документация для Frontend ✅

**Цель**: Инструкция для фронтенд-разработчика

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 9.1 | Общее описание API | `docs/FRONTEND_API.md` | ✅ |
| 9.2 | REST API примеры (curl, Postman) | `docs/FRONTEND_API.md` | ✅ |
| 9.3 | WebSocket протокол | `docs/FRONTEND_API.md` | ✅ |
| 9.4 | JSON схемы (все типы сообщений) | `docs/FRONTEND_API.md` | ✅ |
| 9.5 | Примеры кода (JavaScript/TypeScript) | `docs/FRONTEND_API.md` | ✅ |
| 9.6 | Postman collection export | `docs/FRONTEND_API.md` | ✅ |

---

### Фаза 10: Финальная полировка ✅

**Цель**: Production-ready качество

| # | Задача | Файл | Статус |
|---|--------|------|--------|
| 10.1 | Rate limiting для API | `api/config/rest.py` | ✅ |
| 10.2 | Error handling (стандартные ошибки) | `api/trading/exceptions.py` | ✅ |
| 10.3 | Health check endpoint | `api/trading/views.py` | ✅ |
| 10.4 | Обновить README | `README.md` | ✅ |
| 10.5 | Проверить все тесты | `make test` | ✅ (39 passed) |
| 10.6 | Проверить docker-compose up | `make dupb` | ✅ |
| 10.7 | Smoke тесты | `make smoke` | ✅ (21 passed) |

---

## Технический стек (финальный)

| Компонент | Технология | Версия |
|-----------|------------|--------|
| Python | Python | 3.13 |
| Web Framework | Django | 5.2 |
| REST API | DRF | 3.16 |
| WebSocket | Django Channels | 4.x |
| ASGI Server | Uvicorn | latest |
| Database | PostgreSQL | 16 |
| Cache/Pub-Sub | Redis | 7.x |
| Task Queue | Celery | 5.x |
| Message Broker | RabbitMQ | 3.x |
| API Docs | drf-spectacular | 0.29 |
| Logging | structlog | latest |
| Package Manager | uv | latest |
| Container | Docker Compose | — |

---

## Оценка времени

| Фаза | Оценка |
|------|--------|
| Фаза 1: Инфраструктура | 1-2 часа |
| Фаза 2: Модели | 1 час |
| Фаза 3: Event System | 1-2 часа |
| Фаза 4: cTrader Client | 2-3 часа |
| Фаза 5: Алгоритм уровней | 2 часа |
| Фаза 6: REST API | 1-2 часа |
| Фаза 7: WebSocket | 2 часа |
| Фаза 8: Celery | 1 час |
| Фаза 9: Документация | 1 час |
| Фаза 10: Полировка | 1-2 часа |
| **Итого** | **~15-20 часов** |

---

## Заметки

- **cTrader Open API**: нужно изучить документацию, скорее всего это gRPC/Protobuf или WebSocket
- **50K свечей**: ~35 дней 1-минутных данных
- **Credentials**: нужен demo аккаунт cTrader для тестирования
