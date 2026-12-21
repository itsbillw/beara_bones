"""Row counts per model, to prove the move to Postgres lost nothing."""

from django.apps import apps

# Passed to ``dumpdata --exclude``: rebuilt by migrate (contenttypes, permissions), disposable
# (sessions, axes' sign-in attempt records) or tied to the old database's queue (task rows).
CUTOVER_EXCLUDES: tuple[str, ...] = (
    "contenttypes",
    "auth.permission",
    "sessions",
    "axes",
    "django_tasks_database",
)


def model_counts() -> dict[str, int]:
    """Return ``{"app.Model": row count}`` for every concrete, managed model.

    Auto-created many-to-many through tables are included (for example ``"auth.User_groups"``),
    so a before/after diff also covers link rows.
    """
    return {
        model._meta.label: model._default_manager.count()
        for model in apps.get_models(include_auto_created=True)
        if not model._meta.proxy and model._meta.managed
    }
