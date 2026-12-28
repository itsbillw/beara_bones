"""Read-only models over the Postgres ``serving.*`` tables the pipeline publishes (football.serving).

The pipeline owns the ``serving`` schema: it creates the tables and swaps a new set in atomically
after every run. Django never creates, alters or migrates them, so every model here is
``managed = False`` and its migration only records state.

Addressing the schema: each model's ``db_table`` is ``'serving"."<mart>'``. Django wraps db_table in
double quotes, so the SQL reads ``"serving"."<mart>"``, a schema-qualified name, without touching
the connection's search_path (which would affect every other table).

Fields mirror the dbt contracts in data_modelling/models/marts/schema.yml column for column (name,
order, type, nullability); a test keeps them in step. Types: bigint -> BigIntegerField, integer ->
IntegerField, varchar -> TextField, boolean -> BooleanField, double -> FloatField, timestamptz ->
DateTimeField. The marts have no surrogate id, so each model's primary key is a composite of its
grain (as the mart's unique test states it), except Fixture's (match_key, for the admin). Reads should
use .values()/.values_list().

ADR-0008: query one serving table per SQL statement (no joins, no select_related across these
tables), so a reader never holds locks on two tables in an order that could deadlock with the swap.
"""

from typing import Any

from django.db import models


def _serving(mart: str) -> str:
    return f'serving"."{mart}'


# Every column is nullable to Django; the mart contracts say which never are. So the values are typed Any.
def _bigint(**kwargs: Any) -> models.BigIntegerField[Any, Any]:
    return models.BigIntegerField(null=True, **kwargs)


def _int() -> models.IntegerField[Any, Any]:
    return models.IntegerField(null=True)


def _text() -> models.TextField[Any, Any]:
    return models.TextField(null=True)


def _float() -> models.FloatField[Any, Any]:
    return models.FloatField(null=True)


class Fixture(models.Model):
    """serving.fct_matches: every current fixture (every stage), with its derived columns and matchweek k.

    The site's fixture model (data.models re-exports it). Primary key: match_key, the mart's
    "league-season-fixture_id" column, since the admin can't use a composite key. Its default ordering
    (league_id, league_season, date) is the one the crest monogram has always read names in.
    """

    class Stage(models.TextChoices):
        REGULAR = "regular", "Regular season"
        PLAYOFF = "playoff", "Playoff"

    league = models.BigIntegerField()
    season = models.BigIntegerField()
    fixture_id = models.BigIntegerField()
    date = models.DateTimeField(null=True)
    timestamp = _bigint()
    venue_id = _bigint()
    venue_name = _text()
    status_short = _text()
    status_long = _text()
    league_id = _bigint()
    league_name = _text()
    league_season = _bigint()
    league_round = _text()
    home_team_id = _bigint()
    home_team_name = _text()
    away_team_id = _bigint()
    away_team_name = _text()
    goals_home = _bigint()
    goals_away = _bigint()
    halftime_home = models.BigIntegerField("half-time home goals", null=True)
    halftime_away = models.BigIntegerField("half-time away goals", null=True)
    referee = _text()
    stage = models.TextField(null=True, choices=Stage.choices)
    home_key = models.BigIntegerField()
    away_key = models.BigIntegerField()
    state = models.TextField()
    round_number = _int()
    in_page = models.BooleanField()
    shown_hg = _bigint()
    shown_ag = _bigint()
    shown_hth = _bigint()
    shown_hta = _bigint()
    k = _bigint()
    match_key = models.TextField(primary_key=True)

    class Meta:
        managed = False
        db_table = _serving("fct_matches")
        ordering = ["league_id", "league_season", "date"]

    def __str__(self) -> str:
        return f"{self.home_team_name} v {self.away_team_name} ({self.league_season})"


class ServingTeam(models.Model):
    """serving.dim_team: one row per team key (negative for a team with no API id)."""

    team_key = models.BigIntegerField(primary_key=True)
    team_id = _bigint()
    name = _text()
    short_name = _text()
    has_crest = models.BooleanField(null=True)

    class Meta:
        managed = False
        db_table = _serving("dim_team")


class ServingTeamSeason(models.Model):
    """serving.dim_team_season: a team as the page names it in one league-season, and its order."""

    pk = models.CompositePrimaryKey("league", "season", "team_key")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    team_key = models.BigIntegerField()
    name = _text()
    short_name = _text()
    team_order = _int()

    class Meta:
        managed = False
        db_table = _serving("dim_team_season")


class ServingLeagueSeason(models.Model):
    """serving.dim_league_season: size, rounds and zones (JSON text) of a league-season with fixtures."""

    pk = models.CompositePrimaryKey("league", "season")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    league_name = _text()
    team_count = _bigint()
    total_rounds = _int()
    latest_fixture_date = models.DateTimeField(null=True)
    zones = _text()

    class Meta:
        managed = False
        db_table = _serving("dim_league_season")


class ServingMatchweek(models.Model):
    """serving.fct_matchweeks: the snapshots the table scrubs through (k = 0 is Start)."""

    pk = models.CompositePrimaryKey("league", "season", "k")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    k = models.BigIntegerField()
    label = _text()
    short = _text()
    round = _int()
    cutoff = models.DateTimeField(null=True)
    games = _bigint()

    class Meta:
        managed = False
        db_table = _serving("fct_matchweeks")


class ServingStanding(models.Model):
    """serving.fct_standings_by_round: every team's row at every k in five views."""

    pk = models.CompositePrimaryKey("league", "season", "k", "view", "team_key")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    k = models.BigIntegerField()
    view = models.TextField()
    team_key = models.BigIntegerField()
    pos = models.BigIntegerField()
    p = _bigint()
    w = _bigint()
    d = _bigint()
    l = _bigint()  # noqa: E741 - the mart's column name
    gf = _bigint()
    ga = _bigint()
    gd = _bigint()
    pts = models.BigIntegerField()
    form = _text()

    class Meta:
        managed = False
        db_table = _serving("fct_standings_by_round")


class ServingTeamSeasonStats(models.Model):
    """serving.fct_team_season: a team's rates, goals, runs and current streak in a league-season."""

    pk = models.CompositePrimaryKey("league", "season", "team_key")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    team_key = models.BigIntegerField()
    played = _bigint()
    ppg = _float()
    home_ppg = _float()
    away_ppg = _float()
    form_ppg = _float()
    clean_sheets = _bigint()
    failed_to_score = _bigint()
    gf = _bigint()
    ga = _bigint()
    best_win_run = _bigint()
    best_unbeaten_run = _bigint()
    streak_kind = _text()
    streak_n = _bigint()
    last_result = _text()

    class Meta:
        managed = False
        db_table = _serving("fct_team_season")


class ServingSeasonRecord(models.Model):
    """serving.fct_season_records: the season's records in display order (a fixture or a team each)."""

    pk = models.CompositePrimaryKey("league", "season", "ordinal")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    ordinal = models.IntegerField()
    record = models.TextField()
    fixture_id = _bigint()
    team_key = _bigint()
    value = _float()

    class Meta:
        managed = False
        db_table = _serving("fct_season_records")


class ServingGameState(models.Model):
    """serving.fct_game_state: half-time game state per team, plus a league row (team_key null).

    The primary key is nominal: the grain is (league, season, team_key), but team_key is null on
    the league row and Django refuses a nullable column in a composite key. Read with .values().
    """

    league = models.BigIntegerField(primary_key=True)
    season = models.BigIntegerField()
    team_key = _bigint()
    games = _bigint()
    lead_w = _bigint()
    lead_d = _bigint()
    lead_l = _bigint()
    lead_n = _bigint()
    level_w = _bigint()
    level_d = _bigint()
    level_l = _bigint()
    level_n = _bigint()
    behind_w = _bigint()
    behind_d = _bigint()
    behind_l = _bigint()
    behind_n = _bigint()
    points_won_from_behind = _bigint()
    points_dropped_from_lead = _bigint()
    goals_for_1 = _bigint()
    goals_for_2 = _bigint()
    goals_against_1 = _bigint()
    goals_against_2 = _bigint()
    leader_won = _bigint()
    leader_drew = _bigint()
    leader_lost = _bigint()
    level_at_ht = _bigint()
    first_half_goals = _bigint()
    second_half_goals = _bigint()

    class Meta:
        managed = False
        db_table = _serving("fct_game_state")


class ServingEloRating(models.Model):
    """serving.fct_elo_ratings: each team's series of [day, season, rating] in a league, seq from 0."""

    pk = models.CompositePrimaryKey("league", "team_key", "seq")
    league = models.BigIntegerField()
    team_key = models.BigIntegerField()
    name = _text()
    seq = models.BigIntegerField()
    day = _bigint()
    season = _bigint()
    rating = _bigint()

    class Meta:
        managed = False
        db_table = _serving("fct_elo_ratings")


class ServingEloSeason(models.Model):
    """serving.fct_elo_seasons: first and last game day of each league-season with Elo games."""

    pk = models.CompositePrimaryKey("league", "season")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    start_day = _bigint()
    end_day = _bigint()

    class Meta:
        managed = False
        db_table = _serving("fct_elo_seasons")


class ServingHeadToHead(models.Model):
    """serving.fct_head_to_head: the record between two API team ids, team_a < team_b."""

    pk = models.CompositePrimaryKey("team_a", "team_b")
    team_a = models.BigIntegerField()
    team_b = models.BigIntegerField()
    played = _bigint()
    a_wins = _bigint()
    b_wins = _bigint()
    draws = _bigint()
    a_goals = _bigint()
    b_goals = _bigint()

    class Meta:
        managed = False
        db_table = _serving("fct_head_to_head")


class ServingSeasonFixtures(models.Model):
    """serving.dim_season_fixtures: the page the fixtures card opens on in a league-season."""

    pk = models.CompositePrimaryKey("league", "season")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    opens_playoffs = models.BooleanField()
    open_round = _int()
    results_round = _int()
    is_finished = models.BooleanField()
    moves_known = models.BooleanField()
    has_league_above = models.BooleanField()
    playoffs_note = _text()

    class Meta:
        managed = False
        db_table = _serving("dim_season_fixtures")


class ServingFixtureLabel(models.Model):
    """serving.fct_fixture_labels: the games that are rearranged or one leg of a play-off round."""

    pk = models.CompositePrimaryKey("league", "season", "fixture_id")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    fixture_id = models.BigIntegerField()
    is_rearranged = models.BooleanField()
    leg = _int()

    class Meta:
        managed = False
        db_table = _serving("fct_fixture_labels")


class ServingTeamMove(models.Model):
    """serving.fct_team_moves: the clubs that went up or down at the end of a league-season."""

    pk = models.CompositePrimaryKey("league", "season", "team_key")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    team_key = models.BigIntegerField()
    direction = models.TextField()
    in_playoffs = models.BooleanField()

    class Meta:
        managed = False
        db_table = _serving("fct_team_moves")


class ServingPointsDeduction(models.Model):
    """serving.fct_points_deductions: points taken off a club, or given back, and the matchweek k they count from."""

    pk = models.CompositePrimaryKey("league", "season", "seq")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    team_key = models.BigIntegerField()
    seq = models.IntegerField()
    k = models.BigIntegerField()
    points = models.BigIntegerField()
    reason = models.TextField()

    class Meta:
        managed = False
        db_table = _serving("fct_points_deductions")


class ServingSeasonTable(models.Model):
    """serving.dim_season_table: whether a league-season is over, its champion, notes and rating scale."""

    pk = models.CompositePrimaryKey("league", "season")
    league = models.BigIntegerField()
    season = models.BigIntegerField()
    is_over = models.BooleanField()
    champion = _bigint()
    table_note = _text()
    ties_note = _text()
    rating_scale = _bigint()

    class Meta:
        managed = False
        db_table = _serving("dim_season_table")


# Mart name -> read model, for every table in football.gates.SERVING_MARTS.
SERVING_MODELS: dict[str, type[models.Model]] = {
    model._meta.db_table.rsplit('"."', 1)[1]: model
    for model in (
        Fixture,
        ServingTeam,
        ServingTeamSeason,
        ServingLeagueSeason,
        ServingMatchweek,
        ServingStanding,
        ServingTeamSeasonStats,
        ServingSeasonRecord,
        ServingGameState,
        ServingEloRating,
        ServingEloSeason,
        ServingHeadToHead,
        ServingSeasonFixtures,
        ServingFixtureLabel,
        ServingTeamMove,
        ServingPointsDeduction,
        ServingSeasonTable,
    )
}
