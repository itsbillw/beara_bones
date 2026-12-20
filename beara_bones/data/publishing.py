"""
The Django side of publishing the football marts: the Postgres conninfo the publisher needs, the
dashboard cache bump after a good publish, and the alert after a bad one.
"""

import logging

from django.conf import settings
from psycopg.conninfo import make_conninfo

from football import notify
from football.serving import PublishResult, publish_marts
from football.warehouse import duckdb_path

logger = logging.getLogger(__name__)


def serving_conninfo() -> str:
    """A libpq conninfo for the default database; under Django tests, that is the test database."""
    from django.db import connection

    # connection.settings_dict is settings.DATABASES["default"] with NAME swapped for the test
    # database once it exists; fall back to settings when no connection has been configured.
    db = connection.settings_dict or settings.DATABASES["default"]
    params = {
        "dbname": db.get("NAME"),
        "user": db.get("USER"),
        "password": db.get("PASSWORD"),
        "host": db.get("HOST"),
        "port": db.get("PORT"),
    }
    conninfo: str = make_conninfo(**{key: value for key, value in params.items() if value not in (None, "")})
    return conninfo


def publish(run_id: str) -> PublishResult:
    """
    Publish the marts into Postgres serving.*. On success bump the dashboard cache version; on a
    gate failure send one alert and return the result. Only gate failures are returned: anything else
    (Postgres down, a mart missing) raises, for the caller to report.
    """
    result = publish_marts(duckdb_path(), serving_conninfo(), run_id=run_id)
    if result.published:
        from data.cache_utils import invalidate_football_dashboard_cache

        invalidate_football_dashboard_cache()
    else:
        notify.notify(f"Football publish failed: {result.failures[0]}")
    return result


def publish_at_end(command_stdout) -> PublishResult | None:
    """Publish once, under the lock the caller holds. A good publish prints nothing: the caller folds
    str(result) into its one summary line. A failed one prints its own line, with the first failure,
    and returns the result (None after an error other than gate failures, which is logged and alerted,
    never raised: the run's outcomes stand)."""
    import logging
    import uuid

    from football import notify

    try:
        # A batch spans many PipelineRuns, so the publish log gets a fresh id of its own.
        result = publish(str(uuid.uuid4()))
    except Exception as exc:
        logging.getLogger(__name__).exception("Football publish failed")
        notify.notify(f"Football publish failed: {exc}")
        command_stdout.write(f"not published: {exc}")
        return None
    if not result.published:
        command_stdout.write(str(result))
    return result


def published_suffix(result: PublishResult | None) -> str:
    """'; published 12 tables, ...' for a run's summary line after a good publish, else ''."""
    return f"; {result}" if result is not None and result.published else ""
