"""Add Fixture.stage and tag stored playoff fixtures.

A round named "Regular Season - N" (or left blank) is regular season; any other round
("Final", "Play-offs", ...) is a playoff. Same rule as football.rounds.round_stage.
"""

from importlib import import_module

from django.db import migrations, models
from django.db.models import Q

# SQLite adds this column by rebuilding data_fixture, which breaks the views on it, so
# they are dropped first and recreated afterwards (unchanged) with 0004's helpers.
_views = import_module("data.migrations.0004_fixture_result_and_team_game_views")


def tag_playoffs(apps, schema_editor):
    Fixture = apps.get_model("data", "Fixture")
    Fixture.objects.exclude(Q(league_round="") | Q(league_round__istartswith="Regular Season")).update(
        stage="playoff",
    )


class Migration(migrations.Migration):
    atomic = False  # MariaDB/MySQL cannot roll back DDL (views); as in 0004

    dependencies = [
        ("data", "0005_season_is_current"),
    ]

    operations = [
        migrations.RunPython(_views.drop_views, _views.create_views),
        migrations.AddField(
            model_name="fixture",
            name="stage",
            field=models.CharField(
                choices=[("regular", "Regular season"), ("playoff", "Playoff")],
                db_index=True,
                default="regular",
                help_text="Set from the round name when loaded: 'Regular Season - N' is regular, "
                "anything else is a playoff.",
                max_length=10,
            ),
        ),
        migrations.RunPython(tag_playoffs, migrations.RunPython.noop),
        migrations.RunPython(_views.create_views, _views.drop_views),
    ]
