# ADR-0005: Postgres in every environment, at one major version

**Status:** Accepted (Project B, December 2026; backfilled). The design is in git: `git show f9398f3:docs/superpowers/specs/2026-12-19-postgres-design.md`.

**Note, 28 December 2026:** the learning search that this record mentions went with the learning vault ([ADR-0030](0030-the-learning-vault-is-removed.md)).

## Context

Development and CI ran SQLite while production ran MariaDB, so engine-specific code (full-text search, view migrations, backups) first met its real engine on deploy.

## Decision

Postgres is the only engine the code supports, in development, CI and production, at one pinned major version per environment. SQLite and MariaDB paths were removed after a counted, rehearsed cutover.

Why Postgres and not MariaDB everywhere: it is the usual choice for Django and for data work, so readers of the repo expect it, and its search, JSON and window functions are better.

## Consequences

- Learning search uses Postgres full-text search; backups are `pg_dump`, and `backup_db` refuses a `pg_dump` older than the server.
- The serving marts can be copied straight into Postgres ([ADR-0007](0007-atomic-publish.md)).
- Tests need a running Postgres (`service postgresql start` locally; a service container in CI).
