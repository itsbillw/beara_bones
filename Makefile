# beara_bones Makefile. Run from repo root. Use `make help` for targets.
.DEFAULT_GOAL := help

.PHONY: help
help:  ## Show this help message
	@echo ""
	@echo "Usage: make [option]"
	@echo ""
	@echo "Options:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""

.PHONY: run-dev
run-dev:  ## Run Django dev server (needs make db-up)
	cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings_dev uv run python manage.py runserver

.PHONY: db-up
db-up:  ## Start local Postgres (compose.yaml) and wait until it is healthy
	docker compose up -d --wait db

.PHONY: db-down
db-down:  ## Stop local Postgres (data stays in the pgdata volume)
	docker compose down

.PHONY: test
test:  ## Run Django tests (home + data + learning apps)
	cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings_dev uv run python manage.py test

.PHONY: test-football
test-football:  ## Run pipeline tests incl. the real Soda and dbt chain (from repo root)
	uv run pytest tests/ -v

.PHONY: test-e2e
test-e2e:  ## Run browser smoke tests (Playwright; once: uv run playwright install chromium)
	cd beara_bones && E2E=1 DJANGO_SETTINGS_MODULE=beara_bones.settings_dev uv run python manage.py test e2e

.PHONY: test-all
test-all: test test-football  ## Run Django and football tests

.PHONY: coverage
coverage:  ## Run all tests with combined coverage report
	uv run coverage erase
	(cd beara_bones && COVERAGE_FILE=$(CURDIR)/.coverage DJANGO_SETTINGS_MODULE=beara_bones.settings_dev uv run coverage run -m django test home data learning)
	COVERAGE_FILE=$(CURDIR)/.coverage uv run coverage run -a -m pytest tests/ -q
	uv run coverage report --omit='*/migrations/*,*/tests.py,*/test_*.py,manage.py,beara_bones/beara_bones/settings/*,beara_bones/beara_bones/asgi.py,beara_bones/beara_bones/wsgi.py'

# --- Linting & pre-commit ---
.PHONY: install-hooks
install-hooks:  ## Install pre-commit git hooks (run once per clone)
	uv run pre-commit install

.PHONY: lint
lint:  ## Run all pre-commit checks (ruff, mypy, bandit, etc.)
	uv run pre-commit run --all-files

.PHONY: check
check: lint test-all  ## Run lint + all tests (use before push)

# Football pipeline (run from repo root).
# Choose league/season with e.g. `make pipeline LEAGUE=140 SEASON=2026` (season = start year).
# Defaults: league 39 (Premier League), current season.
LEAGUE ?=
SEASON ?=
FOOTBALL_ARGS = $(if $(LEAGUE),--league $(LEAGUE)) $(if $(SEASON),--season $(SEASON))
# pipeline-all reads the same variables, as filters on the leagues and seasons in Admin:
# comma-separated lists, and SEASON=all for every season. Unset means every league and
# the current season only.
comma := ,
PIPELINE_LEAGUES = $(foreach id,$(subst $(comma), ,$(LEAGUE)),--league $(id))
PIPELINE_SEASONS = $(foreach year,$(subst $(comma), ,$(SEASON)),--season $(year))
PIPELINE_ALL_ARGS = $(PIPELINE_LEAGUES) $(if $(filter all,$(SEASON)),--all-seasons,$(PIPELINE_SEASONS))

# Targets that also run on the server use --no-dev: a plain `uv run` installs the dev
# group (pytest, Playwright, mypy...) back into a `uv sync --no-dev` environment.
RUN = uv run --no-dev

.PHONY: ingest
ingest:  ## Fetch fixtures from RapidAPI into raw/_pending/ as a diagnostic; nothing promotes it (use make pipeline to load)
	$(RUN) python -m football.ingest $(FOOTBALL_ARGS)

.PHONY: transform
transform:  ## Phase 2: Raw JSON → Parquet
	$(RUN) python -m football.transform $(FOOTBALL_ARGS)

# Soda and dbt check and model the DuckDB copy that `make pipeline` writes. The pipeline
# runs both as blocking gates before loading; these targets run them by hand.
# League and season the contract expects; override on the command line, e.g. make soda-check SODA_SEASON=2024
SODA_LEAGUE ?= 39
SODA_SEASON ?= $(shell $(RUN) python -c "from football.seasons import current_season; print(current_season())")
.PHONY: soda-check
soda-check:  ## Check data/football/football.duckdb against the Soda contract (SODA_LEAGUE, SODA_SEASON)
	SODA_CORE_TELEMETRY_ENABLED=false $(RUN) soda contract verify --data-source football/soda/ds_config.yml --contract football/soda/contracts/fixtures.yaml --set league=$(SODA_LEAGUE) --set season=$(SODA_SEASON)

.PHONY: dbt-build
dbt-build:  ## Build and test the dbt models in data_modelling/
	cd data_modelling && $(RUN) dbt build

.PHONY: dbt-test
dbt-test:  ## Alias for dbt-build
	$(MAKE) dbt-build

.PHONY: pipeline
pipeline:  ## Full pipeline for one league/season (LEAGUE=39 SEASON=<current> by default)
	cd beara_bones && $(RUN) python manage.py run_football_pipeline --league $(or $(LEAGUE),39) $(if $(SEASON),--season $(SEASON))

.PHONY: pipeline-all
pipeline-all:  ## Pipeline for leagues/seasons in Admin (all leagues, current season; LEAGUE=, SEASON=2016 or all)
	cd beara_bones && $(RUN) python manage.py run_football_pipeline $(PIPELINE_ALL_ARGS)

.PHONY: rebuild-football
rebuild-football:  ## Rebuild the database from the object store (no API; raw or processed)
	cd beara_bones && $(RUN) python manage.py rebuild_football_from_storage

.PHONY: prune-raw
prune-raw:  ## Delete raw pulls past retention (DRY_RUN=1 to list only)
	cd beara_bones && $(RUN) python manage.py prune_raw $(if $(DRY_RUN),--dry-run)

# --- Production server (Granian, WSGI) ---
# The same options the beara-web systemd unit uses (see README). The site is all sync Django,
# so Granian runs it through WSGI directly: no ASGI layer, no gunicorn/uvicorn.
GRANIAN_ARGS ?= --interface wsgi --workers 2 --blocking-threads 4 --respawn-failed-workers
.PHONY: serve-granian
serve-granian:  ## Run the site under Granian locally (production server, dev settings) on :8000
	cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings_dev uv run granian $(GRANIAN_ARGS) --host 127.0.0.1 --port 8000 beara_bones.wsgi:application

# --- Production deploy (run after git pull on server) ---
SYSTEMCTL_SERVICE ?= beara-web
WORKER_SERVICE ?= beara-worker
PROD_MANAGE = cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings.prod $(RUN) python manage.py

# Each step stops the deploy if it fails: a lockfile out of step with pyproject.toml, a
# settings error (check --deploy also reaches the database) or a failed backup all stop
# it before migrate changes anything.
.PHONY: deploy
deploy:  ## After git pull: locked install, settings check, DB backup, migrate, collectstatic, restart (SYSTEMCTL_SERVICE=beara-web, WORKER_SERVICE=beara-worker)
	uv sync --locked --no-dev
	$(PROD_MANAGE) check --deploy
	$(PROD_MANAGE) backup_db
	$(PROD_MANAGE) migrate
	$(PROD_MANAGE) collectstatic --noinput --clear
	sudo systemctl restart $(SYSTEMCTL_SERVICE)
	@if systemctl is-active --quiet $(WORKER_SERVICE); then sudo systemctl restart $(WORKER_SERVICE); fi

.PHONY: backup-db
backup-db:  ## Back up the production database to backups/ as gzipped SQL (keeps the newest 10)
	$(PROD_MANAGE) backup_db

.PHONY: worker
worker:  ## Run the background task worker (Django Tasks, database backend); set TASK_WORKER=true in .env
	$(PROD_MANAGE) db_worker
