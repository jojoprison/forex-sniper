# Trading API — Архитектура

## Как работает приложение (простыми словами)

### Общая идея

Приложение получает данные о ценах валютных пар (EURUSD, USDJPY) из cTrader API, анализирует их и находит важные уровни цен (поддержка и сопротивление). Эти данные передаются на фронтенд двумя способами:

1. **REST API** — когда пользователь открывает страницу, фронтенд загружает историю (последние свечи и уровни)
2. **WebSocket** — после загрузки фронтенд подключается к WebSocket и получает обновления в реальном времени

### Путь данных: откуда что берётся

```
cTrader Open API (JSON WebSocket, порт 5035)
      │
      ├──▶ [ИСТОРИЧЕСКИЕ] fetch_historical_candles()
      │         │
      │         ▼
      │    21 день M1 свечей (до 30K свечей)
      │         │
      │         ▼
      │    Сохраняет в PostgreSQL
      │
      └──▶ [LIVE] subscribe_live()
                  │
                  ▼
            Новая свеча каждую минуту
                  │
                  ├──▶ Сохраняет в PostgreSQL
                  │
                  └──▶ Запускает алгоритм уровней
                              │
                              ▼
                        Находит экстремумы (±60 свечей)
                              │
                              ▼
                        Публикует событие в Redis
                              │
                              ▼
                        WebSocket отправляет на фронтенд
```

### Что происходит когда пользователь открывает страницу

1. **Фронтенд делает GET запрос** на `/api/v1/trading/candles/?symbol=EURUSD`
   - Получает последние 100-1000 свечей (OHLCV данные)
   - Рисует график

2. **Фронтенд делает GET запрос** на `/api/v1/trading/levels/?symbol=EURUSD&is_active=true`
   - Получает активные уровни поддержки/сопротивления
   - Рисует горизонтальные линии на графике

3. **Фронтенд подключается к WebSocket** `ws://host/ws/trading/EURUSD/`
   - Сразу получает `snapshot` (последние данные)
   - Держит соединение открытым для получения обновлений

### Что происходит в реальном времени

Когда приходит новая свеча от cTrader (каждую минуту):

1. **CTraderClient** получает `SPOT_EVENT` через WebSocket
2. **Парсит** trendbar данные (OHLCV)
3. **Сохраняет** свечу в базу данных
4. **Проверяет** — это экстремум? (выше/ниже 60 соседних свечей)
5. **Если да** — создаёт новый уровень
6. **Проверяет** — пробит ли какой-то существующий уровень?
7. **Публикует событие** в Redis Pub/Sub
8. **WebSocket Consumer** получает событие из Redis
9. **Отправляет JSON** всем подключённым клиентам

### Что видит пользователь на фронте

**График со свечами:**
- Каждая свеча = 1 минута
- Формат: open, high, low, close, volume
- Новые свечи появляются автоматически (через WebSocket)

**Уровни на графике:**
- Красные линии = Resistance (сопротивление, цена часто отбивается вниз)
- Зелёные линии = Support (поддержка, цена часто отбивается вверх)
- Сплошные = активные уровни
- Пунктирные = пробитые уровни (ещё видны 30 минут после пробоя)

### Жизненный цикл уровня

```
1. СОЗДАНИЕ
   Цена достигла максимума, который выше всех свечей ±60 минут
   → Создаётся уровень resistance
   → is_active = true
   → Фронтенд рисует красную линию

2. СУЩЕСТВОВАНИЕ  
   Цена колеблется, но не пробивает уровень
   → Уровень остаётся активным
   → Линия на графике не меняется

3. ПРОБОЙ
   Цена превысила уровень resistance
   → broken_at = текущее время
   → is_active = true (ещё 30 минут)
   → Фронтенд делает линию пунктирной

4. ДЕАКТИВАЦИЯ
   Прошло 30 минут после пробоя
   → is_active = false
   → Фронтенд может скрыть линию или оставить тусклой
```

### WebSocket: что приходит и когда

**При подключении (сразу):**
```json
{
  "type": "snapshot",
  "candles": [/* последние 100 свечей */],
  "levels": [/* активные уровни */]
}
```

**Каждую минуту (новая свеча):**
```json
{
  "type": "candle",
  "data": {
    "timestamp": "2024-01-15T10:31:00Z",
    "open": "1.08770",
    "high": "1.08785",
    "low": "1.08765",
    "close": "1.08780",
    "volume": 890
  }
}
```

**Когда создан/пробит уровень:**
```json
{
  "type": "level",
  "data": {
    "action": "created",  // или "broken" или "deactivated"
    "level_type": "resistance",
    "price": "1.08900",
    "is_active": true
  }
}
```

### Что делать на фронтенде

**Инициализация:**
```javascript
// 1. Загрузить историю
const candles = await fetch('/api/v1/trading/candles/?symbol=EURUSD&limit=500');
const levels = await fetch('/api/v1/trading/levels/?symbol=EURUSD&is_active=true');

// 2. Отрисовать график
chart.setData(candles);
chart.addLevels(levels);

// 3. Подключить WebSocket
const ws = new WebSocket('ws://host/ws/trading/EURUSD/');
```

**Обработка WebSocket:**
```javascript
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  
  switch (msg.type) {
    case 'snapshot':
      // Можно обновить данные если нужно
      break;
      
    case 'candle':
      // Добавить свечу справа на графике
      chart.addCandle(msg.data);
      break;
      
    case 'level':
      if (msg.data.action === 'created') {
        // Нарисовать новую линию
        chart.addLevel(msg.data);
      } else if (msg.data.action === 'broken') {
        // Сделать линию пунктирной
        chart.updateLevel(msg.data.price, { dashed: true });
      } else if (msg.data.action === 'deactivated') {
        // Скрыть или сделать тусклой
        chart.hideLevel(msg.data.price);
      }
      break;
  }
};
```

**Поддержание соединения:**
```javascript
// Ping каждые 30 секунд чтобы соединение не закрылось
setInterval(() => {
  if (ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'ping' }));
  }
}, 30000);

// Автоматическое переподключение
ws.onclose = () => {
  setTimeout(() => reconnect(), 5000);
};
```

---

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
│  cTrader    │────▶│ CTraderClient│────▶│ CandleService│────▶│  PostgreSQL │
│  WebSocket  │     │  (JSON API) │     │             │     │   Candle    │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐     ┌─────────────┐
                    │ LevelService│────▶│   Level     │
                    │             │     │   model     │
                    └─────────────┘     └─────────────┘
```

**CTraderClient методы:**
- `fetch_historical_candles()` — загружает до 21 дня M1 свечей (~30K)
- `subscribe_live()` — подписывается на live данные (каждую минуту)

**Celery Tasks:**
- `sync_historical_data` — вызывает `fetch_historical_candles()` для каждого символа
- `recalculate_levels` — пересчитывает уровни поддержки/сопротивления
- `start_live_feed` — запускает `subscribe_live()` для live данных

---

### 2. Live данные (real-time)

```
┌─────────────┐     ┌─────────────────────────────────────────────────────┐
│  cTrader    │     │                   Django API                         │
│  WebSocket  │────▶│  CTraderClient → handle_candle_received() →          │
│  (WSS:5035) │     │  → LevelService → EventPublisher → Redis Pub/Sub     │
└─────────────┘     └───────────────────────────┬─────────────────────────┘
                                                │
                                                ▼
                    ┌─────────────┐     ┌─────────────┐
                    │  WebSocket  │────▶│   Frontend  │
                    │  Consumer   │     │   (JSON)    │
                    └─────────────┘     └─────────────┘
```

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
| `ctrader.py` | JSON WebSocket клиент cTrader Open API |
| `candles.py` | Работа со свечами (OHLCV) |
| `levels.py` | Алгоритм уровней поддержки/сопротивления |

### События (`api/trading/events/`)

| Файл | Назначение |
|------|------------|
| `types.py` | Pydantic модели событий |
| `publisher.py` | Публикация в Redis + сохранение в БД |
| `handlers.py` | Обработчики событий |

---

## Интеграция с cTrader Open API

### Архитектура подключения

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        CTraderClient                                     │
│                   (api/trading/services/ctrader.py)                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────┐   │
│  │   connect()  │───▶│ _auth_app()  │───▶│ _auth_account()          │   │
│  │   WSS:5035   │    │ payloadType  │    │ payloadType 2102         │   │
│  │              │    │    2100      │    │                          │   │
│  └──────────────┘    └──────────────┘    └──────────────────────────┘   │
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │                    ИСТОРИЧЕСКИЕ ДАННЫЕ                              │ │
│  │  fetch_historical_candles() → ProtoOAGetTrendbarsReq (2137)        │ │
│  │  - До 21 дня M1 свечей за запрос                                   │ │
│  │  - ~30,000 свечей                                                   │ │
│  │  - Сохраняет в PostgreSQL через CandleService                      │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │                       LIVE ДАННЫЕ                                   │ │
│  │  subscribe_live() →                                                 │ │
│  │    1. ProtoOASubscribeSpotsReq (2127) — подписка на котировки      │ │
│  │    2. ProtoOASubscribeLiveTrendbarReq (2135) — подписка на свечи   │ │
│  │    3. _listen_live_events() — слушает SPOT_EVENT (2126)            │ │
│  │  - Новая свеча каждую минуту                                        │ │
│  │  - Вызывает handle_candle_received()                                │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Протокол cTrader Open API

| Payload Type | Сообщение | Описание |
|--------------|-----------|----------|
| 2100 | `ProtoOAApplicationAuthReq` | Авторизация приложения |
| 2101 | `ProtoOAApplicationAuthRes` | Ответ авторизации приложения |
| 2102 | `ProtoOAAccountAuthReq` | Авторизация аккаунта |
| 2103 | `ProtoOAAccountAuthRes` | Ответ авторизации аккаунта |
| 2114 | `ProtoOASymbolsListReq` | Запрос списка символов |
| 2115 | `ProtoOASymbolsListRes` | Ответ со списком символов |
| 2127 | `ProtoOASubscribeSpotsReq` | Подписка на котировки |
| 2135 | `ProtoOASubscribeLiveTrendbarReq` | Подписка на live свечи |
| 2137 | `ProtoOAGetTrendbarsReq` | Запрос исторических свечей |
| 2138 | `ProtoOAGetTrendbarsRes` | Ответ с историческими свечами |
| 2126 | `ProtoOASpotEvent` | Событие новой котировки/свечи |
| 51 | `Heartbeat` | Поддержание соединения |

### Формат данных свечей (Trendbar)

cTrader возвращает свечи в относительном формате:

```python
{
    "utcTimestampInMinutes": 29234567,  # Время в минутах UTC
    "low": 108500,                       # Минимум × 100000
    "deltaOpen": 15,                     # open = low + deltaOpen
    "deltaHigh": 45,                     # high = low + deltaHigh
    "deltaClose": 30,                    # close = low + deltaClose
    "volume": 1250
}
```

Преобразование в реальные цены:
```python
open_price = (low + deltaOpen) / 100000  # 1.08515
high_price = (low + deltaHigh) / 100000  # 1.08545
low_price = low / 100000                  # 1.08500
close_price = (low + deltaClose) / 100000 # 1.08530
```

### Частота обновлений

| Режим | Частота | Описание |
|-------|---------|----------|
| **Historical** | Один раз | При запуске `sync_historical_data` task |
| **Live M1** | Каждую минуту | Новая свеча по закрытию минуты |
| **Heartbeat** | Каждые 30 сек | Для поддержания WebSocket соединения |

### Режимы работы

**С credentials (production):**
```
CTRADER_CLIENT_ID=xxx
CTRADER_CLIENT_SECRET=xxx
CTRADER_ACCESS_TOKEN=xxx
CTRADER_ACCOUNT_ID=xxx
CTRADER_HOST_TYPE=demo  # или live
```
→ CTraderClient подключается к cTrader WebSocket и получает реальные данные

**Без credentials (development):**
```
CTRADER_CLIENT_ID=
CTRADER_CLIENT_SECRET=
CTRADER_ACCESS_TOKEN=
CTRADER_ACCOUNT_ID=
```
→ CTraderClient генерирует mock данные для разработки/тестирования

### Как запустить получение данных

**1. Загрузить историю (Celery task):**
```bash
docker compose exec api python -c "
from api.trading.tasks import sync_historical_data
sync_historical_data.delay()
"
```

**2. Запустить live feed (Celery task):**
```bash
docker compose exec api python -c "
from api.trading.tasks import start_live_feed
start_live_feed.delay()
"
```

**3. Автоматически по расписанию:**
- `sync_historical_data` — каждый час
- `start_live_feed` — при старте приложения

> 📖 Подробнее о настройке cTrader credentials: [docs/CTRADER_SETUP.md](CTRADER_SETUP.md)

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

## Масштабирование и расширение

### Как добавить новый символ (валютную пару)

1. **Добавить в cTrader client:**
   ```python
   # api/trading/services/ctrader.py
   SYMBOLS = ["EURUSD", "USDJPY", "GBPUSD"]  # добавить сюда
   ```

2. **Celery автоматически начнёт загружать данные** для нового символа

3. **Frontend может подключиться** к новому WebSocket:
   ```javascript
   const ws = new WebSocket('ws://host/ws/trading/GBPUSD/');
   ```

---

### Как изменить параметры алгоритма уровней

```python
# api/trading/services/levels.py

LOOKBACK_PERIODS = 60      # ±60 свечей для поиска экстремума
BREAKOUT_CONTINUATION = 30  # 30 минут после пробоя
```

Изменить эти константы → перезапустить Docker → новые уровни будут строиться по новым правилам.

---

### Как добавить новый тип события

1. **Создать событие:**
   ```python
   # api/trading/events/types.py
   class MyNewEvent(BaseEvent):
       source: str = "my_service"
       custom_field: str
   ```

2. **Опубликовать:**
   ```python
   # в любом месте кода
   from api.trading.events.publisher import EventPublisher
   
   publisher = EventPublisher()
   await publisher.publish(MyNewEvent(custom_field="value"))
   ```

3. **Обработать в WebSocket:**
   ```python
   # api/trading/consumers.py — добавить в handle_event()
   ```

---

### Как добавить новый REST endpoint

1. **Создать ViewSet:**
   ```python
   # api/trading/views.py
   class MyViewSet(GenericViewSet):
       @action(detail=False, methods=["get"])
       def my_action(self, request):
           return Response({"data": "value"})
   ```

2. **Зарегистрировать в urls:**
   ```python
   # api/trading/urls.py
   router.register("my-endpoint", MyViewSet, basename="my-endpoint")
   ```

---

### Как добавить новую Celery задачу

1. **Создать task:**
   ```python
   # api/trading/tasks.py
   @shared_task(bind=True, queue="trading")
   def my_task(self):
       # логика
       pass
   ```

2. **Добавить в расписание:**
   ```python
   # tasks/celery_schedule.py
   beat_schedule["my-task"] = {
       "task": "api.trading.tasks.my_task",
       "schedule": crontab(minute="*/5"),  # каждые 5 минут
   }
   ```

---

### Как добавить новую модель

1. **Создать модель:**
   ```python
   # api/trading/models.py
   class MyModel(models.Model):
       name = models.CharField(max_length=100)
       # ...
   ```

2. **Создать миграцию:**
   ```bash
   docker compose exec api python manage.py makemigrations
   docker compose exec api python manage.py migrate
   ```

3. **Зарегистрировать в admin:**
   ```python
   # api/trading/admin.py
   @admin.register(MyModel)
   class MyModelAdmin(admin.ModelAdmin):
       list_display = ["name"]
   ```

---

### Горизонтальное масштабирование

| Компонент | Как масштабировать |
|-----------|-------------------|
| **API** | Запустить несколько контейнеров за load balancer |
| **WebSocket** | Все инстансы подключены к Redis Pub/Sub — данные синхронизируются автоматически |
| **Celery** | Запустить несколько workers с разными очередями |
| **PostgreSQL** | Read replicas для тяжёлых запросов |
| **Redis** | Redis Cluster для высокой доступности |

---

### Что удалить если не нужно

| Если не нужно | Что удалить |
|---------------|-------------|
| **Уровни поддержки/сопротивления** | Убрать вызов `LevelService` из `candles.py` |
| **WebSocket** | Убрать `channels` из `INSTALLED_APPS`, удалить `consumers.py` |
| **Celery tasks** | Закомментировать в `celery_schedule.py` |
| **Какой-то символ** | Убрать из `SYMBOLS` в `ctrader.py` |

---

## Интеграция с Telegram ботом

API интегрирован с Telegram ботом для отправки уведомлений администраторам.

### Архитектура связки

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Django API    │────▶│  notify_admins  │────▶│  Telegram Bot   │
│  (views.py)     │     │  (sync wrapper) │     │   API           │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                               │
                               ▼
                        ┌─────────────────┐
                        │  Admin Users    │
                        │  (TELEGRAM_     │
                        │   ADMIN_IDS)    │
                        └─────────────────┘
```

### Компоненты

| Компонент | Файл | Описание |
|-----------|------|----------|
| `notify_admins` | `bot/utils/notifications.py` | Async отправка сообщений всем админам |
| `notify_admins_sync` | `bot/utils/notifications.py` | Sync обёртка для Django views |
| `get_admin_ids` | `bot/utils/admin.py` | Получение списка ID из env |

### События с уведомлениями

| Событие | Endpoint | Сообщение |
|---------|----------|-----------|
| Seed данных | `POST /api/v1/trading/health/seed/` | 🌱 Seed: test data created |
| Cleanup данных | `DELETE /api/v1/trading/health/cleanup/` | 🧹 Cleanup: data deleted |

### Конфигурация

```bash
# .env
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_ADMIN_IDS=123456789,987654321
```

> 📖 Подробнее о боте: [docs/BOT.md](BOT.md)

---

## Документация

| Файл | Описание |
|------|----------|
| `docs/FRONTEND_API.md` | Подробная документация API для frontend |
| `docs/CTRADER_SETUP.md` | Гайд по получению cTrader credentials |
| `docs/BOT.md` | Документация Telegram бота |
| `docs/ARCHITECTURE.md` | Этот файл |
| `/docs/` (URL) | Swagger UI |
| `/redoc/` (URL) | ReDoc |
| `/admin/` (URL) | Django Admin (русский интерфейс) |
