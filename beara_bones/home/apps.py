"""Home app: main pages (index, data, about, poem)."""

from django.apps import AppConfig
from django.core.signals import got_request_exception


class HomeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "home"

    def ready(self) -> None:
        from home.error_alerts import page_failed

        got_request_exception.connect(page_failed, dispatch_uid="error-alerts")
