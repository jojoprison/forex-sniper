
# Celery в проекте

Этот документ описывает, как устроен Celery в MarkModa: где находятся конфигурация и приложение, какие очереди используются и как запускать воркеры/beat локально и в Docker.

---

## Обзор

- Брокер/результаты: Redis и/или RabbitMQ (см. `.env.example` и `docker-compose.yaml`)
- Основной конфиг: `api/config/celery.py`
- Приложение Celery: `tasks/app.py`
- Расписание задач: `tasks/celery_schedule.py`
- Очереди: `default`, `ai` (и дополнительные при необходимости)

---

## Конфигурация

Файл `api/config/celery.py` содержит:

- настройки брокера (`CELERY_BROKER_URL`) и backend’а результатов
- сериализацию, таймзону, prefork‑настройки
- описание `task_queues` и `task_routes` (очереди `default`, `ai` и пр.)
- импорт расписания из `tasks.celery_schedule`

Этот модуль является «единственным источником правды» для Celery и используется как в воркерах, так и в beat.

---

## Приложение Celery

Файл `tasks/app.py` создаёт и настраивает инстанс Celery:

- инициализирует Django‑окружение (`DJANGO_SETTINGS_MODULE`)
- загружает конфигурацию из `api.config.celery`
- вызывает `autodiscover_tasks()` для поиска задач во всех установленных приложениях

Запуск воркера/beat в Docker использует именно это приложение: `celery -A tasks.app worker ...` / `celery -A tasks.app beat ...`.

---

## Расписание задач

Файл `tasks/celery_schedule.py` определяет `beat_schedule` — словарь периодических задач.

Пример:

- `api.ai.tasks.sync_llm_config_with_cache` — периодическое обновление кэша активной конфигурации LLM.

Beat читает этот модуль через `api.config.celery` и запускает задачи по расписанию.

---

## Очереди

По умолчанию используются:

- `default` — общая очередь для фоновых задач
- `ai` — очередь для задач, связанных с LLM/AI (например, тяжёлые генерации)

Маршрутизация задач в очереди настраивается в `api/config/celery.py` через `task_routes`.

---

## Примеры задач

### Обновление кэша LLM‑конфига

Модуль: `api/ai/tasks.py`

- `sync_llm_config_with_cache` — безопасно читает активную конфигурацию LLM и обновляет кэш.
- Задача периодически выполняется через Celery Beat (см. `tasks/celery_schedule.py`).

### Добавление своих задач

1. В нужном приложении (`api/ai`, ...) создайте модуль `tasks.py` или добавьте в существующий.
2. Опишите задачи с помощью `@shared_task`.
3. При необходимости назначьте очередь через `@shared_task(queue="ai")` или настроив `task_routes` в `api/config/celery.py`.
4. При желании добавьте задачу в расписание `tasks/celery_schedule.py`.

---

## Запуск Celery локально

Смотри также `docs/LOCAL.md`, раздел «Celery».

### Воркеры и Beat

```bash
make run-celery-local
make run-celery-beat
```

Эти команды используют настройки из `.env` и модуль `tasks/app.py`.

Убедитесь, что Redis/RabbitMQ и БД запущены (через Docker или вручную).

---

## Запуск Celery в Docker

Смотри также `docs/DOCKER.md`.

В `docker-compose.yaml` определены два сервиса:

- `celery` — воркер (очереди `default, ai`)
- `celery-beat` — планировщик задач

Запуск:

```bash
docker compose up -d --build celery celery-beat
```

Или через Makefile:

```bash
make up      # запустит весь стек, включая celery/celery-beat
make dup     # dev-профиль с bind mounts
```

---

## Eager‑режим (для отладки)

Некоторые настройки Celery можно задать через `.env` (см. также `docs/LOCAL.md`):

- `CELERY_TASK_ALWAYS_EAGER=false`
- `CELERY_TASK_EAGER_PROPAGATES=false`

Для отладки можно включить eager‑режим, но в проде они должны быть `false`.

---

## Траблшутинг

- Воркеры не стартуют:
  - проверь, что брокер и БД запущены (`docker compose ps`, логи сервисов)
  - убедись, что настройки в `.env` совпадают с `docker-compose.yaml`
- Задачи не выполняются:
  - проверь маршрутизацию очередей в `api/config/celery.py`
  - смотри логи `celery` и `celery-beat`

