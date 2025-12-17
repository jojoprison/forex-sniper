# AI / LLM в проекте (приложение `api.ai`)

Этот документ описывает архитектуру и использование подсистемы AI/LLM.

---

## Обзор

- Приложение: `api.ai`
- Единый источник правды для LLM‑конфигурации (модели Django + админка + кэш)
- **Django-style backends**: провайдеры подключаются через `import_string` (как `EMAIL_BACKEND`)
- Бот использует `api.ai.utils.get_llm_service()` для генерации ответа на `/ai`

Стек:

- Модель: `LLMProviderConfig`
- Сервис: `LLMService` (+ `LLMConfig`)
- **Backends**: OpenAI, Gemini, Qwen (Dashscope), OpenRouter (`api.ai.backends`)
- Protocol: `LLMBackend` — контракт для всех backend'ов
- Celery‑таска: `api.ai.tasks.sync_llm_config_with_cache` (внесена в расписание)

---

## Модели и админка

- Модель: `api.ai.models.LLMProviderConfig`
    - Поля: `provider`, `model`, `temperature`, `max_tokens`, `is_active`
    - Единый активный конфиг (`is_active=true`) — остальные деактивируются автоматически
    - Кэш активного конфига с безопасным фоллбеком, когда миграции ещё не применены
- Админка: `api.ai.admin.LLMProviderConfigAdmin`
    - Фильтры по провайдеру/активности, редактирование `is_active` прямо в списке

Шаги (после миграций):

1) Открой админку, создай запись `LLMProviderConfig`
2) Задай `provider`/`model`/параметры и включи `is_active`

---

## Backends (Django-style)

Архитектура построена по аналогии с Django `EMAIL_BACKEND`, `AUTHENTICATION_BACKENDS`:
- Dotted paths к классам хранятся в `api.config.ai.AI_LLM_BACKENDS`
- Загрузка через `django.utils.module_loading.import_string`

Реализации: `api.ai.backends/`

| Backend | Файл | API |
|---------|------|-----|
| `openai` | `openai.py` | AsyncOpenAI |
| `gemini` | `gemini.py` | google-generativeai |
| `qwen` | `qwen.py` | Dashscope OpenAI‑compatible |
| `openrouter` | `openrouter.py` | OpenRouter OpenAI‑compatible |

Protocol: `api.ai.backends.LLMBackend` — контракт с методами `complete()` и `embed()`.

Получение класса backend'а:

```python
from api.ai.backends import get_backend_class

BackendClass = get_backend_class("openai")  # возвращает Type[LLMBackend]
```

---

## Переменные окружения

Ниже перечислены ключи для провайдеров (любой может быть пустым; будет выбран первый доступный с ключом):

- `OPENAI_API_KEY`
- `GEMINI_API_KEY`
- `DASHSCOPE_API_KEY`
- `OPENROUTER_API_KEY`

Telegram WebApp для клавиатуры (опционально):

- `TELEGRAM_WEBAPP_URL` — если задан, бот покажет WebApp кнопку "Catalog"

Смотри `.env.example`.

---

## Celery

- Таска: `api.ai.tasks.sync_llm_config_with_cache`
- Включена в `tasks/celery_schedule.py` каждые 10 минут
- Назначение: обновлять кэш активной конфигурации без перезапуска сервисов

---

## Использование в боте

Хендлер `/ai` вызывает фасад:

```python
from api.ai.utils import get_llm_service

service = get_llm_service()  # выберет активного провайдера из БД; если ключа нет —
response = await service.generate_text("your prompt")  # возьмёт первый доступный по env ключу
```

Поведение по умолчанию:

- Если в БД нет записей или миграции не применены — берутся безопасные дефолты (OpenAI gpt‑4, 0.7/1000)
- Если нет ключа для активного провайдера — берём первый доступный провайдер с ключом из env

---

## Добавление нового backend'а

1) Создай файл `api/ai/backends/mybackend.py`:

```python
from typing import List

class MyBackend:
    def __init__(self, api_key: str, model: str = "default-model", **kwargs) -> None:
        self.api_key = api_key
        self.model = model

    async def complete(self, prompt: str, **kwargs) -> str:
        # Реализация генерации текста
        ...

    async def embed(self, text: str) -> List[float]:
        # Реализация embeddings (или raise NotImplementedError)
        ...
```

2) Зарегистрируй backend в конфиге:

```python
# api/config/ai.py
AI_LLM_BACKENDS = {
    "mybackend": "api.ai.backends.mybackend.MyBackend",
}
```

3) Укажи `provider="mybackend"` в активном конфиге админки
4) Добавь env‑ключ через `api.config.ai.AI_LLM_ENV_KEYS`:

```python
# api/config/ai.py
AI_LLM_ENV_KEYS = {
    "mybackend": "MY_BACKEND_API_KEY",
}
```

---

## Траблшутинг

- Нет ответа от `/ai`:
    - Проверь, что есть активный `LLMProviderConfig` в админке
    - Проверь env‑ключи провайдеров
    - Логи воркера/бота
- Ошибка провайдера:
    - Убедись в валидности API‑ключа и доступности внешнего API
- Миграции не применены:
    - Модель вернёт дефолтную конфигурацию до применения миграций

---

## Полезные команды

- Миграции: `make makemigrations && make migrate`
- Celery: `make run-celery-local` / `docker compose up -d --build celery celery-beat`
- Бот: `make run-bot-local`
