from django.db import models
from django.db.models import JSONField, Value


class League(models.Model):
    """API league id and display name. Used for pipeline and dashboard dropdowns."""

    id = models.IntegerField(
        primary_key=True,
    )  # API league id (e.g. 39 = Premier League)
    name = models.CharField(max_length=255)
    order = models.PositiveSmallIntegerField(default=0, help_text="Dropdown order")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.name


class SeasonQuerySet(models.QuerySet["Season"]):
    def current(self) -> Season | None:
        """The season flagged as current, or the newest one if none is flagged."""
        season: Season | None = self.filter(is_current=True).first() or self.order_by("-api_year").first()
        return season


class Season(models.Model):
    """Season by API year with display label (e.g. 2025 -> 2025/26).

    One season is current: the pipeline refreshes it. Every other season is finished,
    its data is static, so routine refreshes skip it (backfill one from the admin).
    """

    api_year = models.IntegerField(unique=True)  # What the API uses (e.g. 2025)
    display = models.CharField(max_length=20)  # e.g. "2025/26"
    order = models.PositiveSmallIntegerField(
        default=0,
        help_text="Dropdown order, higher = more recent",
    )
    is_current = models.BooleanField(
        "current season",
        default=False,
        help_text="The season in progress. Pipeline refreshes fetch only this one; "
        "other seasons are treated as finished. Ticking it unticks the others.",
    )

    objects = SeasonQuerySet.as_manager()

    class Meta:
        ordering = ["-api_year"]

    def __str__(self):
        return self.display

    @property
    def is_finished(self) -> bool:
        return not self.is_current

    def save(self, *args, **kwargs):
        from django.db import transaction

        with transaction.atomic():
            if self.is_current:
                Season.objects.filter(is_current=True).exclude(pk=self.pk).update(is_current=False)
            super().save(*args, **kwargs)


class PipelineRun(models.Model):
    """Tracks executions of the football data pipeline per League×Season."""

    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Running"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    league_id = models.IntegerField(null=True, blank=True, help_text="API league id")
    season_year = models.IntegerField(
        null=True,
        blank=True,
        help_text="Season year as used by the API (e.g. 2025).",
    )
    source = models.CharField(
        max_length=50,
        blank=True,
        help_text="Trigger source, e.g. admin_button, mgmt_cmd, api_refresh, cli.",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RUNNING,
    )
    error_summary = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    # What the stage reported (football.stages.StageResult); empty on runs from before it was kept and on
    # failures that never reached the stage's result. The database defaults (db_default) let code from
    # before these columns, such as a worker mid-deploy, still insert runs.
    batch_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Shared by every run of one command invocation, and the publish_log run_id of its publish.",
    )
    pull_id = models.CharField(max_length=100, blank=True, db_default="", help_text="The raw pull this run decided.")
    rows = models.IntegerField(null=True, blank=True, help_text="Fixtures in the pull.")
    timings = models.JSONField(
        default=dict,
        db_default=Value({}, JSONField()),
        blank=True,
        help_text="Seconds per stage step, e.g. pull, dlt, dbt.",
    )
    failures = models.JSONField(
        default=list, db_default=Value([], JSONField()), blank=True, help_text="Gate failures: tool, check and detail."
    )

    class Meta:
        ordering = ["-started_at", "-id"]
        indexes = [
            models.Index(fields=["league_id", "season_year", "started_at"]),
        ]

    def __str__(self) -> str:
        scope = []
        if self.league_id is not None:
            scope.append(f"league={self.league_id}")
        if self.season_year is not None:
            scope.append(f"season={self.season_year}")
        scope_str = " ".join(scope) if scope else "global"
        return f"PipelineRun({scope_str}, status={self.status})"


# The read models over the pipeline's serving.* tables, Fixture among them, live in their own module;
# importing them here registers them with the app (they are managed = False: Django never creates
# those tables).
from .serving_models import SERVING_MODELS, Fixture  # noqa: E402, F401
