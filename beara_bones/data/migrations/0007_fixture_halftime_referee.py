"""Add half-time score and referee to Fixture.

Existing rows get nulls and a blank referee. To fill them from the raw JSON already in the
object store (no API calls): `manage.py rebuild_football_from_storage --from-raw`.
"""

from importlib import import_module

from django.db import migrations, models

# SQLite adds columns by rebuilding data_fixture, which breaks the views on it, so they are
# dropped first and recreated afterwards (unchanged) with 0004's helpers, as in 0006.
_views = import_module("data.migrations.0004_fixture_result_and_team_game_views")


class Migration(migrations.Migration):
    atomic = False  # MariaDB/MySQL cannot roll back DDL (views); as in 0004

    dependencies = [
        ("data", "0006_fixture_stage"),
    ]

    operations = [
        migrations.RunPython(_views.drop_views, _views.create_views),
        migrations.AddField(
            model_name="fixture",
            name="halftime_home",
            field=models.IntegerField(blank=True, null=True, verbose_name="half-time home goals"),
        ),
        migrations.AddField(
            model_name="fixture",
            name="halftime_away",
            field=models.IntegerField(blank=True, null=True, verbose_name="half-time away goals"),
        ),
        migrations.AddField(
            model_name="fixture",
            name="referee",
            field=models.CharField(
                blank=True,
                help_text="As the API gives it, e.g. 'Thomas Bramall, England'. Often blank for older seasons.",
                max_length=255,
            ),
        ),
        migrations.RunPython(_views.create_views, _views.drop_views),
    ]
