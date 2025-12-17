# Настройка cTrader Open API

## Шаг 1: Регистрация на cTrader Open API

1. Перейди на **https://openapi.ctrader.com/**
2. Нажми **"Sign Up"** (или войди если уже есть аккаунт)
3. Заполни форму регистрации

---

## Шаг 2: Создание приложения

1. После входа перейди в **Dashboard** → **Applications**
2. Нажми **"Create Application"**
3. Заполни форму:
   - **Name**: `Forex Sniper` (или любое название)
   - **Redirect URI**: `http://localhost:8017/callback` (для OAuth)
   - **Description**: Описание приложения
4. Нажми **"Create"**

После создания ты получишь:
- **Client ID** → `CTRADER_CLIENT_ID`
- **Client Secret** → `CTRADER_CLIENT_SECRET`

---

## Шаг 3: Получение Access Token

### Вариант A: Через OAuth 2.0 (рекомендуется для production)

1. Открой в браузере:
```
https://openapi.ctrader.com/apps/auth?client_id=YOUR_CLIENT_ID&redirect_uri=http://localhost:8017/callback&scope=trading
```

2. Авторизуйся и разреши доступ
3. Тебя перенаправит на `http://localhost:8017/callback?code=AUTH_CODE`
4. Обменяй `AUTH_CODE` на Access Token:

```bash
curl -X POST https://openapi.ctrader.com/apps/token \
  -d "grant_type=authorization_code" \
  -d "code=AUTH_CODE" \
  -d "redirect_uri=http://localhost:8017/callback" \
  -d "client_id=YOUR_CLIENT_ID" \
  -d "client_secret=YOUR_CLIENT_SECRET"
```

Ответ:
```json
{
  "access_token": "YOUR_ACCESS_TOKEN",
  "token_type": "bearer",
  "expires_in": 2592000,
  "refresh_token": "YOUR_REFRESH_TOKEN"
}
```

### Вариант B: Через Playground (для тестирования)

1. Перейди на **https://openapi.ctrader.com/playground/**
2. Авторизуйся
3. В разделе **"Token"** скопируй Access Token

---

## Шаг 4: Получение Account ID

1. После получения Access Token, сделай запрос к API:

```bash
curl -X GET "https://api.spotware.com/connect/tradingaccounts?access_token=YOUR_ACCESS_TOKEN"
```

2. В ответе найди нужный аккаунт и скопируй `accountId`:

```json
{
  "data": [
    {
      "accountId": 12345678,
      "accountNumber": 1234567,
      "live": false,
      "brokerTitle": "Demo Broker"
    }
  ]
}
```

---

## Шаг 5: Заполнение .env

```env
# cTrader Open API
CTRADER_CLIENT_ID=your_client_id_here
CTRADER_CLIENT_SECRET=your_client_secret_here
CTRADER_ACCESS_TOKEN=your_access_token_here
CTRADER_ACCOUNT_ID=12345678
# demo или live
CTRADER_HOST_TYPE=demo
# Символы для отслеживания (через запятую)
CTRADER_SYMBOLS=EURUSD,USDJPY
# Таймфрейм: M1, M5, M15, M30, H1, H4, D1
CTRADER_TIMEFRAME=M1
# Количество исторических свечей для загрузки
CTRADER_HISTORICAL_LIMIT=50000
```

**Важно:**
- Для **demo** аккаунта: `CTRADER_HOST_TYPE=demo`
- Для **live** аккаунта: `CTRADER_HOST_TYPE=live`

---

## Архитектура интеграции

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  cTrader API    │────▶│ ctrader_worker  │────▶│     Redis       │
│  (Protobuf/TCP) │     │  (Python 3.11)  │     │   Pub/Sub       │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                                                         ▼
                        ┌─────────────────┐     ┌─────────────────┐
                        │  WebSocket      │◀────│ Redis Consumer  │
                        │  (Frontend)     │     │  (Django API)   │
                        └─────────────────┘     └─────────────────┘
```

**Компоненты:**

| Сервис | Описание |
|--------|----------|
| `ctrader_worker` | Отдельный Docker контейнер с Python 3.11 и ctrader-open-api SDK |
| `CTraderRedisConsumer` | Слушает Redis и обрабатывает события от worker |
| `CandleReceived` | Событие новой свечи, сохраняется в БД и публикуется в WebSocket |

**Без credentials:**
- Автоматически используются mock данные
- `ctrader_worker` работает в idle режиме

---

## Полезные ссылки

- **Документация API**: https://help.ctrader.com/open-api/
- **Playground**: https://openapi.ctrader.com/playground/
- **Protobuf схемы**: https://github.com/nicholastan/Open-API-2.0-Proto-files
- **Python SDK (неофициальный)**: https://github.com/noinspection/ctrader-open-api-python

---

## Troubleshooting

### "Invalid access token"
- Токен истёк (expires_in = 30 дней)
- Используй refresh_token для обновления

### "Account not found"
- Проверь что CTRADER_ACCOUNT_ID правильный
- Убедись что используешь правильный хост (demo/live)

### Connection refused
- Проверь что порт 5035 не заблокирован firewall
- cTrader API использует TCP/SSL, не HTTP
