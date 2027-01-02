"""
What the owner is told about refused downloads: what was refused, which night it is, what to do, and when
it is over (ADR-0033). The words are read on a phone, in Telegram; docs/pipeline.md says more.
"""

import uuid
from dataclasses import dataclass

from django.db import connection

from data.models import PipelineRun
from data.pipeline_runner import alert_text
from data.refusals import is_past, nights_refused, not_put_back, reason, refusal, season_name
from football import comparison
from football.object_store import DAMAGED

GUIDE = "https://github.com/itsbillw/beara_bones/blob/main/docs/pipeline.md#when-a-download-is-refused"
# The most leagues that one message describes; the rest are counted.
MOST_PARAGRAPHS = 5

SHOWS_OURS = "The site still shows ours."
UNCHANGED = "Nothing on the site has changed."
NO_SEASON = (
    "Nothing was accepted. We have no copy of this season, so it needs no ACCEPT_ words. "
    "Check the league's number and the year, then type the line again without them."
)
WAITING = "Waiting won't mend this. Please ask Claude."
NO_ACCEPT = "An empty answer can't be accepted."


@dataclass(frozen=True)
class Refused:
    """One refused league-season of a run."""

    league: int
    season: int
    check: str
    sentences: str
    night: int
    no_copy: bool = False  # the data file is left without the league-season
    have_copy: bool = True  # False only when the file store is known to hold no copy of ours

    @property
    def damaged(self) -> bool:
        return DAMAGED in self.sentences


@dataclass(frozen=True)
class _Ending:
    row: int  # in the table of last paragraphs; the lowest is the most urgent
    alone: str  # the last paragraph of a message about one league
    short: str  # the same without the sentence that holds the web address
    beside: str  # the short one, in a message whose command is for other leagues


def _no_copy_sentence(many: bool, noun: str) -> str:
    theirs = f"these {noun}" if many else "this league"
    subject = "They" if many else "This league"
    return (
        f"The Pi's football data file has no copy of {theirs}, and none could be loaded into it. "
        f"{subject} may be missing from the site, now or after the next update."
    )


def _night_words(night: int) -> str:
    if night < 2:
        return ""
    return "This is the second night. " if night == 2 else f"This is night {night}. "


def _ending(refused: Refused, past: bool, nightly: bool) -> _Ending:
    """The first row of the table that fits."""
    night, empty = refused.night, refused.check == comparison.EMPTY

    def row(number: int, alone: str, short: str | None = None, beside: str | None = None) -> _Ending:
        short = alone if short is None else short
        return _Ending(number, alone, short, short if beside is None else beside)

    if not refused.have_copy:  # only an accept run gets here: nothing else is refused without a copy
        return row(2, NO_SEASON)
    if refused.damaged:
        # Every later download is refused too, so no night and no command can help.
        return row(0, f"{'' if past else _night_words(night)}{WAITING}")
    if refused.check == comparison.UNDER_ACCEPTED:
        short = "Nothing was accepted."
        return row(2, f"{short} Before you try again, please look at what is missing: {GUIDE}", short)
    if past:
        if empty:
            return row(3, "It isn't tried again by itself, and an empty answer can't be accepted. Please ask Claude.")
        short = "It isn't tried again by itself."
        return row(3, f"{short} What to do: {GUIDE}", short)
    if night >= 3:
        start = f"This is night {night}."
        if empty:
            return row(4, f"{start} {NO_ACCEPT} Please ask Claude.")
        look = f"{start} Please look at what is missing"
        return row(4, f"{look}: {GUIDE}", f"{look}.")
    if not nightly:
        short, beside = "Nothing to do: tonight's update tries again.", "Tonight's update tries again."
        if empty:
            return row(5, f"{short} {NO_ACCEPT} After three nights, ask Claude.", beside=beside)
        return row(5, f"{short} If a club has really left the league: {GUIDE}", short, beside)
    if night == 2:
        short = "This is the second night. It tries again tomorrow."
        if empty:
            return row(6, f"{short} {NO_ACCEPT} If it goes on tomorrow, ask Claude.", beside=short)
        return row(6, f"{short} If a club has really left the league, or it goes on tomorrow: {GUIDE}", short)
    short, beside = "Nothing to do tonight: it tries again tomorrow.", "It tries again tomorrow."
    if empty:
        return row(7, f"{short} {NO_ACCEPT} After three nights, ask Claude.", beside=beside)
    alone = f"{short} If a club has really left the league, or this goes on for three nights: {GUIDE}"
    return row(7, alone, short, beside)


def _command_for(names: list[str], noun: str) -> str:
    """The start of the command's paragraph where only some refused leagues lack a copy: whom it is for."""
    if len(names) >= 5:
        return f"For the {len(names)} {noun} with no copy in the data file: "
    if len(names) == 1:
        return f"For {names[0]}: "
    return f"For {', '.join(names[:-1])} and {names[-1]}: "


def _rebuild(pasts: list[bool], noun: str, names: list[str] | None = None) -> str:
    """
    What to type, for the league-seasons without a copy. `pasts` says of each whether it is a past season.
    `names` holds theirs where other refused leagues have a copy, so that the command says whom it is for.
    """
    start = "When you can" if names is None else f"{_command_for(names, noun)}when you can"
    theirs = "the league" if len(pasts) == 1 else f"the {noun}" if names is None else "them"
    text = (
        f"{start}, type this on the Pi: make rebuild-football. "
        f"It loads our stored copies again, and may bring {theirs} back. "
    )
    steps = "The steps, and what to do if a club has really left"
    if all(pasts):
        return f"{text}If not, please ask Claude: a past season isn't tried again by itself. {steps}: {GUIDE}"
    text += "If not, a good download on a later night will. "
    if any(pasts):
        text += "A past season isn't tried again by itself: if it is still missing, please ask Claude. "
    return f"{text}{steps} or this goes on for three nights: {GUIDE}"


def _others(others: int, several_seasons: bool, updated: bool) -> str:
    """What became of the rest of the run."""
    noun = "season" if several_seasons else "league"
    if others == 1:
        return f" The other {noun} {'was updated' if updated else 'is fine'}."
    return f" The other {others} {noun}s {'were updated' if updated else 'are fine'}."


def refused_message(
    refused: list[Refused], *, others: int, fine: bool, nightly: bool, several_seasons: bool = False
) -> str:
    """
    One message for all that a run refused. `others` counts the rest of the run, and `fine` says that the run
    published and that every one of them loaded. `several_seasons` says it had several seasons of a league.
    """
    pasts = {(one.league, one.season): is_past(one.league, one.season) for one in refused}
    found = [(one, _ending(one, pasts[one.league, one.season], nightly)) for one in refused]
    # A league that may be missing from the site comes straight after a damaged copy.
    found.sort(key=lambda pair: 1 if pair[0].no_copy and not pair[0].damaged else pair[1].row)
    to_rebuild = [one for one, _ in found if one.no_copy and not one.damaged]
    any_no_copy = any(one.no_copy for one in refused)
    all_no_copy = all(one.no_copy for one in refused)
    # "seasons" where several of the refused ones are of one league.
    noun = "seasons" if len({one.league for one in refused}) < len(refused) else "leagues"
    rest = _others(others, several_seasons, any_no_copy) if fine and others else ""
    only_some = any_no_copy and not all_no_copy
    names = [season_name(one.league, one.season) for one in to_rebuild] if only_some else None
    rebuild = _rebuild([pasts[one.league, one.season] for one in to_rebuild], noun, names) if to_rebuild else ""

    if len(found) == 1:
        one, ending = found[0]
        middle = _no_copy_sentence(False, noun) if one.no_copy else SHOWS_OURS if one.have_copy else UNCHANGED
        last = ending.alone
        if rebuild:
            last = f"{'' if pasts[one.league, one.season] else _night_words(one.night)}{rebuild}"
        name = season_name(one.league, one.season)
        return f"{name} wasn't updated.{rest}\n\n{one.sentences} {middle}\n\n{last}"

    if all_no_copy:
        site = f" {_no_copy_sentence(True, noun)}"
    else:
        site = "" if any_no_copy else " The site still shows our copies."
    paragraphs = [f"{len(found)} {noun} weren't updated.{site}{rest}"]
    shared = len({ending.alone for _, ending in found}) == 1
    for one, ending in found[:MOST_PARAGRAPHS]:
        text = f"{season_name(one.league, one.season)}: {one.sentences}"
        if only_some:
            text += f" {_no_copy_sentence(False, noun) if one.no_copy else SHOWS_OURS}"
        if rebuild and one in to_rebuild:
            # No ending of its own but the night: the command at the foot says what to do.
            night = "" if pasts[one.league, one.season] else _night_words(one.night)
            text += f" {night}".rstrip()
        elif rebuild or not shared:
            text += f" {ending.beside if rebuild else ending.short}"
        paragraphs.append(text)
    if len(found) > MOST_PARAGRAPHS:
        paragraphs.append(f"And {len(found) - MOST_PARAGRAPHS} more.")
    if rebuild:
        paragraphs.append(rebuild)
    elif shared:
        everyone = found[0][1].alone.replace("the league", "a league")
        paragraphs.append(everyone.replace("It isn't tried again by itself", "They aren't tried again by themselves"))
    else:
        paragraphs.append(f"What each case means, and what to do if a club has really left a league: {GUIDE}")
    return "\n\n".join(paragraphs)


def failure_message(
    batch_id: uuid.UUID,
    *,
    trigger: str,
    failed: dict[tuple[int, int], str],
    pairs: list[tuple[int, int]],
    loaded: int,
    published: bool,
    without_copy: set[tuple[int, int]],
    nightly: bool,
) -> str:
    """
    The one message about what failed in a run: what was refused in its own words, then the plain alert
    for any other failure. `loaded` counts the league-seasons that loaded, and `published` says that this
    run published them. `without_copy` holds those that the file store is known to have no copy of.
    """
    refused: list[Refused] = []
    for run in PipelineRun.objects.filter(batch_id=batch_id, status=PipelineRun.Status.FAILED).order_by("id"):
        found = refusal(run)
        if found is None or run.league_id is None or run.season_year is None:
            continue
        refused.append(
            Refused(
                run.league_id,
                run.season_year,
                found["check"],
                reason(run),
                nights_refused(run.league_id, run.season_year, run.pull_id),
                not_put_back(run),
                (run.league_id, run.season_year) not in without_copy,
            )
        )
    if not refused:
        return alert_text(trigger, failed, len(pairs))
    named = {(one.league, one.season) for one in refused}
    other = {pair: message for pair, message in failed.items() if pair not in named}
    message = refused_message(
        refused,
        others=len(pairs) - len(refused),
        # Fine or updated only if the site has their new download: all of them loaded, and this run published.
        fine=published and loaded == len(pairs) - len(refused),
        nightly=nightly,
        several_seasons=len({league for league, _ in pairs}) < len(pairs),
    )
    if other:
        message += f"\n\n{alert_text(trigger, other, len(pairs))}"
    return message


def _published(batch_ids: list[str]) -> bool:
    """Whether any of these batches published: the publish log has a row for each that did."""
    if not batch_ids:
        return False
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM serving.publish_log WHERE run_id = ANY(%s) LIMIT 1", [batch_ids])
        return cursor.fetchone() is not None


def is_over(league: int, season: int, pull_id: str) -> bool:
    """
    Whether the download `pull_id`, now loaded and published, is the first such one since a refusal.
    """
    runs = PipelineRun.objects.filter(league_id=league, season_year=season, pull_id__lt=pull_id).exclude(pull_id="")
    refused = runs.filter(status=PipelineRun.Status.FAILED, failures__contains=[{"tool": comparison.TOOL}])
    last = refused.order_by("-pull_id").values_list("pull_id", flat=True).first()
    if last is None:
        return False
    # A pull id's first run is its download. A rebuild runs it again, and must not count as having told.
    downloads: dict[str, PipelineRun] = {}
    for run in runs.filter(pull_id__gt=last).order_by("started_at", "id"):
        downloads.setdefault(run.pull_id, run)
    loaded = [
        str(run.batch_id)
        for run in downloads.values()
        if run.status == PipelineRun.Status.SUCCESS and run.rows and run.batch_id
    ]
    return not _published(loaded)


def over_pairs(batch_id: uuid.UUID) -> list[tuple[int, int]]:
    """The league-seasons that this run of downloads ends the refusals of. Only for a run that published."""
    runs = PipelineRun.objects.filter(batch_id=batch_id, status=PipelineRun.Status.SUCCESS, rows__gt=0).order_by("id")
    return [
        (run.league_id, run.season_year)
        for run in runs
        if run.league_id is not None
        and run.season_year is not None
        and is_over(run.league_id, run.season_year, run.pull_id)
    ]


def over_message(pairs: list[tuple[int, int]]) -> str:
    """One line each."""
    return "\n".join(
        f"{season_name(league, season)} {'was updated' if is_past(league, season) else 'is updating again'}."
        for league, season in pairs
    )
