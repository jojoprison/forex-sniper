# cTrader Worker Dockerfile
# Изолированное окружение с совместимыми зависимостями

FROM python:3.11-slim

WORKDIR /app

# Установка зависимостей
COPY ctrader_worker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование кода
COPY ctrader_worker/ ./ctrader_worker/

# Переменные окружения
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app

# Запуск worker
CMD ["python", "-m", "ctrader_worker.main"]
