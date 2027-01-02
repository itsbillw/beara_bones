# beara_bones

[![CI](https://github.com/itsbillw/beara_bones/actions/workflows/ci.yml/badge.svg)](https://github.com/itsbillw/beara_bones/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/itsbillw/beara_bones/badge)](https://scorecard.dev/viewer/?uri=github.com/itsbillw/beara_bones)
[![MIT licence](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

**A football data pipeline and personal website, running on one Raspberry Pi 4 for about €0.75 a month in electricity.**

Every night it downloads the latest results, keeps the raw answers untouched and checks them with two separate tools. Then it works out every table, streak and rating, and swaps the finished set into the site in one go. If a check fails, visitors keep seeing the last good data.

[See the football page](https://itsbillw.eu/data) · [See how the last run went](https://itsbillw.eu/data/how-it-works) · [Browse the data model](https://itsbillw.github.io/beara_bones/)

![Twenty made-up teams change places in the league, matchweek by matchweek, until the final table](docs/images/season-race.svg)

## What's interesting here

- **The checks can say no.** dbt and Soda, two data-testing tools, both have to pass before a season's results are used. A check that crashes counts as a failure ([why](docs/adr/0004-fail-closed-gates.md)).
- **Dagster runs the nightly refresh and records how it went.** It lists the downloads, the tables that dbt built with dbt's tests of them, and whether every league passed its checks, so a bad night can be traced to its cause. It wraps the same code as the commands, so the pipeline also runs without it ([why](docs/adr/0024-dagster-runs-the-refresh.md)).
- **Every download is kept as it arrived.** The whole warehouse can be rebuilt from those files without asking the football API again ([why](docs/adr/0003-write-once-raw-layer.md)).
- **Visitors never see a half-finished update.** All 17 tables the site reads change over in a single step ([why](docs/adr/0007-atomic-publish.md)).
- **The race runs without waiting for the server.** The browser gets the whole season at once, in plain JavaScript with no framework and no build step ([why](docs/adr/0019-javascript-modules-without-a-build.md)).
- **It releases itself.** The Pi picks up each change to `main` once its tests have passed, and goes back to the old version if the new one doesn't start, unless the database has already changed ([why](docs/adr/0023-self-deploying.md)).
- **The reasoning is written down.** [Short decision records](docs/adr/README.md) say what was chosen, and what it costs.

## How it works

```mermaid
flowchart LR
    api["API-Football"] --> raw
    subgraph dagster["Dagster starts this every night and records how it went"]
        raw[("Raw answers,<br>kept as received")]
        raw --> warehouse[("DuckDB<br>warehouse")]
        warehouse --> checks{"dbt and Soda<br>checks"}
        checks -- pass --> facts["Tables, form,<br>records, ratings"]
        facts --> postgres[("Postgres")]
    end
    postgres --> site["The site"]
    checks -- fail --> alert["Telegram alert.<br>The site keeps the<br>last good data"]
```

[docs/pipeline.md](docs/pipeline.md) follows a result all the way through.

## Try it on your machine

You need [uv](https://docs.astral.sh/uv/), which fetches Python for you, and [Docker](https://docs.docker.com/get-started/get-docker/), which runs the database. You don't need an API key: the demo league is made up.

```bash
git clone https://github.com/itsbillw/beara_bones.git
cd beara_bones
uv sync
cp .env.example .env

make db-up
uv run python beara_bones/manage.py migrate
uv run python beara_bones/manage.py seed_demo_football
uv run python beara_bones/manage.py seed_demo_about_me
make run-dev
```

Then open **<http://127.0.0.1:8000/data>** and press play on the season race.

To sign in, stop the server and make yourself an account with `uv run python beara_bones/manage.py createsuperuser`. Then start it again, and press **Owner sign-in** at the bottom of any page.

**If something isn't right**

| What you see                                 | What to do                                                                                                           |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| "No fixtures for this league and season yet" | The demo league is missing: run `uv run python beara_bones/manage.py seed_demo_football` again                       |
| `make db-up` says port 5432 is in use        | Set `DB_PORT=5433` in `.env` and run it again                                                                        |
| You don't have Docker                        | Point the `DB_*` lines in `.env` at any Postgres 17 where a `beara` user can create databases, and skip `make db-up` |

## What's on the site

- **[Football](https://itsbillw.eu/data):** the season race, a table you can wind back to any week, a page for each team with its form, fixtures and head-to-heads, and season records.
- **[How this works](https://itsbillw.eu/data/how-it-works):** the pipeline in public, with its latest runs and what the checks caught.
- **[Home](https://itsbillw.eu):** what else runs on the Pi, and whether it's up.
- **[About](https://itsbillw.eu/about):** how the site is built. It can also lead to a page about its owner, which stays hidden until the owner shows it.

## Find your way around

| Folder            | What's in it                                                       |
| ----------------- | ------------------------------------------------------------------ |
| `football/`       | The pipeline: download, store, check, publish                      |
| `data_modelling/` | The football logic, as dbt models                                  |
| `beara_bones/`    | The Django site, and the nightly run in Dagster (`orchestration/`) |
| `tests/`          | The pipeline's tests. Each part of the site has its own `tests/`   |
| `docs/`           | The guides below                                                   |

| I want to...                  | Read                                       |
| ----------------------------- | ------------------------------------------ |
| Change the code and run tests | [docs/development.md](docs/development.md) |
| Load real football data       | [docs/pipeline.md](docs/pipeline.md)       |
| Run it on my own server       | [docs/deployment.md](docs/deployment.md)   |
| Know why it's built this way  | [docs/adr/](docs/adr/README.md)            |
| Follow the repo's conventions | [AGENTS.md](AGENTS.md)                     |

**Built with** Django, HTMX, Postgres, DuckDB, dbt, dlt, Soda, Dagster, Garage and uv, on Python 3.14.

## Licence

[MIT](LICENSE). The football data and team crests come from API-Football and belong to their owners, so the licence doesn't cover them. The Inter font in `beara_bones/data/fonts/` is under the [SIL Open Font License](beara_bones/data/fonts/OFL.txt).
