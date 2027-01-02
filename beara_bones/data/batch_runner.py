"""
One run over many league-seasons, as both loading commands do it (run_football_pipeline and
rebuild_football_from_storage): take the lock, put each league-season through football.stages, publish the
marts once if anything loaded, print a short report and send one alert if anything failed. A refused
download gets words of its own, and one more message says when it is over (data.run_message, ADR-0033).

The commands decide which league-seasons to run and where the pulls come from; everything else is here.

With DAGSTER_HOME set, the same steps run as a Dagster job, which records them (orchestration.runs, ADR-0024).
"""

import logging
import os
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from django.core.management.base import CommandError, OutputWrapper
from django.core.management.color import Style

from data import publishing, run_message
from data.batch_report import BatchReport, quiet_pipeline_logs
from data.pipeline_runner import alert_text, fail_interrupted_runs, run_with_pipeline_run
from football import notify, stages
from football.comparison import Accept
from football.locking import PipelineLock
from football.serving import PublishResult

logger = logging.getLogger(__name__)

Pair = tuple[int, int]  # league id, season start year


class NothingToRun(Exception):
    """There is no league-season to run: the caller says why, and whether that is a failure."""


@dataclass(frozen=True)
class Attempt:
    """What came of one league-season."""

    pair: Pair
    outcome: str  # "loaded", "empty", "failed" or "skipped"; "identical" or "differ" when only checking
    detail: str = ""  # the failures, if it failed
    result: stages.StageResult | None = None


@dataclass(kw_only=True)
class BatchRunner:
    """What a command wants run; `run()` does it."""

    stdout: OutputWrapper
    style: Style
    name: str  # starts the messages: "<name> completed."
    trigger: str  # names the run in the alert
    stage_source: stages.Source
    run_source: str = ""  # recorded on the PipelineRun rows; the trigger if empty
    check_only: bool = False  # run the gates and show the differences; decide, record and publish nothing
    accept: Accept | None = None  # a real drop that the owner accepts (ADR-0033); never with check_only
    nightly: bool = False  # the run that comes every night; a message about a refusal says what comes next
    verbosity: int = 1
    # Says whether a league-season has a passed pull; those without are skipped. Unset, a missing pull is a failure.
    has_pull: Callable[[int, int], bool] | None = None
    # Both run under the lock: one after the last league-season (not when check_only), one for the summary's end.
    before_publish: Callable[[], None] | None = None
    closing_note: Callable[[], str] | None = None

    # This run's results so far; run() starts them again.
    _report: BatchReport = field(default_factory=BatchReport, init=False)
    _failed: dict[Pair, str] = field(default_factory=dict, init=False)
    _without_copy: set[Pair] = field(default_factory=set, init=False)  # refused, and we are known to have none
    _pairs: list[Pair] = field(default_factory=list, init=False)  # all of them, skipped ones too
    _to_run: list[Pair] = field(default_factory=list, init=False)
    _batch_id: uuid.UUID = field(default_factory=uuid.uuid4, init=False)
    published: PublishResult | None = field(default=None, init=False)
    _publish_failed: bool = field(default=False, init=False)

    def run(self, find_pairs: Callable[[], list[Pair]]) -> str:
        """
        Run every league-season `find_pairs` returns (called once the lock is held) and return the summary line.
        Raises NothingToRun if there are none, and CommandError if the lock is taken, if any league-season
        failed (after running the rest and publishing what passed) or if the publish failed.
        """
        with self.opened(find_pairs):
            if self.check_only or not os.environ.get("DAGSTER_HOME", "").strip():
                return self.run_steps()
            from orchestration.runs import run_in_dagster

            return run_in_dagster(self)

    def run_steps(self) -> str:
        """The work, one step after another, once opened(). A Dagster run does the same three."""
        for _attempt in self.load():
            pass
        self.publish()
        return self.finish()

    @contextmanager
    def opened(self, find_pairs: Callable[[], list[Pair]]) -> Iterator[None]:
        """Take the lock, find the league-seasons and hold on until the steps are done."""
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock, quiet_pipeline_logs(self.verbosity):
            interrupted = fail_interrupted_runs()
            if interrupted:
                self._warn(f"Marked {interrupted} interrupted run(s) as failed.")
            pairs = find_pairs()
            if not pairs:
                raise NothingToRun
            self._pairs, self._batch_id = pairs, uuid.uuid4()
            self._report, self._failed, self._without_copy = BatchReport(), {}, set()
            self.published, self._publish_failed = None, False
            # The status panel reads the batch size and id from the lock; 0 until the pulls are found.
            batch_id = str(self._batch_id)
            lock.update_info(total_pairs=0, batch_id=batch_id)
            self._to_run = self._without_the_skipped(pairs)
            lock.update_info(
                seasons=sorted({season for _, season in self._to_run}),
                total_pairs=len(self._to_run),
                batch_id=batch_id,
            )
            yield

    def load(self) -> Iterator[Attempt]:
        """The first step: every league-season, one at a time."""
        for pair in self._to_run:
            yield self._attempt(pair)

    def _without_the_skipped(self, pairs: list[Pair]) -> list[Pair]:
        """The pairs with a passed pull. An error from the object store ends the run: it is not a missing pull."""
        if self.has_pull is None:
            return pairs
        found = [pair for pair in pairs if self.has_pull(*pair)]
        self._report.skipped.extend(pair for pair in pairs if pair not in found)
        return found

    def _attempt(self, pair: Pair) -> Attempt:
        """One league-season, counted in the report. Any failure is noted and printed, never raised."""
        label = f"league={pair[0]} season={pair[1]}"
        if self._verbose:
            self.stdout.write(f"Processing {label} ...")
        try:
            outcome, detail, result = self._check(pair) if self.check_only else self._load(pair)
        except Exception as exc:
            if isinstance(exc, FileNotFoundError) and self.has_pull is not None:
                self._report.skipped.append(pair)  # the pull went after has_pull found it
                return Attempt(pair, "skipped")
            self._failed[pair] = str(exc)
            self._report.failed.append(pair)
            self.stdout.write(self.style.ERROR(f"{self.name} failed for {label}:\n{exc}"))
            result = exc.result if isinstance(exc, stages.GatesFailed) else None
            if result is not None and not result.have_copy:
                self._without_copy.add(pair)
            return Attempt(pair, "failed", str(exc), result)
        self._report.count(*pair, outcome)
        if self._verbose or outcome == "differ":
            self.stdout.write(f"{label}: {detail}")
        return Attempt(pair, outcome, detail, result)

    def _check(self, pair: Pair) -> tuple[str, str, stages.StageResult]:
        """(outcome, detail, result) of the gates and the diff against the site; raises GatesFailed."""
        from data.fixture_diff import diff_against_db

        result = stages.run_league_season(*pair, source=self.stage_source, check_only=True)
        if result.failures:
            raise stages.GatesFailed(result)
        if result.empty:
            return "empty", "empty (no data from the API)", result
        diff = diff_against_db(result.rows_under_test, *pair)
        return "identical" if diff.identical else "differ", f"ok {diff}", result

    def _load(self, pair: Pair) -> tuple[str, str, stages.StageResult | None]:
        """(outcome, detail, result) of a real run, kept on a PipelineRun; raises whatever the stage raised."""
        results: list[stages.StageResult] = []

        def execute(run_id: int) -> stages.StageResult:
            result = stages.run_or_raise(*pair, source=self.stage_source, run_id=str(run_id), accept=self.accept)
            results.append(result)
            return result

        run_with_pipeline_run(
            league_id=pair[0],
            season_year=pair[1],
            source=self.run_source or self.trigger,
            execute=execute,
            batch_id=self._batch_id,
        )
        result = results[0] if results else None
        if getattr(result, "empty", False) is True:
            return "empty", "empty (no data from the API)", result
        return "loaded", "loaded", result

    def publish(self) -> None:
        """The second step: publish the marts, if anything loaded. A failure is told by finish()."""
        if self.before_publish and not self.check_only:
            self.before_publish()
        if self._report.loaded:
            self.published = publishing.publish_at_end(self.stdout, self._batch_id)
            self._publish_failed = self.published is None or not self.published.published

    def finish(self) -> str:
        """The last step: print the report and tell; the summary line, or CommandError if anything failed."""
        if not self.check_only:
            # First, so that no trouble below, in the closing note or elsewhere, can swallow it.
            if self._failed:
                self._tell_what_failed()
            self._tell_what_is_over()
        for heading, lines in self._report.grouped():
            self._warn(heading)
            for line in lines:
                self.stdout.write(line)
        summary = self._report.summary(check_only=self.check_only) + publishing.published_suffix(self.published)
        if self.closing_note:
            summary += f"; {self.closing_note()}"
        self.stdout.write(summary)
        if self._failed:
            raise CommandError(f"{len(self._failed)} league-season(s) failed")
        if self._publish_failed:
            raise CommandError("Publish failed; the previous serving tables are still in place.")
        self.stdout.write(self.style.SUCCESS(f"{self.name} completed."))
        return summary

    def _tell_what_failed(self) -> None:
        try:
            text = run_message.failure_message(
                self._batch_id,
                trigger=self.trigger,
                failed=self._failed,
                pairs=self._pairs,
                loaded=self._report.loaded,
                published=self.published is not None and self.published.published,
                without_copy=self._without_copy,
                nightly=self.nightly,
            )
        except Exception:  # the alert matters more than its words
            logger.exception("Could not write the message about a refused download; sending the plain alert")
            text = alert_text(self.trigger, self._failed, len(self._pairs))
        notify.notify(text)

    def _tell_what_is_over(self) -> None:
        """Only a run that downloaded and published can end a run of refusals. A failure here is told."""
        if self.stage_source is not stages.Source.API or self.published is None or not self.published.published:
            return
        try:
            over = run_message.over_pairs(self._batch_id)
            if over:
                notify.notify(run_message.over_message(over))
        except Exception:  # the error can name the database's address and user, so it goes to the log only
            logger.exception("Could not tell whether a refused download is over")
            notify.notify(
                "Football pipeline: couldn't tell whether a refused league is updating again. The log says why."
            )

    @property
    def _verbose(self) -> bool:
        return self.verbosity >= 2

    def _warn(self, message: str) -> None:
        self.stdout.write(self.style.WARNING(message))
