"""Fixture moves onto the pipeline's serving.fct_matches; data_fixture is dropped (Project D, part 2).

Database: drop the two Metabase-era views over data_fixture (data_fixture_result, data_team_game),
then data_fixture itself. Nothing reads them now: the site reads serving.*. ``make deploy`` backs the
database up before it migrates. Migrating back recreates an empty data_fixture and the views.

State: Fixture becomes a managed = False model on serving.fct_matches (the pipeline owns that table;
Django never creates it), keyed by the mart's match_key, and replaces ServingMatch.
"""

from importlib import import_module

from django.db import migrations, models

_views = import_module("data.migrations.0004_fixture_result_and_team_game_views")


class Migration(migrations.Migration):
    dependencies = [
        ("data", "0008_serving_read_models"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(_views.drop_views, _views.create_views),
                migrations.DeleteModel(name="Fixture"),
            ],
            state_operations=[
                migrations.DeleteModel(name="Fixture"),
            ],
        ),
        migrations.DeleteModel(name="ServingMatch"),
        migrations.CreateModel(
            name="Fixture",
            fields=[
                ("league", models.BigIntegerField()),
                ("season", models.BigIntegerField()),
                ("fixture_id", models.BigIntegerField()),
                ("date", models.DateTimeField(null=True)),
                ("timestamp", models.BigIntegerField(null=True)),
                ("venue_id", models.BigIntegerField(null=True)),
                ("venue_name", models.TextField(null=True)),
                ("status_short", models.TextField(null=True)),
                ("status_long", models.TextField(null=True)),
                ("league_id", models.BigIntegerField(null=True)),
                ("league_name", models.TextField(null=True)),
                ("league_season", models.BigIntegerField(null=True)),
                ("league_round", models.TextField(null=True)),
                ("home_team_id", models.BigIntegerField(null=True)),
                ("home_team_name", models.TextField(null=True)),
                ("away_team_id", models.BigIntegerField(null=True)),
                ("away_team_name", models.TextField(null=True)),
                ("goals_home", models.BigIntegerField(null=True)),
                ("goals_away", models.BigIntegerField(null=True)),
                ("halftime_home", models.BigIntegerField(null=True, verbose_name="half-time home goals")),
                ("halftime_away", models.BigIntegerField(null=True, verbose_name="half-time away goals")),
                ("referee", models.TextField(null=True)),
                (
                    "stage",
                    models.TextField(choices=[("regular", "Regular season"), ("playoff", "Playoff")], null=True),
                ),
                ("home_key", models.BigIntegerField()),
                ("away_key", models.BigIntegerField()),
                ("state", models.TextField()),
                ("round_number", models.IntegerField(null=True)),
                ("in_page", models.BooleanField()),
                ("shown_hg", models.BigIntegerField(null=True)),
                ("shown_ag", models.BigIntegerField(null=True)),
                ("shown_hth", models.BigIntegerField(null=True)),
                ("shown_hta", models.BigIntegerField(null=True)),
                ("k", models.BigIntegerField(null=True)),
                ("match_key", models.TextField(primary_key=True, serialize=False)),
            ],
            options={
                "db_table": 'serving"."fct_matches',
                "ordering": ["league_id", "league_season", "date"],
                "managed": False,
            },
        ),
    ]
