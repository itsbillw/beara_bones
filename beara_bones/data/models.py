from typing import Any

from django.db import models
from django.db.models import JSONField, Value

from football import seasons


class League(models.Model):
    """API league id and display name. Used for pipeline and dashboard dropdowns.

    Its calendar says which current season the pipeline refreshes for it (Season.is_current or
    Season.is_current_calendar) and how its seasons are labelled ("2026/27" or "2026").
    """

    class Calendar(models.TextChoices):
        SPLIT = seasons.SPLIT, "August–May"
        CALENDAR = seasons.CALENDAR, "Calendar year"

    id = models.IntegerField(
        primary_key=True,
    )  # API league id (e.g. 39 = Premier League)
    name = models.CharField(max_length=255)
    order = models.PositiveSmallIntegerField(default=0, help_text="Dropdown order")
    calendar = models.CharField(
        max_length=10,
        choices=Calendar.choices,
        default=Calendar.SPLIT,
        db_default=Calendar.SPLIT,
        help_text="August–May leagues follow the August–May current season; calendar-year leagues their own.",
    )

    class Meta:
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: Any, **kwargs: Any) -> None:
        super().save(*args, **kwargs)
        from data.cache_utils import invalidate_football_dashboard_cache

        invalidate_football_dashboard_cache()  # cached payloads carry season labels in this calendar

    def season_label(self, year: int) -> str:
        return seasons.season_label(year, self.calendar)


def season_label_for(league_id: int | None, year: int) -> str:
    """The season's label in the league's calendar; August–May for a league not in Admin."""
    calendar = League.objects.filter(id=league_id).values_list("calendar", flat=True).first() if league_id else None
    return seasons.season_label(year, calendar or seasons.SPLIT)


class SeasonQuerySet(models.QuerySet["Season"]):
    def current(self, calendar: str = seasons.SPLIT) -> Season | None:
        """The season flagged current for leagues on this calendar, or the newest one if none is flagged."""
        flag = "is_current_calendar" if calendar == seasons.CALENDAR else "is_current"
        season: Season | None = self.filter(**{flag: True}).first() or self.order_by("-api_year").first()
        return season


class Season(models.Model):
    """Season by API year with display label (e.g. 2025 -> 2025/26).

    Each league calendar has one current season: is_current for August–May leagues,
    is_current_calendar for calendar-year ones. The pipeline refreshes each league's; the
    others are finished, their data static, so routine refreshes skip them (backfill one
    from the admin). ``display`` is the August–May label; League.season_label labels by calendar.
    """

    api_year = models.IntegerField(unique=True)  # What the API uses (e.g. 2025)
    display = models.CharField(max_length=20)  # e.g. "2025/26"
    order = models.PositiveSmallIntegerField(
        default=0,
        help_text="Dropdown order, higher = more recent",
    )
    is_current = models.BooleanField(
        "current (August–May)",
        default=False,
        help_text="The season in progress for August–May leagues. Pipeline refreshes fetch only this one "
        "for them; other seasons are treated as finished. Ticking it unticks the others.",
    )
    is_current_calendar = models.BooleanField(
        "current (calendar year)",
        default=False,
        db_default=False,
        help_text="The season in progress for calendar-year leagues. Ticking it unticks the others.",
    )

    objects = SeasonQuerySet.as_manager()

    class Meta:
        ordering = ["-api_year"]

    def __str__(self) -> str:
        return self.display

    @property
    def is_finished(self) -> bool:
        return not (self.is_current or self.is_current_calendar)

    def save(self, *args: Any, **kwargs: Any) -> None:
        from django.db import transaction

        with transaction.atomic():
            if self.is_current:
                Season.objects.filter(is_current=True).exclude(pk=self.pk).update(is_current=False)
            if self.is_current_calendar:
                Season.objects.filter(is_current_calendar=True).exclude(pk=self.pk).update(is_current_calendar=False)
            super().save(*args, **kwargs)


def current_seasons_label() -> str:
    """What a routine refresh fetches: one label per calendar that has leagues, e.g. '2026/27 and 2026'."""
    in_use = set(League.objects.values_list("calendar", flat=True)) or {seasons.SPLIT}
    labels = []
    for calendar in (seasons.SPLIT, seasons.CALENDAR):
        if calendar not in in_use:
            continue
        season = Season.objects.current(calendar)
        if season is not None:
            labels.append(seasons.season_label(season.api_year, calendar))
    return " and ".join(labels)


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
from .serving_models import SERVING_MODELS as SERVING_MODELS  # noqa: E402
from .serving_models import Fixture as Fixture  # noqa: E402
