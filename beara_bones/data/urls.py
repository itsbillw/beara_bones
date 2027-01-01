"""URL routing for the data app."""

from django.urls import path

from . import admin_views
from .views import (
    crest_serve,
    data_page,
    data_refresh,
    elo_api,
    elo_club_api,
    h2h_api,
    how_it_works,
    link_preview,
    pipeline_activity,
    pipeline_status,
    season_api,
    season_tables_api,
)

app_name = "data"
urlpatterns = [
    path("data", data_page, name="data"),
    path("data/how-it-works", how_it_works, name="how_it_works"),
    path("data/preview.jpg", link_preview, name="preview"),
    path("data/api/season", season_api, name="season_api"),
    path("data/api/season/tables", season_tables_api, name="season_tables_api"),
    path("data/api/h2h", h2h_api, name="h2h_api"),
    path("data/api/elo", elo_api, name="elo_api"),
    path("data/api/elo/club", elo_club_api, name="elo_club_api"),
    path("data/crest/<int:team_id>/", crest_serve, name="crest"),
    path("data/refresh", data_refresh, name="data_refresh"),
    path("data/pipeline/status", pipeline_status, name="pipeline_status"),
    path("data/pipeline/activity", pipeline_activity, name="pipeline_activity"),
    path("admin/data/pipeline/", admin_views.pipeline_control, name="admin_pipeline"),
    path(
        "admin/data/pipeline/refresh/",
        admin_views.pipeline_refresh,
        name="admin_pipeline_refresh",
    ),
    path(
        "admin/data/pipeline/rebuild/",
        admin_views.pipeline_rebuild,
        name="admin_pipeline_rebuild",
    ),
]
