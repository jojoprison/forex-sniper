# Тестовое задание: cTrader API + Уровни поддержки/сопротивления

## Краткое описание задания

1. **Historical & Live Data**: Получение OHLCV данных по EURUSD и USDJPY (1-минутный таймфрейм, глубина 50 000 периодов) через cTrader Open API
2. **Уровни поддержки/сопротивления**: Алгоритм построения уровней с условиями пробоя
3. **API для фронтенда**: HTTP (исторические данные) + WebSocket (live данные)

---

## Анализ текущего проекта-шаблона

### Что есть (плюсы)
- ✅ Django 5.2 + DRF 3.16 + drf-spectacular (Swagger/ReDoc)
- ✅ Python 3.13 + uv (современный стек)
- ✅ Docker Compose: PostgreSQL 16, PgBouncer, Redis, RabbitMQ, Celery worker + beat
- ✅ Хорошая структура конфигурации (split-settings)
- ✅ CustomViewRouter для удобной регистрации views
- ✅ TimeStampedModel, базовая пагинация
- ✅ Aiogram для бота (уведомления админам)
- ✅ Ruff + mypy + pytest настроены

### Что нужно добавить
- ⚠️ WebSocket support (Django Channels)
- ⚠️ ASGI server (Daphne/Uvicorn) вместо/вместе с Gunicorn
- ⚠️ cTrader API клиент
- ⚠️ Новое Django app для trading данных

---

## Варианты архитектуры (выбор ниже)

### Вариант A: Modular Monolith (Рекомендуемый)
```
api/
├── trading/                    # Новый app для trading
│   ├── models.py              # Candle, SupportResistanceLevel
│   ├── serializers.py         # OHLCV, Level serializers
│   ├── views.py               # REST API endpoints
│   ├── consumers.py           # WebSocket consumers
│   ├── services/              # Бизнес-логика
│   │   ├── ctrader_client.py  # cTrader API client
│   │   ├── candle_service.py  # Работа со свечами
│   │   └── levels_service.py  # Алгоритм уровней
│   ├── tasks.py               # Celery tasks
│   └── routing.py             # WebSocket routing
```

**Плюсы:**
- Вписывается в текущую структуру проекта
- Простота понимания и поддержки
- Стандартный Django подход
- Легко масштабировать на микросервисы потом

**Минусы:**
- Весь код в одном процессе

---

### Вариант B: Service Layer Pattern
```
api/
├── trading/
│   ├── domain/                # Доменные модели (Pydantic)
│   │   ├── candle.py
│   │   └── level.py
│   ├── infrastructure/        # Внешние интеграции
│   │   └── ctrader/
│   ├── application/           # Use cases / Services
│   │   ├── fetch_historical.py
│   │   └── calculate_levels.py
│   ├── presentation/          # API layer
│   │   ├── rest/
│   │   └── websocket/
│   └── persistence/           # Repositories
```

**Плюсы:**
- Чистая архитектура, разделение ответственности
- Легко тестировать каждый слой отдельно

**Минусы:**
- Overkill для тестового задания
- Больше boilerplate
- Не совсем Django-way

---

### Вариант C: Event-Driven (Pub/Sub)
```
api/
├── trading/
│   ├── events.py              # CandleReceived, LevelUpdated
│   ├── handlers.py            # Event handlers
│   ├── publishers.py          # Redis Pub/Sub publishers
│   └── subscribers.py         # WebSocket subscribers
```

**Плюсы:**
- Идеально для real-time данных
- Масштабируемость

**Минусы:**
- Сложнее отладка
- Больше инфраструктуры

---

## Рекомендация: Вариант A (Modular Monolith)

Для тестового задания и показа CTO-потенциала рекомендую **Вариант A** с элементами из B:
- Простая, понятная структура
- Service layer для бизнес-логики (но без over-engineering)
- Легко читается, легко масштабируется
- Показывает понимание SOLID без фанатизма

---

## План реализации (после выбора архитектуры)

### Фаза 1: Подготовка инфраструктуры
- [ ] Добавить Django Channels + channels-redis
- [ ] Настроить ASGI (uvicorn) для WebSocket
- [ ] Обновить docker-compose.yaml
- [ ] Создать app `api/trading/`

### Фаза 2: cTrader API интеграция
- [ ] Исследовать cTrader Open API документацию
- [ ] Создать cTrader client (async)
- [ ] Реализовать получение исторических данных (50K свечей)
- [ ] Реализовать подписку на live данные

### Фаза 3: Модели и хранение
- [ ] Модель Candle (symbol, timestamp, O, H, L, C, V)
- [ ] Модель SupportResistanceLevel
- [ ] Миграции
- [ ] Индексы для быстрых запросов

### Фаза 4: Алгоритм уровней поддержки/сопротивления
- [ ] Реализовать алгоритм поиска экстремумов (±60 периодов)
- [ ] Логика пробоя уровня (+30 минут продолжения)
- [ ] Unit тесты для алгоритма

### Фаза 5: REST API (Historical Data)
- [ ] GET /api/v1/trading/candles/ - с фильтрами, пагинацией
- [ ] GET /api/v1/trading/levels/ - уровни по символу
- [ ] Swagger/ReDoc документация
- [ ] Фильтры: symbol, from_time, to_time, limit

### Фаза 6: WebSocket API (Live Data)
- [ ] WS /ws/trading/live/{symbol}/
- [ ] Формат сообщений JSON
- [ ] Автоматическое обновление уровней

### Фаза 7: Celery Tasks
- [ ] Task: синхронизация исторических данных
- [ ] Task: пересчёт уровней
- [ ] Beat schedule для периодического обновления

### Фаза 8: Документация для Frontend
- [ ] Инструкция подключения к API
- [ ] Примеры запросов (curl, Postman)
- [ ] WebSocket протокол
- [ ] JSON схемы ответов

### Фаза 9: Финальная полировка
- [ ] Rate limiting
- [ ] Error handling
- [ ] Логирование
- [ ] README обновление

---

## Структура JSON ответов (предварительно)

### GET /api/v1/trading/candles/
```json
{
  "count": 50000,
  "next": "...",
  "previous": null,
  "results": [
    {
      "symbol": "EURUSD",
      "timestamp": "2024-01-15T10:30:00Z",
      "open": 1.08765,
      "high": 1.08780,
      "low": 1.08750,
      "close": 1.08770,
      "volume": 1250
    }
  ]
}
```

### GET /api/v1/trading/levels/
```json
{
  "symbol": "EURUSD",
  "levels": [
    {
      "type": "resistance",
      "price": 1.08900,
      "formed_at": "2024-01-15T09:00:00Z",
      "broken_at": null,
      "is_active": true
    }
  ]
}
```

### WebSocket message
```json
{
  "type": "candle",
  "data": {
    "symbol": "EURUSD",
    "timestamp": "2024-01-15T10:31:00Z",
    "open": 1.08770,
    "high": 1.08785,
    "low": 1.08765,
    "close": 1.08780,
    "volume": 890
  }
}
```

---

## Технический стек (финальный)

| Компонент | Технология |
|-----------|------------|
| Python | 3.13 |
| Web Framework | Django 5.2 + DRF 3.16 |
| WebSocket | Django Channels 4.x |
| ASGI Server | Uvicorn |
| Database | PostgreSQL 16 |
| Cache/Broker | Redis |
| Task Queue | Celery 5.x |
| API Docs | drf-spectacular (Swagger/ReDoc) |
| Package Manager | uv |
| Container | Docker Compose |

---

## Заметки

- **cTrader Open API**: нужно изучить документацию, скорее всего это gRPC/Protobuf
- **50K свечей**: ~35 дней 1-минутных данных, стоит хранить в БД
- **Real-time**: нужен persistent WebSocket connection к cTrader
