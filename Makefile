.DEFAULT_GOAL := help
COMPOSE ?= docker compose
API     := $(COMPOSE) exec api
WEB     := $(COMPOSE) exec web

.PHONY: help env up up-d down restart logs build ps migrate revision downgrade \
	    test test-unit test-integration test-cov lint format typecheck \
	    shell-api shell-web psql redis-cli gen-types reset-db

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ---------- Stack ----------
env: ## Create .env from .env.example if missing
	@test -f .env || (cp .env.example .env && echo "Created .env - edit the secrets before use")

up: env ## Build and run the stack (foreground)
	$(COMPOSE) up --build

up-d: env ## Build and run the stack in the background
	$(COMPOSE) up --build -d

down: ## Stop the stack
	$(COMPOSE) down

restart: ## Restart api and web
	$(COMPOSE) restart api web

logs: ## Follow logs (make logs s=api to pick a service)
	$(COMPOSE) logs -f $(s)

build: ## Rebuild images without cache
	$(COMPOSE) build --no-cache

ps: ## Show running services
	$(COMPOSE) ps

# ---------- Database ----------
migrate: ## Apply Alembic migrations
	$(API) alembic upgrade head

revision: ## Create a migration: make revision m="add users"
	@test -n "$(m)" || (echo 'Usage: make revision m="message"' && exit 1)
	$(API) alembic revision --autogenerate -m "$(m)"

downgrade: ## Roll back one migration
	$(API) alembic downgrade -1

psql: ## Open psql in the database
	$(COMPOSE) exec postgres sh -c 'psql -U $$POSTGRES_USER -d $$POSTGRES_DB'

redis-cli: ## Open redis-cli
	$(COMPOSE) exec redis redis-cli

reset-db: ## DESTROY all data volumes and recreate (asks for confirmation)
	@read -p "This deletes ALL local data. Type 'yes' to continue: " a; [ "$$a" = "yes" ] || (echo Aborted && exit 1)
	$(COMPOSE) down -v
	@echo "Volumes removed. Run 'make up' to start clean."

# ---------- Quality ----------
test: ## Run all backend tests
	$(API) env APP_ENV=testing pytest

test-unit: ## Run unit tests only
	$(API) env APP_ENV=testing pytest -m unit

test-integration: ## Run integration tests only
	$(API) env APP_ENV=testing pytest -m integration

test-cov: ## Run tests with coverage report
	$(API) env APP_ENV=testing pytest --cov --cov-report=term-missing

lint: ## Lint backend (ruff, mypy) and frontend (eslint, prettier)
	$(API) ruff check .
	$(API) ruff format --check .
	$(API) mypy app
	$(WEB) npm run lint
	$(WEB) npm run format:check

format: ## Auto-format backend and frontend
	$(API) ruff check --fix .
	$(API) ruff format .
	$(WEB) npm run format

typecheck: ## Type-check the frontend
	$(WEB) npm run typecheck

gen-types: ## Regenerate TypeScript API types from the OpenAPI schema
	$(WEB) npm run gen:types

# ---------- Shells ----------
shell-api: ## Shell inside the api container
	$(API) bash

shell-web: ## Shell inside the web container
	$(WEB) sh