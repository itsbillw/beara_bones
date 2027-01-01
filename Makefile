# beara_bones Makefile. Run from repo root. Use `make help` for targets.
.DEFAULT_GOAL := help

.PHONY: help
help:  ## Show this help message
	@echo ""
	@echo "Usage: make [option]"
	@echo ""
	@echo "Options:"
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""

.PHONY: run-dev
run-dev:  ## Run Django dev server (needs make db-up)
	cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings.dev uv run python manage.py runserver

.PHONY: db-up
db-up:  ## Start local Postgres (compose.yaml) and wait until it is healthy
	docker compose up -d --wait db

.PHONY: db-down
db-down:  ## Stop local Postgres (data stays in the pgdata volume)
	docker compose down

.PHONY: test
test:  ## Run all the tests but the browser ones, on every core (needs make db-up)
	uv run pytest -q -n auto

.PHONY: test-e2e
test-e2e:  ## Run browser smoke tests (Playwright; once: uv run playwright install chromium)
	E2E=1 uv run pytest -q -n auto beara_bones/e2e

# Known faults with no fixed release, and why each can wait: docs/adr/0021-dependency-audit.md.
# --ignore-until-fixed fails again as soon as a fixed release exists.
AUDIT_WAITING = CVE-2026-137940 CVE-2026-111182 CVE-2026-111186 CVE-2026-111189 CVE-2026-120506

.PHONY: audit
audit:  ## Check the locked Python and JavaScript packages for known vulnerabilities
	uv audit --preview-features audit-command --locked $(addprefix --ignore-until-fixed ,$(AUDIT_WAITING))
	npm audit --package-lock-only

.PHONY: test-store
test-store:  ## Test against a real S3 store: a throwaway Garage (needs Docker and rclone)
	scripts/with_garage.sh uv run pytest -q tests/test_real_store.py

.PHONY: lighthouse
lighthouse: node_modules/.package-lock.json  ## Check the pages against their speed budgets (needs Chrome and Postgres)
	scripts/lighthouse.sh

.PHONY: test-js
test-js: node_modules/.package-lock.json  ## Lint, type-check and test the site's JavaScript (needs Node 22.19 or later)
	npm run --silent lint
	npm run --silent typecheck
	npm run --silent test

node_modules/.package-lock.json: package-lock.json
	npm ci --no-audit --no-fund
	@touch $@

.PHONY: test-site
# In a throwaway environment with only the site's packages, as .venv-web has (ADR-0020).
test-site:  ## Test that the site runs without the pipeline's packages (dbt, Soda, dlt, DuckDB)
	SITE_ONLY=1 uv run --isolated --locked --no-default-groups --group test pytest -q -n auto \
		beara_bones/home beara_bones/data/tests/test_site_environment.py

.PHONY: coverage
# Each worker, and each command the tests start, writes its own data file; combine puts them together.
# Settings are in [tool.coverage] in pyproject.toml. CI runs this target.
coverage:  ## Run the tests with a coverage report (fails below the floor in pyproject.toml)
	uv run coverage erase
	uv run coverage run -m pytest -q -n auto
	uv run coverage combine -q
	uv run coverage report

# --- Linting & pre-commit ---
.PHONY: install-hooks
install-hooks:  ## Install the git hooks: lint on commit, full tests on push (run once per clone)
	uv run pre-commit install

.PHONY: lint
lint:  ## Run all pre-commit checks (ruff, mypy, bandit, etc.)
	uv run pre-commit run --all-files

.PHONY: check
check: lint test test-js  ## Run lint + all tests (use before push)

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

# Accepting a smaller download (ADR-0033) never falls back on a league: the command asks for it.
# Plain `=`, so that the numbers count only when typed, and never because they were left exported.
ACCEPT_GAMES =
ACCEPT_RESULTS =
PIPELINE_LEAGUE = $(or $(LEAGUE),$(if $(ACCEPT_GAMES)$(ACCEPT_RESULTS),,39))

# Targets that also run on the server use --no-dev: a plain `uv run` installs the dev
# group (pytest, Playwright, mypy...) back into a `uv sync --no-dev` environment.
RUN = uv run --no-dev

.PHONY: ingest
ingest:  ## Diagnostic pull: saves a raw pull, takes the lock, writes no outcome; nothing loads it and retention removes it (use make pipeline to load)
	$(RUN) python -m football.ingest $(FOOTBALL_ARGS)

# Soda and dbt check the pull under test in the DuckDB warehouse that `make pipeline` writes.
# soda-check builds fixtures_under_test for one pull, then verifies the Soda contract on it.
# League and season come from the pull id (league=39/season=2025/pulled_at=...).
# Example: make soda-check PULL_ID=league=39/season=2025/pulled_at=20251201T060000Z
.PHONY: soda-check
soda-check:  ## Build and check one pull's rows in the warehouse (PULL_ID=league=39/season=2025/pulled_at=...)
	@test -n "$(PULL_ID)" || { echo "soda-check needs PULL_ID, e.g. make soda-check PULL_ID=league=39/season=2025/pulled_at=20251201T060000Z"; exit 2; }
	@PULL_ID='$(PULL_ID)' $(RUN) python -c "import os, sys; from football import gates, warehouse; from football.raw_store import parse_pull_id; parse_pull_id(os.environ['PULL_ID']); failures = gates.run_dbt(warehouse.duckdb_path(), os.environ['PULL_ID'], select='fixtures_under_test'); [print(f) for f in failures]; sys.exit(1 if failures else 0)"
	@set -e; \
	pair=$$(PULL_ID='$(PULL_ID)' $(RUN) python -c "import os; from football.raw_store import parse_pull_id; l, s, _ = parse_pull_id(os.environ['PULL_ID']); print(l, s)"); \
	SODA_CORE_TELEMETRY_ENABLED=false $(RUN) soda contract verify --data-source football/soda/ds_config.yml --contract football/soda/contracts/fixtures.yaml --set league=$${pair% *} --set season=$${pair#* }

.PHONY: dbt-build
dbt-build:  ## Build and test the dbt models in data_modelling/
	cd data_modelling && $(RUN) dbt build

.PHONY: typecheck
typecheck:  ## Type-check the site, pipeline, scripts and tests with mypy
	uv run mypy

.PHONY: dbt-docs
dbt-docs:  ## Build the dbt docs site into build/dbt-docs/index.html
	uv run python -m football.dbt_docs build/dbt-docs

.PHONY: dbt-checks
dbt-checks:  ## Check the dbt project's structure with dbt-project-evaluator (needs hub.getdbt.com)
	cd dbt_checks && uv run dbt deps --profiles-dir . && uv run dbt build --profiles-dir . \
		--select package:dbt_project_evaluator dbt_project_evaluator_exceptions

.PHONY: dbt-test
dbt-test:  ## Alias for dbt-build
	$(MAKE) dbt-build

.PHONY: pipeline
pipeline:  ## Full pipeline for one league/season (LEAGUE=39 SEASON=<current> by default)
	cd beara_bones && $(RUN) python manage.py run_football_pipeline $(if $(PIPELINE_LEAGUE),--league $(PIPELINE_LEAGUE)) $(if $(SEASON),--season $(SEASON)) $(if $(ACCEPT_GAMES),--accept-games $(ACCEPT_GAMES)) $(if $(ACCEPT_RESULTS),--accept-results $(ACCEPT_RESULTS))

.PHONY: compare-download
compare-download:  ## Show what a refused download lacks; changes nothing (LEAGUE=357 SEASON=2026)
	cd beara_bones && $(RUN) python manage.py compare_download $(FOOTBALL_ARGS)

.PHONY: pipeline-all
pipeline-all:  ## Pipeline for leagues/seasons in Admin (all leagues, current season; LEAGUE=, SEASON=2016 or all)
	cd beara_bones && $(RUN) python manage.py run_football_pipeline $(PIPELINE_ALL_ARGS)

.PHONY: rebuild-football
rebuild-football:  ## Rebuild the warehouse and the site from the raw pulls (no API; CHECK_ONLY=1 to gate only)
	cd beara_bones && $(RUN) python manage.py rebuild_football_from_storage $(if $(CHECK_ONLY),--check-only)

.PHONY: prune-raw
prune-raw:  ## Delete raw pulls past retention (DRY_RUN=1 to list only)
	cd beara_bones && $(RUN) python manage.py prune_raw $(if $(DRY_RUN),--dry-run)

.PHONY: publish-marts
publish-marts:  ## Rebuild the dbt marts and publish them into Postgres serving.*
	cd beara_bones && $(RUN) python manage.py publish_marts


# --- Production server (Granian, WSGI) ---
# The same options the beara-web systemd unit uses (docs/deployment.md). The site is all sync Django,
# so Granian runs it through WSGI directly: no ASGI layer, no gunicorn/uvicorn.
GRANIAN_ARGS ?= --interface wsgi --workers 2 --blocking-threads 4 --respawn-failed-workers
.PHONY: serve-granian
serve-granian:  ## Run the site under Granian locally (production server, dev settings) on :8000
	cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings.dev uv run granian $(GRANIAN_ARGS) --host 127.0.0.1 --port 8000 beara_bones.wsgi:application

# --- Production deploy (run after git pull on server) ---
SYSTEMCTL_SERVICE ?= beara-web
WORKER_SERVICE ?= beara-worker
DAGSTER_SERVICE = beara-dagster.target
PROD_MANAGE = cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings.prod $(RUN) python manage.py

# Each step stops the deploy if it fails: a lockfile out of step with pyproject.toml, a
# settings error or a failed backup all stop it before migrate changes anything. The backup
# is also the first step that opens the database: check --deploy doesn't.
.PHONY: deploy
deploy:  ## After git pull: locked install, settings check, DB backup, migrate, collectstatic, restart (SYSTEMCTL_SERVICE=beara-web, WORKER_SERVICE=beara-worker)
	uv sync --locked --no-dev
	$(MAKE) web-env
	$(PROD_MANAGE) check --deploy
	cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings.prod $(CURDIR)/.venv-web/bin/python manage.py check
	$(PROD_MANAGE) backup_db
	$(PROD_MANAGE) migrate
	$(PROD_MANAGE) collectstatic --noinput --clear
	$(MAKE) restart-services

.PHONY: restart-services
restart-services:  ## Restart the web service, and the worker and Dagster unless stopped or never set up
	sudo systemctl restart $(SYSTEMCTL_SERVICE)
	@case "$$(systemctl is-active $(WORKER_SERVICE))" in ""|inactive|unknown) ;; *) sudo systemctl restart $(WORKER_SERVICE) ;; esac
	@case "$$(systemctl is-active $(DAGSTER_SERVICE))" in ""|inactive|unknown) ;; *) sudo systemctl restart $(DAGSTER_SERVICE) ;; esac

.PHONY: web-env
web-env:  ## Install .venv-web, the web service's environment: the site without dbt, Soda, dlt or DuckDB
	UV_PROJECT_ENVIRONMENT=.venv-web uv sync --locked --no-default-groups

.PHONY: backup-db
backup-db:  ## Back up the production database to backups/ as gzipped SQL (keeps the newest 10)
	$(PROD_MANAGE) backup_db

.PHONY: offsite-backup
offsite-backup:  ## Dump the database, then copy backups/ and the football bucket to BACKUP_REMOTE (rclone)
	$(PROD_MANAGE) offsite_backup

.PHONY: restore-test
restore-test:  ## Restore the newest off-site dump into the scratch database, check it, then empty it
	$(PROD_MANAGE) restore_test

.PHONY: worker
worker:  ## Run the background task worker (Django Tasks, database backend); set TASK_WORKER=true in .env
	$(PROD_MANAGE) db_worker
