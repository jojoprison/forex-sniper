run-bot:
	python -m bot

run-server-local:
	sh ./run-local.sh

run-server-prod:
	python -m gunicorn api.web.wsgi:application \
		--bind 0.0.0.0:80 \
		--workers ${WORKERS} \
		--threads ${THREADS} \
		--timeout 480

run-asgi-local:
	python -m uvicorn api.web.asgi:application --host 0.0.0.0 --port 8000 --reload

run-asgi-prod:
	python -m uvicorn api.web.asgi:application \
		--host 0.0.0.0 \
		--port 80 \
		--workers ${WORKERS} \
		--timeout-keep-alive 120 \
		--timeout-graceful-shutdown 30 \
		--limit-concurrency 1000 \
		--loop uvloop

run-bot-local:
	python -m bot

run-bot-prod:
	python -m bot

run-celery-local:
	OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES celery -A tasks.app worker -Q default,ai -n worker@%h --loglevel=DEBUG

run-celery-prod:
	celery -A tasks.app worker -Q default,ai -n worker@%h --loglevel=INFO

run-celery-trading-local:
	OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES celery -A tasks.app worker -Q trading -n trading@%h --loglevel=DEBUG

run-celery-trading-prod:
	celery -A tasks.app worker -Q trading -n trading@%h --loglevel=INFO

run-celery-beat:
	celery -A tasks.app beat -l INFO

run-parser-worker-local:
	OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES celery -A tasks.app worker -Q parsing -n parser@%h --concurrency=1 --loglevel=DEBUG

run-parser-worker-prod:
	celery -A tasks.app worker -Q parsing -n parser@%h --concurrency=1 --loglevel=INFO

makemigrations:
	python manage.py makemigrations

migrate:
	python manage.py migrate

collectstatic:
	python manage.py collectstatic --no-input

admin:
	python manage.py create_admin_from_env
	python manage.py init_admin_telegram_id

# Tests, linters & formatters
fmt:
	python -m ruff format .
	python -m ruff check --fix --unsafe-fixes .

fmt-check:
	python -m ruff format --check .

lint:
	make -k fmt-check ruff mypy

ruff:
	python -m ruff check .

test:
	python -m pytest

mypy:
	python -m mypy .


# TESTS
test-unit:
	python -m pytest tests/unit/ -v --tb=short

test-integration:
	python -m pytest tests/integration/ -v --tb=short

smoke:
	@echo "\n\033[1;33m═══════════════════════════════════════════════════\033[0m"
	@echo "\033[1;33m  SMOKE TESTS - Trading API\033[0m"
	@echo "\033[1;33m  Target: $${SMOKE_TEST_URL:-http://localhost:8017}\033[0m"
	@echo "\033[1;33m═══════════════════════════════════════════════════\033[0m\n"
	python -m pytest tests/smoke/ -v --tb=short -x || python tests/smoke/test_smoke.py

smoke-docker:
	docker compose exec api python -m pytest tests/smoke/ -v --tb=short

test-sqlite:
	USE_TEST_DB=1 TEST_DATABASE_URL=sqlite://:memory: python -m pytest -q

test-sqlite-cov:
	USE_TEST_DB=1 TEST_DATABASE_URL=sqlite://:memory: python -m pytest

test-pg:
	USE_TEST_DB=1 \
	TEST_DATABASE_URL=postgres://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB} \
	python -m pytest -q

test-pg-cov:
	USE_TEST_DB=1 \
	TEST_DATABASE_URL=postgres://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB} \
	python -m pytest

test-pg-docker:
	docker compose --env-file .env run --rm \
	  -e ENVIRONMENT=local \
	  -e USE_FIXED_CURRENCY_PROVIDER=1 \
	  -e POSTGRES_USER \
	  -e POSTGRES_PASSWORD \
	  -e POSTGRES_DB \
	  api make test-pg


# Docker orchestration
up:
	docker compose -f docker-compose.yaml up -d

upb:
	docker compose -f docker-compose.yaml up -d --build

down:
	docker compose -f docker-compose.yaml down

dup:
	ENVIRONMENT=local docker compose --profile dev up -d

dupb:
	ENVIRONMENT=local docker compose --profile dev up -d --build

ddown:
	docker compose --profile dev down

seed:
	python manage.py seed_ai
