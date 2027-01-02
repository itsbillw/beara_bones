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

The tests share one database name, so two runs at once on the same machine break each other.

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

## Adding a card to the football page

A card can be shared: its link opens on it, and apps show a headline and a picture ([ADR-0032](adr/0032-the-site-draws-its-own-link-previews.md)). A new card needs these, each with a test first. Names are files in `beara_bones/data/` unless they say otherwise.

1. **Its word.** Add it and the card's title to `CARDS` in `share_link.py`, or to `CLUB_CHARTS` for a chart on the Team tab. The word goes in the link, so never change or remove it: links that people have sent must go on working.
2. **The card itself.** Give its `<section>` in `templates/data/data.html` a `data-card` attribute with that word, and the Share button from `templates/data/_share_button.html`. A chart on the Team tab gets its button from `chartHead` in `static/data/js/season/team.js` instead, and goes in `CLUB_CARDS` in `static/data/js/season/share.js`. A card with settings of its own, such as a view, adds them to `wordsOf` there. If there may be nothing to show, its script hides the button with `shareable(card, on)` from `static/data/js/season/dom.js`.
3. **Its headline.** Add a rule to `words_for` in `headlines.py`. Without one, a card has its own title, and borrows a headline and picture: the league table's, or the club's for a chart on the Team tab. A headline may sort and subtract the published figures, and no more ([ADR-0006](adr/0006-football-logic-in-dbt-marts.md), and ADR-0032 for the one exception).
4. **Its picture.** In `preview_facts.py`, say what it shows in `facts_for`. If it is a new kind of picture, add a function to draw it in `preview_picture.py` and name it in `paint()`. A new card on the Overview with a picture of its own gets its own place in the store of drawn pictures by itself. A new chart on the Team tab doesn't: `kind_of` in `previews.py` gives `club` for every link to a club, so they all share the club's stored picture, and a chart with a picture of its own needs a line there. Only a card that borrows the league table's picture and headline must be listed, in `_BORROW_THE_TABLE` in `previews.py`, so that it shares the table's.

The tests are `test_share_link.py`, `test_headlines.py`, `test_preview_pictures.py` and `test_previews.py` in `tests/`, and `test_sharing.py` (links) and `test_share_menu.py` (the Share button) in `beara_bones/e2e/` for the browser. Then look at the picture shrunk to 400 pixels wide, as a phone shows it.

To read headlines before releasing a change to a rule, run this. It applies the rules in your copy of the code to a running site's figures. For each league and season it prints four: the race, the bottom of the race, attack vs defence and the ratings.

```bash
uv run python beara_bones/manage.py list_headlines https://itsbillw.eu
```

It only reads the site.

### The pictures' font

The pictures use Inter, in `beara_bones/data/fonts/`, under the licence in `OFL.txt` there. Each file is cut to the letters of European names, because the repo refuses files over 500 KB. A letter outside that range draws as nothing.

To cut it again, for example to add letters: download [Inter-4.1.zip](https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip), check that `sha256sum Inter-4.1.zip` prints `9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e`, and unzip it in a folder of its own. From the repo root, run this for `Inter-Bold.otf` and again for `Inter-Medium.otf`, with the path to your unzipped copy:

```bash
uvx --from fonttools==4.69.1 pyftsubset path/to/extras/otf/Inter-Bold.otf \
  --output-file=beara_bones/data/fonts/Inter-Bold.otf --layout-features= \
  --unicodes="U+0020-024F,U+1E00-1EFF,U+2013,U+2014,U+2018,U+2019,U+201C,U+201D,U+2026,U+2212"
```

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
