from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from football.seasons import CALENDAR, SPLIT, season_label

from .models import Fixture, League, Season
from .pipeline_service import enqueue_pipeline_refresh

_IN_MESSAGE = {SPLIT: "August–May", CALENDAR: "calendar-year"}


@admin.register(League)
class LeagueAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "calendar", "order")
    list_editable = ("calendar",)
    ordering = ("order", "id")


@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ("api_year", "display", "is_current", "is_current_calendar", "order")
    ordering = ("-api_year",)
    actions = ("make_current", "make_current_calendar", "refresh_seasons")

    def _make_current(self, request: HttpRequest, queryset: QuerySet[Season], flag: str, calendar: str) -> None:
        if queryset.count() != 1:
            self.message_user(request, "Select exactly one season to make current.", messages.ERROR)
            return
        season = queryset.get()
        setattr(season, flag, True)
        season.save()
        label = season_label(season.api_year, calendar)
        self.message_user(
            request,
            f"{label} is now the current season for {_IN_MESSAGE[calendar]} leagues. "
            "Refreshes fetch only it for them; their other seasons count as finished.",
        )

    @admin.action(description="Make current for August–May leagues")
    def make_current(self, request: HttpRequest, queryset: QuerySet[Season]) -> None:
        self._make_current(request, queryset, "is_current", League.Calendar.SPLIT)

    @admin.action(description="Make current for calendar-year leagues")
    def make_current_calendar(self, request: HttpRequest, queryset: QuerySet[Season]) -> None:
        self._make_current(request, queryset, "is_current_calendar", League.Calendar.CALENDAR)

    @admin.action(description="Fetch data for the selected seasons (backfill)")
    def refresh_seasons(self, request: HttpRequest, queryset: QuerySet[Season]) -> None:
        years = sorted(queryset.values_list("api_year", flat=True))
        result = enqueue_pipeline_refresh(source="admin_backfill", seasons=years)
        if result["status"] == "already_running":
            self.message_user(
                request,
                "Pipeline already in progress or waiting to start. Try again when it finishes.",
                messages.WARNING,
            )
            return
        labels = ", ".join(str(s) for s in queryset.order_by("api_year"))
        self.message_user(request, f"Pipeline refresh started for {labels}.")


@admin.register(Fixture)
class FixtureAdmin(admin.ModelAdmin):
    """Read-only: the fixtures the site serves, from the pipeline's serving.fct_matches (replaced on every publish)."""

    list_display = (
        "fixture_id",
        "league_id",
        "league_season",
        "home_team_name",
        "away_team_name",
        "league_round",
        "stage",
        "goals_display",
    )
    list_filter = ("league_id", "league_season", "stage")
    search_fields = ("home_team_name", "away_team_name", "league_name", "referee")
    # A filtered page would otherwise also COUNT(*) every league-season's fixtures (about 427k on the Pi).
    show_full_result_count = False
    fields = (
        "fixture_id",
        "date",
        "timestamp",
        "venue_id",
        "venue_name",
        "status_short",
        "status_long",
        "league_id",
        "league_name",
        "league_season",
        "league_round",
        "home_team_id",
        "home_team_name",
        "away_team_id",
        "away_team_name",
        "goals_home",
        "goals_away",
        "halftime_home",
        "halftime_away",
        "referee",
        "stage",
        "state",
        "k",
    )
    readonly_fields = fields

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Fixture | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Fixture | None = None) -> bool:
        return False

    @admin.display(description="Score")
    def goals_display(self, obj: Fixture) -> str:
        if obj.goals_home is not None and obj.goals_away is not None:
            return f"{obj.goals_home}-{obj.goals_away}"
        return "-"
