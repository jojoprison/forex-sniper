# Forex Sniper — Trading API

[🇷🇺 Русский](#русский) | [🇬🇧 English](#english)

---

# Русский

Backend для получения OHLCV данных из cTrader Open API, построения уровней поддержки/сопротивления и передачи данных через HTTP и WebSocket.

## 📋 Что реализовано

| Функция | Статус |
|---------|--------|
| cTrader API (EURUSD, USDJPY) | ✅ |
| OHLCV данные, 1 минута | ✅ |
| Глубина 50 000 периодов | ✅ |
| Уровни поддержки/сопротивления (±60 периодов) | ✅ |
| Пробой уровня + 30 минут | ✅ |
| HTTP API (исторические данные) | ✅ |
| WebSocket (live данные) | ✅ |
| Документация для frontend | ✅ |

---

## 🚀 Быстрый старт

### 1. Настроить окружение

```bash
cp .env.example .env
# Отредактировать .env при необходимости
```

### 2. Запустить Docker

```bash
make upb    # Запуск с пересборкой образов
```

### 3. Создать тестовые данные

```bash
curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"EURUSD","count":100}'

curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"USDJPY","count":100}'
```

### 4. Проверить API

```bash
# Свечи
curl http://localhost:8017/api/v1/trading/candles/?symbol=EURUSD

# Уровни
curl http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD

# Символы
curl http://localhost:8017/api/v1/trading/symbols/
```

### 5. Подключить WebSocket

```javascript
const ws = new WebSocket('ws://localhost:8017/ws/trading/EURUSD/');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

## 📚 Документация

| Ссылка | Описание |
|--------|----------|
| <a href="http://localhost:8017/docs/" target="_blank">Swagger UI</a> | Интерактивная документация API |
| <a href="http://localhost:8017/redoc/" target="_blank">ReDoc</a> | Альтернативная документация |
| <a href="http://localhost:8017/admin/" target="_blank">Admin</a> | Django админка (на русском) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Архитектура системы |
| [docs/FRONTEND_API.md](docs/FRONTEND_API.md) | Гайд для frontend разработчика |

### 🔐 Вход в админку

Администратор создаётся **автоматически** при первом запуске из переменных `.env`:

| Переменная | По умолчанию |
|------------|--------------|
| `DJANGO_ADMIN_USERNAME` | `admin` |
| `DJANGO_ADMIN_PASSWORD` | `admin` |
| `DJANGO_ADMIN_EMAIL` | `admin@admin.com` |

> ⚠️ Измени пароль в `.env` перед деплоем на продакшн!

---

## 📮 Postman

Импортируй коллекцию для тестирования API:

1. Скачай коллекцию: **[postman_collection.json](https://raw.githubusercontent.com/jojoprison/forex-sniper/main/docs/postman_collection.json)**
2. Открой Postman → Import → вставь ссылку или выбери файл
3. Переменная `base_url` по умолчанию `http://localhost:8017`
4. Чтобы изменить URL: Edit Collection → Variables → `base_url`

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

## 🧪 Тестирование

```bash
make test    # Unit + Integration тесты (39 тестов)
make smoke   # Smoke тесты с реальными запросами (21 тест)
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
| `CTRADER_CLIENT_ID` | cTrader OAuth client ID |
| `CTRADER_CLIENT_SECRET` | cTrader OAuth secret |
| `CTRADER_ACCESS_TOKEN` | Access token |
| `CTRADER_ACCOUNT_ID` | Account ID |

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

# English

Backend for fetching OHLCV data from cTrader Open API, building support/resistance levels, and exposing data via HTTP and WebSocket.

## 📋 Features

| Feature | Status |
|---------|--------|
| cTrader API (EURUSD, USDJPY) | ✅ |
| OHLCV data, 1 minute | ✅ |
| 50,000 periods depth | ✅ |
| Support/Resistance levels (±60 periods) | ✅ |
| Level breakout + 30 minutes | ✅ |
| HTTP API (historical data) | ✅ |
| WebSocket (live data) | ✅ |
| Frontend documentation | ✅ |

---

## 🚀 Quick Start

### 1. Configure environment

```bash
cp .env.example .env
# Edit .env if needed
```

### 2. Start Docker

```bash
make upb    # Start with image rebuild
```

### 3. Create test data

```bash
curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"EURUSD","count":100}'

curl -X POST http://localhost:8017/api/v1/trading/health/seed/ \
  -H "Content-Type: application/json" \
  -d '{"symbol":"USDJPY","count":100}'
```

### 4. Test API

```bash
# Candles
curl http://localhost:8017/api/v1/trading/candles/?symbol=EURUSD

# Levels
curl http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD

# Symbols
curl http://localhost:8017/api/v1/trading/symbols/
```

### 5. Connect WebSocket

```javascript
const ws = new WebSocket('ws://localhost:8017/ws/trading/EURUSD/');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

## 📚 Documentation

| Link | Description |
|------|-------------|
| <a href="http://localhost:8017/docs/" target="_blank">Swagger UI</a> | Interactive API docs |
| <a href="http://localhost:8017/redoc/" target="_blank">ReDoc</a> | Alternative docs |
| <a href="http://localhost:8017/admin/" target="_blank">Admin</a> | Django admin panel |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture |
| [docs/FRONTEND_API.md](docs/FRONTEND_API.md) | Frontend developer guide |

### 🔐 Admin Login

Admin user is created **automatically** on first run from `.env` variables:

| Variable | Default |
|----------|---------|
| `DJANGO_ADMIN_USERNAME` | `admin` |
| `DJANGO_ADMIN_PASSWORD` | `admin` |
| `DJANGO_ADMIN_EMAIL` | `admin@admin.com` |

> ⚠️ Change password in `.env` before production deploy!

---

## 📮 Postman

Import collection for API testing:

1. Download: **[postman_collection.json](https://raw.githubusercontent.com/jojoprison/forex-sniper/main/docs/postman_collection.json)**
2. Open Postman → Import → paste link or select file
3. Variable `base_url` defaults to `http://localhost:8017`
4. To change URL: Edit Collection → Variables → `base_url`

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

## 🧪 Testing

```bash
make test    # Unit + Integration tests (39 tests)
make smoke   # Smoke tests with real requests (21 tests)
```

---

## ⚙️ Make Commands

| Command | Description |
|---------|-------------|
| `make up` | Start containers |
| `make upb` | Start with rebuild |
| `make down` | Stop containers |
| `make test` | Run tests |
| `make smoke` | Smoke tests |
| `make admin` | Create admin user |
| `make logs` | View logs |
