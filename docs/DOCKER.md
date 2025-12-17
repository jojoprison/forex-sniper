# Руководство: запуск и экономия ресурсов для Docker Compose

Файл: `docker-compose.yaml`

## Состав сервисов

- api — команда `make migrate run.server.prod`, порт `${API_PORT}:80`, `restart: always`
- bot — `make run.bot.prod`, `restart: always`
- db — PostgreSQL, том `postgres-data`, `restart: unless-stopped` (без проброса внешнего порта)
- pgbouncer — том `pgbouncer-data` (без проброса внешнего порта)
- redis — том `redis-data`
- rabbitmq — панель на `127.0.0.1:${RABBITMQ_DASHBOARD_PORT:-15672}`, том `rabbitmq-data`, healthcheck
- celery — воркер Celery (очереди: `default, ai`)
- celery-beat — планировщик задач Celery Beat
- migrations — однократный прогон миграций
- collectstatic — однократный сбор статических файлов

Общая сеть: `main`. Данные сохраняются в томах: `postgres-data`, `pgbouncer-data`, `redis-data`, `rabbitmq-data`, `staticfiles`, `media`.

## Переменные окружения

Используются значения из `.env`. Смотри пример `.env.example`.
Ключевые: `API_PORT`, `POSTGRES_*`, `RABBITMQ_*`, `RABBITMQ_DASHBOARD_PORT`, а также `WORKERS`, `THREADS` для `api`.
Сборка сервисов передаёт аргумент `ENVIRONMENT` в Dockerfile (`production` по умолчанию).

## Запуск

- Полный запуск (фон, с пересборкой при необходимости):
```bash
make up
# или
docker compose --env-file .env up -d --build
```

- Обычный запуск (фон):
```bash
make up
# или
docker compose --env-file .env up -d
```

- Запуск через Makefile (dev-профиль):
```bash
# прод-профиль (ENVIRONMENT=production по умолчанию)
make up

# дев-профиль с override (ENVIRONMENT=local, bind mounts из override)
make dup
```

- Точечный перезапуск сервиса:
```bash
docker compose up -d <service>
```

## Как освободить CPU/RAM, сохранив возможность быстро вернуться

Выбирай по уровню «заморозки».

1) Пауза (минимум действий, но память частично занята):
```bash
docker compose pause
# вернуть
docker compose unpause
```

2) Остановка контейнеров (CPU и RAM освобождаются, контейнеры остаются остановленными):
```bash
docker compose stop
# вернуть
docker compose start
```

3) Полное выключение контейнеров и сетей, данные сохраняются в томах (рекомендуется):
```bash
docker compose down
# важно: без -v, чтобы НЕ удалить тома и данные
# вернуть
docker compose --env-file .env up -d
```

## Автозапуск (restart policy)

Контейнеры `api`/`bot` имеют `restart: always`, прочие — `unless-stopped`. Чтобы исключить автозапуск уже созданных контейнеров:
```bash
# отключить автозапуск и остановить
docker update --restart=no $(docker compose ps -q)
docker compose stop

# вернуть позже (пример)
docker update --restart=always $(docker compose ps -q api bot)
docker update --restart=unless-stopped $(docker compose ps -q db pgbouncer redis rabbitmq celery celery-beat)
```

Примечание: `docker compose down` удалит контейнеры (и их политики рестарта). При следующем `up` применятся политики из compose-файла.

## Эконом-режим без остановки (опционально)

- Снижение воркеров API (через `.env`):
```env
WORKERS=1
THREADS=1
```
Применить:
```bash
docker compose up -d --build api
```

- Ограничение ресурсов на лету (лучше останавливать, если сервисы не нужны):
```bash
docker update --cpus 0.2 --memory 256m $(docker compose ps -q api celery celery-beat bot)
```

## Быстрые команды

- Проверить статус:
```bash
docker compose ps
```

- Логи сервиса:
```bash
docker compose logs -f <service>
```

- Удалить контейнеры и сеть, сохранив данные:
```bash
docker compose down
```

- Полная очистка с удалением данных (ОСТОРОЖНО!):
```bash
docker compose down -v
```

---

## Dev-профиль и override

- В файле `docker-compose.override.yml` определён профиль `dev` с bind mounts:
  - Для сервисов `api`, `bot`, `celery`, `celery_beat`, `migrations`, `collectstatic` директория проекта монтируется как `/application`.
  - Это ускоряет разработку без пересборки образов при изменении кода.

- Запуск dev-профиля:
```bash
make dup
# эквивалентно
ENVIRONMENT=local docker compose --profile dev up -d --build
```

- Остановка dev-профиля:
```bash
docker compose --profile dev stop
docker compose --profile dev down
```

### Переменная ENVIRONMENT

- При сборке образов в `docker-compose.yaml` пробрасывается ARG `ENVIRONMENT` (по умолчанию `production`).
- `make dup` устанавливает `ENVIRONMENT=local`, чтобы тянуть dev-зависимости и настройки.
- В `.env.example` можно задать переменные для локальной разработки (воркеры/треды API и т.д.).

### WORKERS/THREADS для API локально

Задайте в `.env`:
```env
WORKERS=1
THREADS=1
```
и перезапустите только API:
```bash
docker compose up -d --build api
```

---

## Архитектура Compose: healthchecks и зависимости

- Сервисы `api`, `celery`, `celery-beat` стартуют с условиями `depends_on` и healthchecks для `redis`/`rabbitmq`/`db`.
- Это повышает надёжность старта: воркеры ждут готовности брокеров.
- RabbitMQ UI проброшен на `127.0.0.1:${RABBITMQ_DASHBOARD_PORT:-15672}` — доступно только локально.

## Сети и тома

- Одна сеть `main` для всех сервисов.
- Тома:
  - `postgres-data`, `pgbouncer-data`, `redis-data`, `rabbitmq-data` — системные данные сервисов.
  - `staticfiles`, `media` — артефакты Django (собираются контейнерами `collectstatic`/используются приложением).

---

## Celery в Docker

- Воркеры:
  - `celery` — очереди `default, ai` (см. `api/config/celery.py`).
  - Добавляйте новые очереди/маршруты в `task_queues`/`task_routes` (там же), beat-расписание — в `tasks/celery_schedule.py`.

- Beat:
  - Сервис `celery-beat` запускает планировщик: `celery -A tasks.app beat -l INFO`.
  - Расписание берётся из `tasks/celery_schedule.py` и импортируется в конфиг.

- Eager-флаги (для локальной отладки):
  - Контролируются `.env`: `CELERY_TASK_ALWAYS_EAGER=false`, `CELERY_TASK_EAGER_PROPAGATES=false`.
  - Для прод должны быть `false`.

---

## Типичные сценарии

- Пересобрать только воркеры после изменений Python-зависимостей:
```bash
docker compose up -d --build celery celery-beat
```

- Применить миграции и обновить API:
```bash
docker compose up -d --build migrations api
```

- Просмотреть состояние healthchecks:
```bash
docker inspect --format='{{json .State.Health}}' $(docker compose ps -q redis)
```

---

## Траблшутинг

- `api` не стартует: проверь логи `migrations`/`collectstatic`, затем `api`.
- Celery ругается на брокер: проверь, что `redis`/`rabbitmq` здоровы (`docker compose ps`, логи сервисов).
- Нет статики: убедись, что `collectstatic` успешно завершился.
- UI RabbitMQ недоступен: проверь, что заходишь на `http://127.0.0.1:${RABBITMQ_DASHBOARD_PORT}`.

---

## Управление данными

- Сохранить данные при выключении:
```bash
docker compose down
```

- Полная очистка (удалит ВСЕ тома проекта — осторожно):
```bash
docker compose down -v
```

- Точечно удалить том (пример для Redis):
```bash
docker volume rm mark-moda_redis-data
```

---

## Быстрый старт с нуля

```bash
cp .env.example .env
make up
docker compose logs -f
```
