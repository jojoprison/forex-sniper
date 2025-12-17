# Локальная разработка

Собранное руководство по локальному запуску проекта: без Docker и через Docker (dev-профиль), переменные окружения,
Celery, тесты/линтинг, полезные команды и траблшутинг. Везде, где возможно, используются цели Makefile.

---

## Требования

- Python 3.13
- Docker + Docker Compose
- GNU Make

---

## Подготовка окружения

1) Скопируйте переменные окружения и заполните значения:

```bash
cp .env.example .env
```

2) (Опционально, без Docker) Установите зависимости в venv:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Запуск без Docker

- Миграции/статические файлы:

```bash
make migrate
make collectstatic
```

- Сервер (prod-конфигурация gunicorn):

```bash
make run-server-prod
```

- Бот:

```bash
make run-bot-local
```

- Celery локально:

```bash
make run-celery-local
make run-celery-beat
```

Брокеры/БД должны быть доступны согласно .env (поднимите их вручную или через Docker, см. ниже).

---

## Запуск через Docker (dev-профиль)

Dev-профиль описан в `docker-compose.override.yml` и монтирует код в контейнеры, чтобы исключить пересборку при
изменениях.

- Полный запуск dev-профиля:

```bash
make dup
```

- Полный запуск prod-профиля:

```bash
make up
```

- Остановка профиля dev:

```bash
docker compose --profile dev stop
docker compose --profile dev down
```

### Переменная ENVIRONMENT

- `make dup` устанавливает `ENVIRONMENT=local` на сборке образов (Dockerfile может тянуть dev-зависимости).
- `make up` использует `ENVIRONMENT=production` по умолчанию.

### WORKERS/THREADS для API локально

В `.env`:

```env
WORKERS=1
THREADS=1
```

Применить только к API:

```bash
docker compose up -d --build api
```

### Запуск подмножества сервисов в dev

Примеры (низкоуровневые команды удобны для точечных сценариев):

```bash
# api + db (через pgbouncer) с миграциями
docker compose --profile dev up -d --build db pgbouncer migrations api

# только воркеры Celery
docker compose --profile dev up -d --build celery celery-beat

# перезапуск одного сервиса
docker compose up -d --build api
```

---

## Порты и сервисы

| Сервис    | Экстернал порт                              | Описание                                |
|-----------|---------------------------------------------|-----------------------------------------|
| api       | ${API_PORT}:80                              | HTTP API (gunicorn)                     |
| rabbitmq  | 127.0.0.1:${RABBITMQ_DASHBOARD_PORT:-15672} | Панель управления RabbitMQ              |
| db        | —                                           | Внутр. порт 5432, без внешнего проброса |
| pgbouncer | —                                           | Внутр. порт 6432, без внешнего проброса |
| redis     | —                                           | Внутр. порт 6379, без внешнего проброса |

Полная схема — в `docker-compose.yaml`.

---

## Celery

- Единый конфиг: `api/config/celery.py` (брокер, backend, сериализация, таймзона, очереди/маршруты `default`, `ai`,
  подключение `beat_schedule`).
- Расписание: `tasks/celery_schedule.py`.
- Bootstrap приложения Celery: `tasks/app.py` (Django init + config_from_object + autodiscover).

Запуск локально:

```bash
make run-celery-local
make run-celery-beat
```

Запуск в Docker:

```bash
docker compose up -d --build celery celery-beat
```

Eager-флаги (для отладки) в `.env`:

```env
CELERY_TASK_ALWAYS_EAGER=false
CELERY_TASK_EAGER_PROPAGATES=false
```

---

## Тесты, линтинг, форматирование, типы

```bash
make test          # pytest
make fmt           # ruff --fix-only, black форматирование
make lint          # ruff, black --check, mypy
make mypy          # статическая типизация

# Тесты на SQLite (in-memory)
make test-sqlite
make test-sqlite-cov

# Тесты против Postgres (compose-сервис db)
make test-pg
make test-pg-cov

# Запуск тестов внутри Docker (dev)
make test-pg-docker
```

---

## Полезные команды Docker

```bash
# запуск/выключение всего стека
make up        # прод-профиль
make dup       # dev-профиль
docker compose down

# статус и логи
docker compose ps
docker compose logs -f <service>

# healthcheck сервиса (пример: redis)
docker inspect --format='{{json .State.Health}}' $(docker compose ps -q redis)
```

---

## Траблшутинг

- `api` не стартует — проверь логи `migrations` и `collectstatic`, затем `api`.
- Celery не подключается к брокеру — проверь `redis` и `rabbitmq` (health/logs).
- Нет статики — убедись, что `collectstatic` завершился успешно.
- RabbitMQ UI — `http://127.0.0.1:${RABBITMQ_DASHBOARD_PORT}`.

---

## Быстрый старт

```bash
cp .env.example .env
make dup
docker compose logs -f
```
