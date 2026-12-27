# AI Interview Coach — task runner (Spec §21.4)
COMPOSE := docker compose -f docker/docker-compose.yml
PY ?= python
TEST_DATABASE_URL ?= postgresql+asyncpg://coach:coach@localhost:5432/coach_test
SUITE ?= evaluator

.PHONY: up down logs migrate revision test lint fmt typecheck prompts-lock prompts-verify seed smoke \
        benchmark benchmark-baseline frontend-dev frontend-test frontend-lint dev install

up:            ## build and start db, migrate, api, web
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

install:       ## local dev install (backend + frontend)
	pip install -r requirements-dev.txt
	cd frontend && npm ci

migrate:
	alembic upgrade head

revision:
	alembic revision --autogenerate -m "$(m)"

test:
	TEST_DATABASE_URL=$(TEST_DATABASE_URL) $(PY) -m pytest -m "not live" --cov --cov-report=term-missing

lint:
	ruff check api app evaluation tests alembic scripts
	ruff format --check api app evaluation tests alembic scripts

fmt:
	ruff check --fix api app evaluation tests alembic scripts
	ruff format api app evaluation tests alembic scripts

typecheck:
	mypy api app evaluation

prompts-lock:
	$(PY) -m app.prompts.registry --write-lock

prompts-verify:
	$(PY) -m app.prompts.registry --verify

seed:
	$(PY) scripts/seed_demo.py

smoke:
	$(PY) scripts/smoke_e2e.py

dev:           ## run the API locally with reload (needs a running Postgres)
	uvicorn app.main:create_app --factory --reload --port 8000

benchmark:
	$(PY) -m evaluation.run_benchmark $(ARGS)

benchmark-baseline:  ## promote the latest results file of SUITE to evaluation/results/baseline.<suite>.json
	@latest=$$(ls -t evaluation/results/*_$(SUITE)_*.json 2>/dev/null | head -1); \
	if [ -z "$$latest" ]; then echo "no results for suite $(SUITE)"; exit 1; fi; \
	cp "$$latest" evaluation/results/baseline.$(SUITE).json; \
	echo "baseline.$(SUITE).json <- $$latest"

frontend-dev:
	cd frontend && npm run dev

frontend-test:
	cd frontend && npm test -- --run

frontend-lint:
	cd frontend && npm run lint
