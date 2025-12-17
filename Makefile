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

run-bot-local:
	python -m bot

run-bot-prod:
	python -m bot

run-celery-local:
	OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES celery -A tasks.app worker -Q default,ai -n worker@%h --loglevel=DEBUG

run-celery-prod:
	celery -A tasks.app worker -Q default,ai -n worker@%h --loglevel=INFO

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
	make -k ruff-fmt black

lint:
	make -k ruff black-check mypy

black:
	python -m black .

black-check:
	python -m black --check .

ruff:
	python -m ruff check .

ruff-fmt:
	python -m ruff check --fix --unsafe-fixes .

test:
	python -m pytest

mypy:
	python -m mypy .


# TESTS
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
