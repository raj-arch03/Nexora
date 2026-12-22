# Nexora developer commands (M1-5, decision H3)
# On Windows without GNU make, use scripts/dev.ps1 instead (see README.md).

COMPOSE := docker compose

.PHONY: up down logs migrate seed test lint typecheck verify

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python scripts/seed_bluebird.py

test:
	cd backend && pytest
	cd frontend && npm test

lint:
	cd backend && ruff check app tests
	cd frontend && npm run lint

typecheck:
	cd backend && mypy app
	cd frontend && npm run typecheck

verify: lint typecheck test
