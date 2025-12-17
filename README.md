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

### 1. Клонировать и настроить

```bash
git clone <repo>
cd forex-sniper
cp .env.example .env
```

### 2. Запустить Docker

```bash
make dupb    # Dev режим с hot-reload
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
| [Swagger UI](http://localhost:8017/docs/) | Интерактивная документация API |
| [ReDoc](http://localhost:8017/redoc/) | Альтернативная документация |
| [Admin](http://localhost:8017/admin/) | Django админка (на русском) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Архитектура системы |
| [docs/FRONTEND_API.md](docs/FRONTEND_API.md) | Гайд для frontend разработчика |
| [docs/CTRADER_SETUP.md](docs/CTRADER_SETUP.md) | Настройка cTrader API |

---

## 📮 Postman

Импортируй коллекцию для тестирования:

```bash
docs/postman_collection.json
```

Или вручную:
1. Открыть Postman → Import
2. Выбрать файл `docs/postman_collection.json`
3. Переменная `base_url` уже настроена на `http://localhost:8017`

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
├── CTRADER_SETUP.md       # Настройка cTrader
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
| `make dupb` | Запуск dev режима |
| `make ddown` | Остановка контейнеров |
| `make test` | Запуск тестов |
| `make smoke` | Smoke тесты |
| `make admin` | Создать администратора |
| `make logs` | Просмотр логов |

---

## 🔄 Алгоритм уровней

**Resistance (сопротивление):**
- Максимум свечи выше всех свечей ±60 периодов
- После пробоя активен ещё 30 минут

**Support (поддержка):**
- Минимум свечи ниже всех свечей ±60 периодов
- После пробоя активен ещё 30 минут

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

### 1. Clone and configure

```bash
git clone <repo>
cd forex-sniper
cp .env.example .env
```

### 2. Start Docker

```bash
make dupb    # Dev mode with hot-reload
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
| [Swagger UI](http://localhost:8017/docs/) | Interactive API docs |
| [ReDoc](http://localhost:8017/redoc/) | Alternative docs |
| [Admin](http://localhost:8017/admin/) | Django admin panel |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture |
| [docs/FRONTEND_API.md](docs/FRONTEND_API.md) | Frontend developer guide |
| [docs/CTRADER_SETUP.md](docs/CTRADER_SETUP.md) | cTrader API setup |

---

## 📮 Postman

Import collection for testing:

```bash
docs/postman_collection.json
```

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

---

## 🧪 Testing

```bash
make test    # Unit + Integration tests (39 tests)
make smoke   # Smoke tests with real requests (21 tests)
```

---

## 🔄 Level Algorithm

**Resistance:**
- Candle high exceeds all candles ±60 periods
- Active for 30 minutes after breakout

**Support:**
- Candle low below all candles ±60 periods
- Active for 30 minutes after breakout
