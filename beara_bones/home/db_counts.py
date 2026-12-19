"""Row counts per model, to prove the MariaDB-to-Postgres cutover lost nothing."""

from django.apps import apps

# Passed to ``dumpdata --exclude``: rebuilt by migrate (contenttypes, permissions), disposable
# (sessions) or tied to the old database's queue (task rows).
CUTOVER_EXCLUDES: tuple[str, ...] = ("contenttypes", "auth.permission", "sessions", "django_tasks_database")


def model_counts() -> dict[str, int]:
    """Return ``{"app.Model": row count}`` for every concrete, managed model.

    Auto-created many-to-many through tables are not listed; their rows travel with the parent
    models in a dump.
    """
    return {
        model._meta.label: model._default_manager.count()
        for model in apps.get_models()
        if not model._meta.proxy and model._meta.managed
    }
