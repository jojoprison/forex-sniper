# Документация API для Frontend разработчиков

## Обзор

Backend предоставляет два способа получения данных:

1. **REST API** — для исторических данных (HTTP)
2. **WebSocket API** — для real-time данных

**Base URL**: `http://localhost:8017` (dev) или ваш production хост

### Доступные символы

| Символ | Описание | Таймфрейм |
|--------|----------|----------|
| EURUSD | Euro / US Dollar | 1 минута |
| USDJPY | US Dollar / Japanese Yen | 1 минута |

### Глубина данных

- **Исторические данные**: до 50 000 минутных периодов (~35 дней)
- **Live данные**: real-time через WebSocket

---

## REST API

### Интерактивная документация

- **Swagger UI**: `http://localhost:8017/docs/`
- **ReDoc**: `http://localhost:8017/redoc/`
- **OpenAPI Schema**: `http://localhost:8017/api/v1/schema/`

### Эндпоинты

#### 1. Получить список свечей

```
GET /api/v1/trading/candles/
```

**Query параметры:**

| Параметр | Тип | Обязательный | Описание |
|----------|-----|--------------|----------|
| `symbol` | string | Да | Символ валютной пары (EURUSD, USDJPY) |
| `from_time` | ISO 8601 | Нет | Начало периода |
| `to_time` | ISO 8601 | Нет | Конец периода |
| `limit` | int | Нет | Количество записей (1-1000, default: 100) |
| `cursor` | string | Нет | Курсор для пагинации |

**Пример запроса:**

```bash
curl -X GET "http://localhost:8017/api/v1/trading/candles/?symbol=EURUSD&limit=10"
```

**Пример ответа:**

```json
{
  "next": "http://localhost:8017/api/v1/trading/candles/?cursor=cD0yMDI0LTAxLTE1...",
  "previous": null,
  "results": [
    {
      "id": 12345,
      "symbol": "EURUSD",
      "timestamp": "2024-01-15T10:30:00Z",
      "open": "1.08765",
      "high": "1.08780",
      "low": "1.08750",
      "close": "1.08770",
      "volume": 1250
    }
  ]
}
```

---

#### 2. Получить уровни поддержки/сопротивления

```
GET /api/v1/trading/levels/
```

**Query параметры:**

| Параметр | Тип | Обязательный | Описание |
|----------|-----|--------------|----------|
| `symbol` | string | Да | Символ валютной пары |
| `level_type` | string | Нет | Тип: `support` или `resistance` |
| `is_active` | bool | Нет | Только активные уровни |

**Пример запроса:**

```bash
curl -X GET "http://localhost:8017/api/v1/trading/levels/?symbol=EURUSD&is_active=true"
```

**Пример ответа:**

```json
{
  "count": 5,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "symbol": "EURUSD",
      "level_type": "resistance",
      "price": "1.08900",
      "formed_at": "2024-01-15T09:00:00Z",
      "broken_at": null,
      "is_active": true
    },
    {
      "id": 2,
      "symbol": "EURUSD",
      "level_type": "support",
      "price": "1.08500",
      "formed_at": "2024-01-15T08:30:00Z",
      "broken_at": null,
      "is_active": true
    }
  ]
}
```

---

#### 3. Получить доступные символы

```
GET /api/v1/trading/symbols/
```

**Пример ответа:**

```json
[
  {
    "symbol": "EURUSD",
    "candle_count": 50000,
    "first_candle": "2024-01-01T00:00:00Z",
    "last_candle": "2024-01-15T10:30:00Z"
  },
  {
    "symbol": "USDJPY",
    "candle_count": 50000,
    "first_candle": "2024-01-01T00:00:00Z",
    "last_candle": "2024-01-15T10:30:00Z"
  }
]
```

---

#### 4. Health Check

```
GET /api/v1/trading/health/check/
```

**Пример ответа:**

```json
{
  "status": "ok"
}
```

---

#### 5. Seed Test Data (только dev)

```
POST /api/v1/trading/health/seed/
```

**Body (JSON):**

```json
{
  "symbol": "EURUSD",
  "count": 20
}
```

**Пример ответа:**

```json
{
  "status": "seeded",
  "symbol": "EURUSD",
  "candles_created": 20,
  "levels_created": 2
}
```

> ⚠️ Этот endpoint доступен только в dev/local окружении для тестирования.

---

#### 6. Cleanup Test Data (только dev)

```
DELETE /api/v1/trading/health/cleanup/?symbol=EURUSD
```

**Пример ответа:**

```json
{
  "status": "cleaned",
  "candles_deleted": 20,
  "levels_deleted": 2
}
```

---

## WebSocket API

### Как подключиться

```
ws://localhost:8017/ws/trading/{symbol}/
```

**Пример:**
```
ws://localhost:8017/ws/trading/EURUSD/
```

---

### Типы сообщений от сервера

#### 1. Snapshot (сразу при подключении)

При подключении клиент автоматически получает snapshot последних данных:

```json
{
  "type": "snapshot",
  "symbol": "EURUSD",
  "candles": [
    {
      "id": 12345,
      "symbol": "EURUSD",
      "timestamp": "2024-01-15T10:30:00Z",
      "open": "1.08765",
      "high": "1.08780",
      "low": "1.08750",
      "close": "1.08770",
      "volume": 1250
    }
  ],
  "levels": [
    {
      "id": 1,
      "symbol": "EURUSD",
      "level_type": "resistance",
      "price": "1.08900",
      "formed_at": "2024-01-15T09:00:00Z",
      "broken_at": null,
      "is_active": true
    }
  ]
}
```

---

#### 2. Candle (новая свеча)

```json
{
  "type": "candle",
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "data": {
    "symbol": "EURUSD",
    "candle_timestamp": "2024-01-15T10:31:00Z",
    "open": "1.08770",
    "high": "1.08785",
    "low": "1.08765",
    "close": "1.08780",
    "volume": 890
  }
}
```

---

#### 3. Level (изменение уровня)

```json
{
  "type": "level",
  "event_id": "550e8400-e29b-41d4-a716-446655440001",
  "data": {
    "symbol": "EURUSD",
    "level_id": 1,
    "level_type": "resistance",
    "price": "1.08900",
    "is_active": true,
    "action": "created"
  }
}
```

**Возможные значения `action`:**
- `created` — новый уровень создан
- `broken` — уровень пробит (цена превысила уровень)
- `deactivated` — уровень деактивирован (30 минут после пробоя)

---

#### 4. Ping/Pong

Клиент может отправить ping для проверки соединения:

**Отправка:**
```json
{"type": "ping"}
```

**Ответ:**
```json
{"type": "pong"}
```

---

### Пример кода (JavaScript)

```javascript
// Подключение к WebSocket
const symbol = 'EURUSD';
const ws = new WebSocket(`ws://localhost:8017/ws/trading/${symbol}/`);

// Обработка сообщений
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  
  switch (message.type) {
    case 'snapshot':
      console.log('Получен snapshot:', message);
      // Инициализация графика с candles и levels
      initChart(message.candles, message.levels);
      break;
      
    case 'candle':
      console.log('Новая свеча:', message.data);
      // Добавить свечу на график
      addCandle(message.data);
      break;
      
    case 'level':
      console.log('Обновление уровня:', message.data);
      // Обновить уровень на графике
      updateLevel(message.data);
      break;
      
    case 'pong':
      console.log('Pong received');
      break;
  }
};

// Обработка ошибок
ws.onerror = (error) => {
  console.error('WebSocket error:', error);
};

// Обработка закрытия
ws.onclose = (event) => {
  console.log('WebSocket closed:', event.code, event.reason);
  // Переподключение через 5 секунд
  setTimeout(() => reconnect(), 5000);
};

// Ping каждые 30 секунд для поддержания соединения
setInterval(() => {
  if (ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'ping' }));
  }
}, 30000);
```

---

### Пример кода (TypeScript)

```typescript
interface Candle {
  id: number;
  symbol: string;
  timestamp: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: number;
}

interface Level {
  id: number;
  symbol: string;
  level_type: 'support' | 'resistance';
  price: string;
  formed_at: string;
  broken_at: string | null;
  is_active: boolean;
}

interface SnapshotMessage {
  type: 'snapshot';
  symbol: string;
  candles: Candle[];
  levels: Level[];
}

interface CandleMessage {
  type: 'candle';
  event_id: string;
  data: {
    symbol: string;
    candle_timestamp: string;
    open: string;
    high: string;
    low: string;
    close: string;
    volume: number;
  };
}

interface LevelMessage {
  type: 'level';
  event_id: string;
  data: {
    symbol: string;
    level_id: number;
    level_type: 'support' | 'resistance';
    price: string;
    is_active: boolean;
    action: 'created' | 'broken' | 'deactivated';
  };
}

type WSMessage = SnapshotMessage | CandleMessage | LevelMessage | { type: 'pong' };

class TradingWebSocket {
  private ws: WebSocket | null = null;
  private symbol: string;
  private baseUrl: string;

  constructor(symbol: string, baseUrl = 'ws://localhost:8017') {
    this.symbol = symbol;
    this.baseUrl = baseUrl;
  }

  connect(): void {
    this.ws = new WebSocket(`${this.baseUrl}/ws/trading/${this.symbol}/`);
    
    this.ws.onmessage = (event) => {
      const message: WSMessage = JSON.parse(event.data);
      this.handleMessage(message);
    };
    
    this.ws.onclose = () => {
      setTimeout(() => this.connect(), 5000);
    };
  }

  private handleMessage(message: WSMessage): void {
    switch (message.type) {
      case 'snapshot':
        this.onSnapshot(message);
        break;
      case 'candle':
        this.onCandle(message);
        break;
      case 'level':
        this.onLevel(message);
        break;
    }
  }

  // Override these methods in your implementation
  onSnapshot(message: SnapshotMessage): void {}
  onCandle(message: CandleMessage): void {}
  onLevel(message: LevelMessage): void {}
}
```

---

## Статусы HTTP

| Код | Описание |
|-----|----------|
| 200 | OK — запрос выполнен успешно |
| 400 | Bad Request — неверные параметры запроса |
| 404 | Not Found — ресурс не найден |
| 429 | Too Many Requests — превышен лимит запросов |
| 500 | Internal Server Error — внутренняя ошибка сервера |

---

## Рекомендации

1. **Используйте WebSocket для live данных** — REST API предназначен только для исторических данных
2. **Обрабатывайте reconnect** — WebSocket может отключиться, реализуйте автоматическое переподключение
3. **Используйте cursor pagination** — для больших объёмов данных используйте параметр `cursor`
4. **Кэшируйте данные** — snapshot содержит последние 100 свечей, кэшируйте их локально
5. **Уровни поддержки/сопротивления**:
   - **Resistance**: максимум, превышающий ±60 периодов
   - **Support**: минимум, ниже ±60 периодов
   - После пробоя уровень активен ещё 30 минут, затем деактивируется
6. **Отрисовка уровней на графике**:
   - Активные уровни (`is_active: true`) — сплошная линия
   - Пробитые уровни (`broken_at != null`) — пунктирная линия
   - Resistance — красный цвет
   - Support — зелёный цвет

---

## Postman

Импортируй коллекцию: **[postman_collection.json](https://raw.githubusercontent.com/jojoprison/forex-sniper/main/docs/postman_collection.json)**

Или вручную:

```json
{
  "info": {
    "name": "Trading API",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "item": [
    {
      "name": "Get Candles",
      "request": {
        "method": "GET",
        "url": {
          "raw": "{{base_url}}/api/v1/trading/candles/?symbol=EURUSD&limit=10",
          "host": ["{{base_url}}"],
          "path": ["api", "v1", "trading", "candles", ""],
          "query": [
            {"key": "symbol", "value": "EURUSD"},
            {"key": "limit", "value": "10"}
          ]
        }
      }
    },
    {
      "name": "Get Levels",
      "request": {
        "method": "GET",
        "url": {
          "raw": "{{base_url}}/api/v1/trading/levels/?symbol=EURUSD&is_active=true",
          "host": ["{{base_url}}"],
          "path": ["api", "v1", "trading", "levels", ""],
          "query": [
            {"key": "symbol", "value": "EURUSD"},
            {"key": "is_active", "value": "true"}
          ]
        }
      }
    },
    {
      "name": "Get Symbols",
      "request": {
        "method": "GET",
        "url": {
          "raw": "{{base_url}}/api/v1/trading/symbols/",
          "host": ["{{base_url}}"],
          "path": ["api", "v1", "trading", "symbols", ""]
        }
      }
    },
    {
      "name": "Health Check",
      "request": {
        "method": "GET",
        "url": {
          "raw": "{{base_url}}/api/v1/trading/health/check/",
          "host": ["{{base_url}}"],
          "path": ["api", "v1", "trading", "health", "check", ""]
        }
      }
    }
  ],
  "variable": [
    {
      "key": "base_url",
      "value": "http://localhost:8017"
    }
  ]
}
```
