POETRY=poetry
DOCKER_COMPOSE=docker compose

install:
	$(POETRY) install --sync

lint:
	$(POETRY) run ruff check mini_jarvis tests

format:
	$(POETRY) run black mini_jarvis tests

format-check:
	$(POETRY) run black --check pk tests

lint-fix:
	$(POETRY) run ruff check --fix pk tests

mypy:
	$(POETRY) run mypy mini_jarvis

test:
	$(POETRY) run pytest

up:
	$(DOCKER_COMPOSE) up -d --build

down:
	$(DOCKER_COMPOSE) down

logs:
	$(DOCKER_COMPOSE) logs -f

sync:
	$(DOCKER_COMPOSE) exec api /app/scripts/sync_now.sh
