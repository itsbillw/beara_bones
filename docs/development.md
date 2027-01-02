# Working on the code

How to run, test and change beara_bones once it's [on your machine](../README.md#try-it-on-your-machine). The rules a change has to follow are in [AGENTS.md](../AGENTS.md).

## Before your first change

Install the git hooks. They check your code on every commit and run the full tests on every push:

```bash
make install-hooks
```

`make check` runs the same checks and tests by hand.

## Commands

`make help` lists nearly everything. The common ones:

| Command              | What it does                                                                                   |
| -------------------- | ---------------------------------------------------------------------------------------------- |
| `make db-up`         | Start Postgres 17 in Docker and wait until it is ready                                         |
| `make db-down`       | Stop it; the data stays                                                                        |
| `make run-dev`       | Start the site for development                                                                 |
| `make serve-granian` | Start it on the web server production uses, with development settings                          |
| `make check`         | Lint, `make test` and `make test-js`; run before pushing                                       |
| `make test`          | All tests but the browser ones, in parallel                                                    |
| `make test-js`       | Lint, type-check and test the JavaScript (needs Node 22.19 or later)                           |
| `make test-e2e`      | Browser tests                                                                                  |
| `make test-site`     | The site's tests without the pipeline's packages, as the server runs it                        |
| `make test-store`    | Test against a real S3 store, Garage (needs Docker and rclone)                                 |
| `make coverage`      | All tests, with a coverage report                                                              |
| `make lint`          | Formatting, types and security checks, through pre-commit                                      |
| `make dbt-checks`    | Check the structure of the football calculations (needs `hub.getdbt.com`)                      |
| `make typecheck`     | Types only: strict for the site, pipeline and scripts, relaxed for tests                       |
| `make lighthouse`    | Check the pages against their speed budgets (needs Chrome and Node)                            |
| `make audit`         | Check the locked packages for known vulnerabilities ([ADR-0021](adr/0021-dependency-audit.md)) |

Two of these need help in a cloud session, where parts of the internet are blocked:

- **`make test-store`** works after `apt-get install rclone` and starting `dockerd`.
- **`make dbt-checks`** downloads from `hub.getdbt.com`. If that is blocked, run it in a copy of the repo: clone tag `v1.4.1` of `dbt-labs/dbt-project-evaluator` and tag `1.3.0` of `dbt-labs/dbt-utils` from GitHub, name the two folders with `local:` in `dbt_checks/packages.yml`, and set the evaluator's own `packages.yml` to `packages: []`. Never commit those edits.

Change `uv.lock` only with uv 0.13.5 or later. An older one, such as 0.11, writes the file in an older format.

All the tests need Postgres running. To run only some, name a file, a class or a word:

```bash
uv run pytest beara_bones/data/tests/test_admin.py
uv run pytest -k standings
```

Each run makes databases of its own, so you can run a few tests while a longer run is going. Two full runs at once still slow each other down, because one already uses every processor core. And `make coverage` can't run twice at once in the same folder: both would write the same coverage files.

A run that is killed outright leaves its databases behind. They are small and do no harm. To list them, run `psql -l` and look for names that start with `test_`; `dropdb <name>` removes one.

### Testing a commit while you work on

A run reads the files in its folder, so don't edit them meanwhile. To test a commit and carry on working, run the tests in a second copy of it, and remove the copy afterwards:

```bash
git worktree add --detach ../beara_check HEAD
(cd ../beara_check && make test)
git worktree remove ../beara_check
```

No test reaches the internet, so your `.env` can hold real keys. A test that tries fails with "This test tried to reach the internet" and the address: give it a made-up answer instead. This covers the tests' own connections, not those of the browser or of other programs that a test starts. If Postgres isn't on `localhost`, give `DB_HOST` as an IP address, because names elsewhere aren't looked up ([`tests/no_internet.py`](../tests/no_internet.py)).

## Made-up data

Two commands fill an empty site, so that you never need real data to work on it:

```bash
uv run python beara_bones/manage.py seed_demo_football   # a league, published like a real one
uv run python beara_bones/manage.py seed_demo_about_me   # the About me page, as Robin Sample
```

Both refuse where `DEBUG` is off, as on the live site, unless given `--force`. The second also refuses, forced or not, if the About me form holds anybody but Robin, so it can't write over the owner's text. Running it again puts Robin back as new.

## Browser tests

They need Chromium once: `uv run playwright install chromium`. They load each page, then try the theme toggle, menus, mobile navigation, signing in, and the football page's tables, cards and charts. Any error in the browser's console fails the test.

They also check every page against the WCAG 2.2 A and AA accessibility rules, in both themes. Of the admin, they check only the form for the About me page. The tool can't measure contrast where elements overlap, so check the football page's colours by eye.

## Speed budgets

`make lighthouse` serves the site as production does, with the demo league and Robin Sample's About me page in a database of its own, and loads `/`, `/data`, `/about` and `/about/me` as a mid-range phone would. It fails when a page outgrows its budget in `lighthouserc.cjs` ([ADR-0022](adr/0022-speed-budgets.md)). Reports are left in `.lighthouseci/`. If it can't find Chrome, set `CHROME_PATH`.

## Front-end conventions

- **JavaScript:** ES modules, served as written. There is no build step, and the server needs no Node ([ADR-0019](adr/0019-javascript-modules-without-a-build.md)). Modules never import each other in a circle.
- **Self-hosted files:** every script, style and icon comes from the site itself. No outside library is kept in the repo: HTMX comes with its Python package, `django-htmx`.
- **Icons:** write `{% icon "name" %}` in templates, using Bootstrap Icons names. Then rebuild the sprite with `uv run python scripts/build_icon_sprite.py <bootstrap-icons>/icons`. A test fails if an icon is missing from the sprite, or if the sprite holds one nothing uses.
- **Content Security Policy:** no inline event handlers or `eval`. An inline `<script>` needs `nonce="{{ csp_nonce }}"`.
- **Themes:** light and dark are set on `<html data-theme>` before the page first paints. Use the CSS variables, and styles and charts follow the theme by themselves.

## The README's moving picture

`docs/images/season-race.svg` is drawn from the site's own race chart. After changing the chart, load the demo league, start the site and run `uv run python scripts/build_readme_race.py`.

The site's sharing pictures come from `scripts/build_site_images.py`. It uses whatever fonts the computer has, so drawing them again elsewhere can change how every word looks.

## Settings

Settings come from environment variables, read from `.env` in the repo root. `.env.example` explains each one. The main ones:

| Variable                                                  | Purpose                                                                                                                        |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `DJANGO_SETTINGS_MODULE`                                  | `beara_bones.settings.dev` or `beara_bones.settings.prod`                                                                      |
| `DJANGO_SECRET_KEY`                                       | Required in production                                                                                                         |
| `ALLOWED_HOSTS`                                           | Comma-separated host names (production)                                                                                        |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Postgres connection; defaults `beara`, `beara`, `beara`, `127.0.0.1`, `5432` (production must set the name, user and password) |
| `RAPIDAPI_KEY`                                            | API-Football access for the pipeline                                                                                           |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`                  | Telegram alerts for failed pipeline runs, backups, deploys and pages of the live site (unset = log only)                       |
| `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`           | S3 object store. The pipeline needs it. Without it the site still runs, and clubs show their initials in place of a badge      |
| `S3_REGION`, `S3_SECURE`                                  | Signing region and HTTPS for the object store                                                                                  |
| `TASK_WORKER`                                             | `true` once a `db_worker` process runs background jobs                                                                         |
| `DAGSTER_HOME`                                            | Where Dagster keeps its history; set = every refresh is recorded there (`scripts/dagster.sh` sets it)                          |
| `CONTACT_EMAIL`, `MASTODON_URL`, `INSTAGRAM_URL`          | The owner's public contact links and `security.txt`; one left empty has no link                                                |
| `UPTIME_KUMA_URL`, `UPTIME_KUMA_STATUS_SLUG`              | Status page for the landing page's service dots                                                                                |
| `UPTIME_KUMA_PUSH_URL`                                    | Uptime Kuma push monitor the nightly refresh reports to (unset = log only)                                                     |
| `BACKUP_REMOTE`                                           | rclone remote the nightly off-site backup copies the dumps and the bucket to                                                   |
| `BACKUP_PUSH_URL`, `RESTORE_TEST_PUSH_URL`                | Uptime Kuma push monitors for the off-site backup and the twice-monthly restore test (unset = log only)                        |
| `RESTORE_TEST_DB_NAME`                                    | Scratch database the restore test loads into (default `<DB_NAME>_restore_test`)                                                |
| `RELEASE_ID`                                              | Name of the running version (unset = `git rev-parse HEAD`). Leave unset if the server deploys itself                           |
| `DEPLOY_HEALTH_URL`                                       | Where a self-deploy asks for the running version (default `http://127.0.0.1:8001/healthz`)                                     |
| `DEPLOY_PUSH_URL`                                         | Uptime Kuma push monitor the self-deploy script reports to (unset = log only)                                                  |
| `NETDATA_URL`                                             | Local Netdata agent for the About page's live vitals                                                                           |
| `CSP_REPORT_ONLY`                                         | `true` to log CSP violations instead of blocking them                                                                          |
