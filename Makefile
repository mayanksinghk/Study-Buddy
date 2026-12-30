SHELL := /usr/bin/env bash
export PATH := $(HOME)/.local/bin:$(HOME)/go/bin:$(PATH)

.PHONY: help dev migrate test lint typecheck boundaries check sec-gitleaks sec-audit sec docker-build

BACKEND_DIR := backend
CI_DB := /tmp/study_buddy_ci.db
CI_DB_URL := sqlite+aiosqlite:///$(CI_DB)

help: ## Show available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

dev: ## Run FastAPI app with reload on 127.0.0.1:8000
	@set -euo pipefail; cd "$(BACKEND_DIR)" && uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

migrate: ## Apply Alembic migrations to head
	@set -euo pipefail; cd "$(BACKEND_DIR)" && uv run alembic upgrade head

lint: ## Run Ruff lint and format checks
	@set -euo pipefail; cd "$(BACKEND_DIR)" && uv run ruff check . && uv run ruff format --check .

typecheck: ## Run MyPy on app package
	@set -euo pipefail; cd "$(BACKEND_DIR)" && uv run mypy -p app

boundaries: ## Run import-linter architecture checks
	@set -euo pipefail; cd "$(BACKEND_DIR)" && uv run lint-imports

check: lint typecheck boundaries ## Fast backend CI gate (no DB reset or pip-audit)

test: ## Run migrations & pytest against a disposable SQLite DB in /tmp
	@rm -f "$(CI_DB)"; \
	status=0; \
	(cd "$(BACKEND_DIR)" && DATABASE_URL="$(CI_DB_URL)" uv run alembic upgrade head && DATABASE_URL="$(CI_DB_URL)" uv run pytest -q) || status=$$?; \
	rm -f "$(CI_DB)"; \
	exit "$$status"

sec-gitleaks: ## Run Gitleaks history scan and auto-delete temp SARIF report
	@report="$$(mktemp /tmp/gitleaks-XXXXXX.sarif)"; \
	status=0; \
	gitleaks git . --redact --exit-code=1 --report-format=sarif --report-path="$$report" || status=$$?; \
	rm -f "$$report"; \
	exit "$$status"

sec-audit: ## Audit Python dependencies for known CVEs via pip-audit
	@reqs="$$(mktemp /tmp/study_buddy_reqs-XXXXXX.txt)"; \
	status=0; \
	uv --directory "$(BACKEND_DIR)" export --frozen --no-dev --format requirements-txt > "$$reqs" || status=$$?; \
	if [ "$$status" -eq 0 ]; then uvx pip-audit -r "$$reqs" || status=$$?; fi; \
	rm -f "$$reqs"; \
	exit "$$status"

sec: sec-gitleaks sec-audit ## Run local DevSecOps scans

docker-build: ## Build backend Docker image
	@set -euo pipefail; docker build -t study-buddy-backend "$(BACKEND_DIR)"
