# Forex Sniper — Trading API

[🇷🇺 Русский](#русский) | [🇬🇧 English](#english)

---

# Русский

Backend для получения OHLCV данных из cTrader Open API, построения уровней поддержки/сопротивления и передачи данных через HTTP и WebSocket.

## 🚀 Быстрый старт

### 1. Настроить окружение

Скопируй файл конфигурации:

```bash
cp .env.example .env
```

### 2. Запустить Docker

```bash
make upb
```

### 3. Проверить что всё работает

Команда `make smoke` автоматически создаёт тестовые данные, проверяет API и WebSocket, затем очищает данные:

```bash
make smoke
```

> 💡 Если хочешь потестировать вручную — смотри раздел [Ручное тестирование](#-ручное-тестирование) ниже.

---

## 📮 Postman

Импортируй коллекцию для тестирования API:

1. Открой файл: **[docs/postman_collection.json](docs/postman_collection.json)**
2. Postman → Import → выбери файл
3. Переменная `base_url` по умолчанию `http://localhost:8017`
4. Изменить URL: Edit Collection → Variables → `base_url`

---

## 📚 Документация

| Ссылка | Описание |
|--------|----------|
| <a href="http://localhost:8017/docs/" target="_blank">Swagger UI</a> | Классическая дока — Swagger |
| <a href="http://localhost:8017/redoc/" target="_blank">ReDoc</a> | Альтернативная дока — ReDoc |
| <a href="http://localhost:8017/admin/" target="_blank">Admin</a> | Админка (логин: `admin`, пароль: `admin`) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Архитектура системы |
| [docs/FRONTEND_API.md](docs/FRONTEND_API.md) | Гайд для frontend разработчика |

> 🔐 Данные для входа в админку берутся из `.env`. По умолчанию: логин `admin`, пароль `admin`. Измени перед деплоем!

---

## 🔗 API Endpoints

### REST API (исторические данные)

| Метод | URL | Описание |
|-------|-----|----------|
| GET | `/api/v1/trading/symbols/` | Список символов |
| GET | `/api/v1/trading/candles/?symbol=EURUSD` | Свечи OHLCV |
| GET | `/api/v1/trading/levels/?symbol=EURUSD` | Уровни |
| GET | `/api/v1/trading/health/check/` | Health check |
| POST | `/api/v1/trading/health/seed/` | Создать тестовые данные |
| DELETE | `/api/v1/trading/health/cleanup/` | Удалить тестовые данные |

### WebSocket (live данные)

```
ws://localhost:8017/ws/trading/{symbol}/
```

**Сообщения:**
- `snapshot` — при подключении (свечи + уровни)
- `candle` — новая свеча
- `level` — создан/пробит/деактивирован уровень
- `pong` — ответ на ping

---

## 🧪 Ручное тестирование

Всё что делает `make smoke` можно сделать вручную:

**Создать тестовые данные:**
```bash
curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"EURUSD","count":100}'

curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"USDJPY","count":100}'
```

**Проверить API:**
```bash
curl http://localhost:8017/api/v1/trading/candles/?symbol=EURUSD
curl http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD
curl http://localhost:8017/api/v1/trading/symbols/
```

**Подключить WebSocket:**
```javascript
const ws = new WebSocket('ws://localhost:8017/ws/trading/EURUSD/');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

## ⏰ Тестирование Celery задач

Celery автоматически выполняет задачи по расписанию:

| Задача | Частота | Описание |
|--------|---------|----------|
| `sync_historical_data` | Каждый час | Загрузка 50000 свечей |
| `recalculate_levels` | Каждые 5 мин | Пересчёт уровней (±60 периодов) |
| `start_live_feed` | Каждый час | Запуск live данных |

**Ручной запуск задач (для теста):**

```bash
# Загрузить 50000 mock свечей для EURUSD и USDJPY
docker compose exec api python -c "
from api.trading.tasks import sync_historical_data
print(sync_historical_data())
"

# Пересчитать уровни поддержки/сопротивления
docker compose exec api python -c "
from api.trading.tasks import recalculate_levels
print(recalculate_levels())
"
```

**Проверить логи Celery:**

```bash
# Логи worker (выполнение задач)
docker compose logs celery --tail=50 -f

# Логи scheduler (расписание)
docker compose logs celery-beat --tail=50 -f
```

**Проверить результат:**

```bash
# Количество свечей
curl -s "http://localhost:8017/api/v1/trading/symbols/" | jq

# Уровни для EURUSD
curl -s "http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD&is_active=true&limit=5" | jq
```

---

## 📁 Структура проекта

```
api/
├── trading/
│   ├── models.py          # Candle, Level, EventLog
│   ├── views.py           # REST API
│   ├── consumers.py       # WebSocket
│   ├── tasks.py           # Celery tasks
│   └── services/
│       ├── ctrader.py     # cTrader API client
│       ├── candles.py     # Работа со свечами
│       └── levels.py      # Алгоритм уровней
docs/
├── ARCHITECTURE.md        # Архитектура
├── FRONTEND_API.md        # API для frontend
└── postman_collection.json # Postman коллекция
```

---

## ⚙️ Конфигурация

### Основные переменные (.env)

| Переменная | Описание |
|------------|----------|
| `API_PORT` | Порт API (default: 8017) |
| `CTRADER_CLIENT_ID` | cTrader OAuth client ID ([см. гайд](docs/CTRADER_SETUP.md)) |
| `CTRADER_CLIENT_SECRET` | cTrader OAuth secret ([см. гайд](docs/CTRADER_SETUP.md)) |
| `CTRADER_ACCESS_TOKEN` | Access token ([см. гайд](docs/CTRADER_SETUP.md)) |
| `CTRADER_ACCOUNT_ID` | Account ID ([см. гайд](docs/CTRADER_SETUP.md)) |

> ⚠️ **Без cTrader credentials** система работает с mock данными (случайные свечи для разработки/тестирования). Для реальных данных заполни все `CTRADER_*` переменные по [гайду](docs/CTRADER_SETUP.md).

### Команды Make

| Команда | Описание |
|---------|----------|
| `make up` | Запуск контейнеров |
| `make upb` | Запуск с пересборкой |
| `make down` | Остановка контейнеров |
| `make test` | Запуск тестов |
| `make smoke` | Smoke тесты |
| `make admin` | Создать администратора |
| `make logs` | Просмотр логов |

---

## 🤖 Telegram уведомления

Хочешь получать уведомления о событиях системы (seed/cleanup данных) в Telegram? Настрой за 2 минуты:

### Как получить свой Telegram ID

1. Запусти проект: `make upb`
2. Открой бота в Telegram (ссылка из `TELEGRAM_BOT_TOKEN`)
3. Напиши боту `/start`
4. Напиши `/id` — бот ответит твоим ID (числом, например `123456789`)

### Как подключить уведомления

Добавь свой ID в `.env`:

```bash
TELEGRAM_ADMIN_IDS=123456789
```

Для нескольких админов — через запятую:

```bash
TELEGRAM_ADMIN_IDS=123456789,987654321
```

Перезапусти проект: `make upb`

Теперь ты будешь получать уведомления:
- 🌱 При создании тестовых данных (seed)
- 🧹 При удалении данных (cleanup)

> 📖 Подробнее: [docs/BOT.md](docs/BOT.md)

---

# English

Backend for fetching OHLCV data from cTrader Open API, building support/resistance levels, and exposing data via HTTP and WebSocket.

## 🚀 Quick Start

### 1. Configure environment

Copy config file:

```bash
cp .env.example .env
```

### 2. Start Docker

```bash
make upb
```

### 3. Verify everything works

Command `make smoke` automatically creates test data, tests API and WebSocket, then cleans up:

```bash
make smoke
```

> 💡 For manual testing see [Manual Testing](#-manual-testing) section below.

---

## 📮 Postman

Import collection for API testing:

1. Open file: **[docs/postman_collection.json](docs/postman_collection.json)**
2. Postman → Import → select file
3. Variable `base_url` defaults to `http://localhost:8017`
4. Change URL: Edit Collection → Variables → `base_url`

---

## 📚 Documentation

| Link | Description |
|------|-------------|
| <a href="http://localhost:8017/docs/" target="_blank">Swagger UI</a> | Classic docs — Swagger |
| <a href="http://localhost:8017/redoc/" target="_blank">ReDoc</a> | Alternative docs — ReDoc |
| <a href="http://localhost:8017/admin/" target="_blank">Admin</a> | Admin panel (login: `admin`, password: `admin`) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture |
| [docs/FRONTEND_API.md](docs/FRONTEND_API.md) | Frontend developer guide |

> 🔐 Admin credentials from `.env`. Default: login `admin`, password `admin`. Change before deploy!

---

## 🔗 API Endpoints

### REST API (historical data)

| Method | URL | Description |
|--------|-----|-------------|
| GET | `/api/v1/trading/symbols/` | List symbols |
| GET | `/api/v1/trading/candles/?symbol=EURUSD` | OHLCV candles |
| GET | `/api/v1/trading/levels/?symbol=EURUSD` | Levels |
| GET | `/api/v1/trading/health/check/` | Health check |
| POST | `/api/v1/trading/health/seed/` | Create test data |
| DELETE | `/api/v1/trading/health/cleanup/` | Delete test data |

### WebSocket (live data)

```
ws://localhost:8017/ws/trading/{symbol}/
```

**Messages:**
- `snapshot` — on connect (candles + levels)
- `candle` — new candle
- `level` — created/broken/deactivated level
- `pong` — response to ping

---

## 🧪 Manual Testing

Everything `make smoke` does can be done manually:

**Create test data:**
```bash
curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"EURUSD","count":100}'

curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"USDJPY","count":100}'
```

**Test API:**
```bash
curl http://localhost:8017/api/v1/trading/candles/?symbol=EURUSD
curl http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD
curl http://localhost:8017/api/v1/trading/symbols/
```

**Connect WebSocket:**
```javascript
const ws = new WebSocket('ws://localhost:8017/ws/trading/EURUSD/');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

## ⏰ Testing Celery Tasks

Celery automatically runs tasks on schedule:

| Task | Frequency | Description |
|------|-----------|-------------|
| `sync_historical_data` | Every hour | Load 50000 candles |
| `recalculate_levels` | Every 5 min | Recalculate levels (±60 periods) |
| `start_live_feed` | Every hour | Start live data feed |

**Manual task execution (for testing):**

```bash
# Load 50000 mock candles for EURUSD and USDJPY
docker compose exec api python -c "
from api.trading.tasks import sync_historical_data
print(sync_historical_data())
"

# Recalculate support/resistance levels
docker compose exec api python -c "
from api.trading.tasks import recalculate_levels
print(recalculate_levels())
"
```

**Check Celery logs:**

```bash
# Worker logs (task execution)
docker compose logs celery --tail=50 -f

# Scheduler logs (schedule)
docker compose logs celery-beat --tail=50 -f
```

**Verify results:**

```bash
# Candle count
curl -s "http://localhost:8017/api/v1/trading/symbols/" | jq

# Levels for EURUSD
curl -s "http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD&is_active=true&limit=5" | jq
```

---

## ⚙️ Configuration

### Environment variables (.env)

| Variable | Description |
|----------|-------------|
| `API_PORT` | API port (default: 8017) |
| `CTRADER_CLIENT_ID` | cTrader OAuth client ID ([see guide](docs/CTRADER_SETUP.md)) |
| `CTRADER_CLIENT_SECRET` | cTrader OAuth secret ([see guide](docs/CTRADER_SETUP.md)) |
| `CTRADER_ACCESS_TOKEN` | Access token ([see guide](docs/CTRADER_SETUP.md)) |
| `CTRADER_ACCOUNT_ID` | Account ID ([see guide](docs/CTRADER_SETUP.md)) |

> ⚠️ **Without cTrader credentials** the system uses mock data (random candles for dev/testing). For real data, fill all `CTRADER_*` variables per [guide](docs/CTRADER_SETUP.md).

### Make Commands

| Command | Description |
|---------|-------------|
| `make up` | Start containers |
| `make upb` | Start with rebuild |
| `make down` | Stop containers |
| `make test` | Run tests |
| `make smoke` | Smoke tests |
| `make admin` | Create admin user |
| `make logs` | View logs |

---

## 🤖 Telegram Notifications

Want to receive system event notifications (seed/cleanup data) in Telegram? Set up in 2 minutes:

### How to get your Telegram ID

1. Start the project: `make upb`
2. Open the bot in Telegram (link from `TELEGRAM_BOT_TOKEN`)
3. Send `/start` to the bot
4. Send `/id` — the bot will reply with your ID (a number like `123456789`)

### How to enable notifications

Add your ID to `.env`:

```bash
TELEGRAM_ADMIN_IDS=123456789
```

For multiple admins — comma-separated:

```bash
TELEGRAM_ADMIN_IDS=123456789,987654321
```

Restart the project: `make upb`

Now you'll receive notifications:
- 🌱 When test data is created (seed)
- 🧹 When data is deleted (cleanup)

> 📖 More info: [docs/BOT.md](docs/BOT.md)
