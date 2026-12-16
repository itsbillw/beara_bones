"""Add Season.is_current and flag one season as current.

The flagged season is the one in progress today (API-Football names a season by its
start year, from July), or the newest season stored if that one isn't there.
"""

from django.db import migrations, models


def flag_current_season(apps, schema_editor):
    from football.seasons import current_season

    Season = apps.get_model("data", "Season")
    season = Season.objects.filter(api_year=current_season()).first() or Season.objects.order_by("-api_year").first()
    if season is not None:
        season.is_current = True
        season.save(update_fields=["is_current"])


class Migration(migrations.Migration):
    dependencies = [
        ("data", "0004_fixture_result_and_team_game_views"),
    ]

    operations = [
        migrations.AddField(
            model_name="season",
            name="is_current",
            field=models.BooleanField(
                default=False,
                help_text="The season in progress. Pipeline refreshes fetch only this one; "
                "other seasons are treated as finished. Ticking it unticks the others.",
                verbose_name="current season",
            ),
        ),
        migrations.RunPython(flag_current_season, migrations.RunPython.noop),
    ]
