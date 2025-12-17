# Trading API — Архитектура

## Обзор системы

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                 │
│                    (React, Vue, etc.)                           │
└───────────────────────────┬─────────────────────────────────────┘
                            │
            ┌───────────────┴───────────────┐
            │                               │
            ▼                               ▼
    ┌───────────────┐               ┌───────────────┐
    │   REST API    │               │   WebSocket   │
    │  (historical) │               │    (live)     │
    │  GET /candles │               │  /ws/trading/ │
    │  GET /levels  │               │   snapshot +  │
    │  GET /symbols │               │   updates     │
    └───────┬───────┘               └───────┬───────┘
            │                               │
            └───────────────┬───────────────┘
                            │
                            ▼
    ┌─────────────────────────────────────────────────────────────┐
    │                      DJANGO API                              │
    │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
    │  │   Views     │  │  Consumers  │  │      Services       │  │
    │  │  (DRF)      │  │ (Channels)  │  │  candles, levels,   │  │
    │  │             │  │             │  │  ctrader            │  │
    │  └─────────────┘  └─────────────┘  └─────────────────────┘  │
    └───────────────────────────┬─────────────────────────────────┘
                                │
            ┌───────────────────┼───────────────────┐
            │                   │                   │
            ▼                   ▼                   ▼
    ┌───────────────┐   ┌───────────────┐   ┌───────────────┐
    │  PostgreSQL   │   │    Redis      │   │   RabbitMQ    │
    │   (данные)    │   │  (cache/pub)  │   │   (Celery)    │
    └───────────────┘   └───────────────┘   └───────────────┘
```

---

## Поток данных

### 1. Загрузка исторических данных

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  cTrader    │────▶│   Celery    │────▶│   Service   │────▶│  PostgreSQL │
│    API      │     │    Task     │     │  candles.py │     │   Candle    │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐     ┌─────────────┐
                    │   Service   │────▶│   Level     │
                    │  levels.py  │     │   model     │
                    └─────────────┘     └─────────────┘
```

**Celery Tasks:**
- `sync_historical_data` — загружает 50K свечей для EURUSD и USDJPY
- `recalculate_levels` — пересчитывает уровни поддержки/сопротивления
- Запускаются автоматически по расписанию (каждый час)

---

### 2. Live данные (real-time)

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  cTrader    │────▶│   Event     │────▶│    Redis    │────▶│  WebSocket  │
│    API      │     │  Publisher  │     │   Pub/Sub   │     │  Consumer   │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                           │                                       │
                           ▼                                       ▼
                    ┌─────────────┐                         ┌─────────────┐
                    │  PostgreSQL │                         │   Frontend  │
                    │  EventLog   │                         │   (JSON)    │
                    └─────────────┘                         └─────────────┘
```

**Event Types:**
- `CandleReceived` — новая минутная свеча
- `LevelUpdated` — создан/пробит/деактивирован уровень

---

## Компоненты

### Django Apps

| App | Описание | Файлы |
|-----|----------|-------|
| `api.trading` | Торговая логика | models, views, consumers, services |
| `api.web` | URL routing, ASGI | urls.py, asgi.py |
| `api.config` | Настройки Django | settings, celery, channels |

### Сервисы (`api/trading/services/`)

| Сервис | Назначение |
|--------|------------|
| `ctrader.py` | Клиент cTrader Open API (загрузка данных) |
| `candles.py` | Работа со свечами (OHLCV) |
| `levels.py` | Алгоритм уровней поддержки/сопротивления |

### События (`api/trading/events/`)

| Файл | Назначение |
|------|------------|
| `types.py` | Pydantic модели событий |
| `publisher.py` | Публикация в Redis + сохранение в БД |
| `handlers.py` | Обработчики событий |

---

## Алгоритм уровней

### Resistance (сопротивление)
- Находим максимум свечи
- Проверяем что он выше всех свечей ±60 периодов
- Если да → создаём уровень

### Support (поддержка)
- Находим минимум свечи
- Проверяем что он ниже всех свечей ±60 периодов
- Если да → создаём уровень

### Пробой уровня
1. Цена превысила уровень resistance (или ниже support)
2. Устанавливается `broken_at` = текущее время
3. Уровень остаётся активным ещё 30 минут
4. После 30 минут → `is_active = false`

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   Price ───────────────────●─────────────────────────────────   │
│                           /│\                                   │
│   Resistance ═══════════/══╪══════════════╗                     │
│                        /   │              ║ (30 min)            │
│                       /    │              ╚══════════ inactive  │
│                      /     │                                    │
│                     /   broken_at                               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## API для Frontend

### REST API (исторические данные)

| Endpoint | Метод | Описание |
|----------|-------|----------|
| `/api/v1/trading/symbols/` | GET | Список доступных символов |
| `/api/v1/trading/candles/?symbol=EURUSD` | GET | Свечи OHLCV |
| `/api/v1/trading/levels/?symbol=EURUSD` | GET | Уровни поддержки/сопротивления |
| `/api/v1/trading/health/check/` | GET | Health check |

**Фильтры для `/candles/`:**
- `symbol` (required): EURUSD, USDJPY
- `from_time`: ISO datetime
- `to_time`: ISO datetime
- `limit`: 1-1000

**Фильтры для `/levels/`:**
- `symbol` (required)
- `level_type`: support, resistance
- `is_active`: true, false

---

### WebSocket API (live данные)

**Подключение:**
```
ws://localhost:8017/ws/trading/EURUSD/
```

**Сообщения от сервера:**

```javascript
// 1. Snapshot (при подключении)
{
  "type": "snapshot",
  "symbol": "EURUSD",
  "candles": [...],  // последние 100 свечей
  "levels": [...]    // активные уровни
}

// 2. Новая свеча
{
  "type": "candle",
  "event_id": "uuid",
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

// 3. Обновление уровня
{
  "type": "level",
  "event_id": "uuid",
  "data": {
    "action": "created",  // created | broken | deactivated
    "level_type": "resistance",
    "price": "1.08900",
    "is_active": true
  }
}
```

**Ping/Pong:**
```javascript
// Отправить
{"type": "ping"}

// Получить
{"type": "pong"}
```

---

## Как использовать

### Для Frontend разработчика

1. **Загрузить исторические данные:**
   ```javascript
   const response = await fetch('/api/v1/trading/candles/?symbol=EURUSD&limit=1000');
   const data = await response.json();
   // data.results — массив свечей
   ```

2. **Подключиться к WebSocket:**
   ```javascript
   const ws = new WebSocket('ws://localhost:8017/ws/trading/EURUSD/');
   
   ws.onmessage = (event) => {
     const msg = JSON.parse(event.data);
     
     if (msg.type === 'snapshot') {
       // Инициализация графика
       initChart(msg.candles, msg.levels);
     } else if (msg.type === 'candle') {
       // Добавить новую свечу
       addCandle(msg.data);
     } else if (msg.type === 'level') {
       // Обновить уровень
       updateLevel(msg.data);
     }
   };
   ```

3. **Отрисовать уровни:**
   - Resistance → красная горизонтальная линия
   - Support → зелёная горизонтальная линия
   - `is_active: true` → сплошная линия
   - `broken_at != null` → пунктирная линия

---

### Для Backend разработчика

**Запуск:**
```bash
make dupb          # Docker up with build
make test          # Unit + Integration тесты
make smoke         # Smoke тесты (real API)
make ddown         # Docker down
```

**Celery:**
```bash
# Worker уже запущен в Docker
# Задачи выполняются автоматически по расписанию

# Ручной запуск задачи (внутри контейнера)
docker compose exec api python -c "
from api.trading.tasks import sync_historical_data
sync_historical_data.delay()
"
```

**Структура проекта:**
```
api/
├── trading/
│   ├── models.py          # Candle, SupportResistanceLevel, EventLog
│   ├── views.py           # REST API ViewSets
│   ├── consumers.py       # WebSocket Consumer
│   ├── tasks.py           # Celery tasks
│   ├── services/
│   │   ├── ctrader.py     # cTrader API client
│   │   ├── candles.py     # Candle service
│   │   └── levels.py      # Level algorithm
│   └── events/
│       ├── types.py       # Event models
│       ├── publisher.py   # Redis pub + DB persist
│       └── handlers.py    # Event handlers
└── config/
    ├── settings.py        # Django settings
    ├── celery.py          # Celery config
    └── channels.py        # Channels config
```

---

## Конфигурация

### Переменные окружения

| Переменная | Описание | Default |
|------------|----------|---------|
| `CTRADER_CLIENT_ID` | cTrader OAuth client ID | — |
| `CTRADER_CLIENT_SECRET` | cTrader OAuth secret | — |
| `CTRADER_ACCESS_TOKEN` | Access token | — |
| `CTRADER_ACCOUNT_ID` | Account ID | — |
| `POSTGRES_HOST` | PostgreSQL host | pgbouncer |
| `REDIS_URL` | Redis URL | redis://redis:6379/0 |

### Порты

| Сервис | Порт |
|--------|------|
| API (HTTP + WebSocket) | 8017 |
| PostgreSQL | 5432 |
| Redis | 6379 |
| RabbitMQ | 5672 |
| RabbitMQ Management | 15672 |

---

## Документация

| Файл | Описание |
|------|----------|
| `docs/FRONTEND_API.md` | Подробная документация API для frontend |
| `docs/CTRADER_SETUP.md` | Гайд по получению cTrader credentials |
| `docs/ARCHITECTURE.md` | Этот файл |
| `/docs/` (URL) | Swagger UI |
| `/redoc/` (URL) | ReDoc |
