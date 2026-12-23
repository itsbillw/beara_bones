# Working on beara_bones

Conventions for anyone changing this repo, human or agent. The README explains what the project is; `docs/pipeline.md` how the football data gets in; `docs/development.md` how to work on it; `docs/deployment.md` how it runs; `docs/adr/` why it is built the way it is.

## Layout

- `football/`: the pipeline (extract, raw store, gates, stage function, publish). It never imports Django. It is a package of its own in the uv workspace: what only loading data needs goes in its `pipeline` extra, which the web service doesn't install ([ADR-0020](docs/adr/0020-web-service-without-the-pipeline.md)).
- `data_modelling/`: the dbt project. Every deterministic football fact is a model here ([ADR-0006](docs/adr/0006-football-logic-in-dbt-marts.md)).
- `dbt_checks/`: structure checks for `data_modelling/`, in a dbt project of their own ([ADR-0018](docs/adr/0018-dbt-checks-in-their-own-project.md)).
- `beara_bones/`: the Django site (`home`, `data`, `learning`); `data` reads the published marts. `orchestration` is Dagster's side of the nightly refresh ([ADR-0024](docs/adr/0024-dagster-runs-the-refresh.md)); the site never imports it.
- `js_tests/`: unit tests of the site's JavaScript, which is ES modules with no build step ([ADR-0019](docs/adr/0019-javascript-modules-without-a-build.md)).
- `tests/`: pytest for `football/` and the real Soda and dbt chain. Each Django app has its own `tests/`. pytest runs them all.

## Commands

Run from the repo root. Tests need Postgres running (`service postgresql start`).

```bash
make test                 # everything but the browser tests, in parallel
make coverage             # the same, with the coverage floor CI enforces
make test-site            # the site without the pipeline's packages, as the web service runs it (ADR-0020)
make typecheck            # mypy, strict (also in pre-commit)
make dbt-checks           # dbt project structure (ADR-0018)
make test-js              # Biome, TypeScript and node --test over the JavaScript (ADR-0019)
make test-store           # against a real S3 store, Garage (needs Docker and rclone; run when storage code changes)
make lighthouse           # speed budgets, on the site served as in production (run when a page gains weight; ADR-0022)
make test-e2e             # Playwright browser tests (slow; run when templates or JS change)
uv run pre-commit run --all-files
uv run pytest beara_bones/data/tests/test_admin.py   # some tests: a path, path::ClassName, or -k word
DJANGO_SETTINGS_MODULE=beara_bones.settings.dev uv run python beara_bones/manage.py makemigrations --check
```

Use `uv` for everything (`uv add`, `uv run`), from the repo root; a package only the pipeline needs goes in with `uv add --package football --optional pipeline <name>`; the lockfile is enforced in CI.

## Rules

- **Test first.** Write the failing test, watch it fail for the right reason, then write the code.
- **Never edit the golden files by hand.** `tests/fixtures/marts/golden/` pins the site's JSON byte for byte. After a deliberate change, rewrite them with `UPDATE_MARTS_GOLDEN=1` and review the diff.
- **Every served mart has an enforced contract and the `serving` tag**, and is listed in `football.gates.SERVING_MARTS`. Its `managed = False` Django model must match the contract; a test checks.
- **Describe every model and serving column** for a stranger: they are public ([ADR-0017](docs/adr/0017-dbt-docs-from-made-up-fixtures.md)). A structure rule broken on purpose gets a line in `dbt_checks/seeds/` with the reason.
- **Read one serving table per SQL statement** ([ADR-0008](docs/adr/0008-one-serving-table-per-statement.md)). No joins or `select_related` across `serving.*`.
- **New columns on live tables get a `db_default`**, so the old code still running during `make deploy` can insert rows.
- **Never log or commit secrets**: the RapidAPI key, the Telegram token, the Kuma push URLs (their last segment is a token), the S3 keys. Pass passwords to subprocesses through a passfile or the child's environment, never its command line.
- **Cite decisions as ADRs.** A choice that would surprise a reader gets a new file in `docs/adr/`; code cites `ADR-NNNN`.
- **Docs change with the code.** A new setting goes in `.env.example` and the settings table in `docs/development.md`; an operational change in `docs/deployment.md`.

## Writing

Plain British English, short sentences, no jargon a reader would have to look up. Docs say what happens and why, then the command.

## Commits and pull requests

- Subject: imperative mood, sentence case, no full stop at the end, at most about 72 characters ("Copy backups off the Pi nightly and test a restore monthly").
- Body: why the change was made and anything a reviewer can't see in the diff, wrapped at about 72 columns.
- One logical change per commit; the tests and docs travel with the code they cover.
- A pull request says what changes, how to roll it out (migrations, settings, admin steps on the Pi) and how it was tested.
