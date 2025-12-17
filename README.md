# Forex Sniper

Backend that collects live & historical OHLCV data from cTrader Open API, 
builds support & resistance lvls, exposes data via HTTP & WebSocket

## Запуск в Docker

- **Продакшн-профиль**

  ```bash
  cp .env.example .env
  # отредактировать .env под боевое окружение
  make up
  ```

- **Продакшн с пересборкой образов**

  ```bash
  make upb
  ```

- **Dev-профиль (bind mounts)**

  ```bash
  make dupb
  ```

## .env

Основные параметры (см. `.env.example`):

- `API_PORT` – внешний порт API на хосте.
- `HOST` – домен / хост, который будет использоваться в `ALLOWED_HOSTS`, CORS и CSRF.
- `DJANGO_SECRET_KEY` – секрет Django.
- `DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_EMAIL`, `DJANGO_ADMIN_PASSWORD` –
  данные для админа, который создаётся из окружения.

Остальные параметры описаны прямо в `.env.example` и связаны с БД, Redis, RabbitMQ, S3, Sentry и т.д.

## Создание администратора

Проект умеет создавать суперпользователя из переменных окружения
`DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_EMAIL`, `DJANGO_ADMIN_PASSWORD`.

После того как контейнеры запущены:

```bash
make admin
```

Эта команда внутри контейнера выполнит:

- `python manage.py create_admin_from_env` – создаёт или обновляет суперпользователя
  из env-переменных.
- `python manage.py init_admin_telegram_id` – проставляет `telegram_id = -1` для первого
  суперпользователя без телеграма.

Если нужно вызвать их вручную:

```bash
python manage.py create_admin_from_env
python manage.py init_admin_telegram_id
