"""
One run over many league-seasons, as both loading commands do it (run_football_pipeline and
rebuild_football_from_storage): take the lock, put each league-season through football.stages, publish the
marts once if anything loaded, print a short report and send one alert if anything failed.

The commands decide which league-seasons to run and where the pulls come from; everything else is here.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from django.core.management.base import CommandError, OutputWrapper
from django.core.management.color import Style

from data import publishing
from data.batch_report import BatchReport, quiet_pipeline_logs
from data.pipeline_runner import alert_text, fail_interrupted_runs, run_with_pipeline_run
from football import notify, stages
from football.locking import PipelineLock

Pair = tuple[int, int]  # league id, season start year


class NothingToRun(Exception):
    """There is no league-season to run: the caller says why, and whether that is a failure."""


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
    verbosity: int = 1
    # Says whether a league-season has a passed pull; those without are skipped. Unset, a missing pull is a failure.
    has_pull: Callable[[int, int], bool] | None = None
    # Both run under the lock: one after the last league-season (not when check_only), one for the summary's end.
    before_publish: Callable[[], None] | None = None
    closing_note: Callable[[], str] | None = None

    # This run's results so far; run() starts them again.
    _report: BatchReport = field(default_factory=BatchReport, init=False)
    _failed: dict[Pair, str] = field(default_factory=dict, init=False)

    def run(self, find_pairs: Callable[[], list[Pair]]) -> str:
        """
        Run every league-season `find_pairs` returns (called once the lock is held) and return the summary line.
        Raises NothingToRun if there are none, and CommandError if the lock is taken, if any league-season
        failed (after running the rest and publishing what passed) or if the publish failed.
        """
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
            batch_id = uuid.uuid4()
            self._report, self._failed = BatchReport(), {}
            # The status panel reads the batch size and id from the lock; 0 until the pulls are found.
            lock.update_info(total_pairs=0, batch_id=str(batch_id))
            to_run = self._without_the_skipped(pairs)
            lock.update_info(
                seasons=sorted({season for _, season in to_run}), total_pairs=len(to_run), batch_id=str(batch_id)
            )
            for pair in to_run:
                self._attempt(pair, batch_id)
            return self._finish(batch_id, total=len(pairs))

    def _without_the_skipped(self, pairs: list[Pair]) -> list[Pair]:
        """The pairs with a passed pull. An error from the object store ends the run: it is not a missing pull."""
        if self.has_pull is None:
            return pairs
        found = [pair for pair in pairs if self.has_pull(*pair)]
        self._report.skipped.extend(pair for pair in pairs if pair not in found)
        return found

    def _attempt(self, pair: Pair, batch_id: uuid.UUID) -> None:
        """One league-season, counted in the report. Any failure is noted and printed, never raised."""
        label = f"league={pair[0]} season={pair[1]}"
        if self._verbose:
            self.stdout.write(f"Processing {label} ...")
        try:
            outcome, detail = self._check(pair) if self.check_only else self._load(pair, batch_id)
        except Exception as exc:
            if isinstance(exc, FileNotFoundError) and self.has_pull is not None:
                self._report.skipped.append(pair)  # the pull went after has_pull found it
                return
            self._failed[pair] = str(exc)
            self._report.failed.append(pair)
            self.stdout.write(self.style.ERROR(f"{self.name} failed for {label}:\n{exc}"))
            return
        self._report.count(*pair, outcome)
        if self._verbose or outcome == "differ":
            self.stdout.write(f"{label}: {detail}")

    def _check(self, pair: Pair) -> tuple[str, str]:
        """(outcome, detail) of the gates and the diff against the site; raises GatesFailed."""
        from data.fixture_diff import diff_against_db

        result = stages.run_league_season(*pair, source=self.stage_source, check_only=True)
        if result.failures:
            raise stages.GatesFailed(result)
        if result.empty:
            return "empty", "empty (no data from the API)"
        diff = diff_against_db(result.rows_under_test, *pair)
        return "identical" if diff.identical else "differ", f"ok {diff}"

    def _load(self, pair: Pair, batch_id: uuid.UUID) -> tuple[str, str]:
        """(outcome, detail) of a real run, kept on a PipelineRun; raises whatever the stage raised."""
        results: list[stages.StageResult] = []

        def execute(run_id: int) -> stages.StageResult:
            result = stages.run_or_raise(*pair, source=self.stage_source, run_id=str(run_id))
            results.append(result)
            return result

        run_with_pipeline_run(
            league_id=pair[0],
            season_year=pair[1],
            source=self.run_source or self.trigger,
            execute=execute,
            batch_id=batch_id,
        )
        if results and getattr(results[0], "empty", False) is True:
            return "empty", "empty (no data from the API)"
        return "loaded", "loaded"

    def _finish(self, batch_id: uuid.UUID, *, total: int) -> str:
        """Publish if anything loaded, print the report, alert; the summary line, or CommandError."""
        if self.before_publish and not self.check_only:
            self.before_publish()
        published = None
        publish_failed = False
        if self._report.loaded:
            published = publishing.publish_at_end(self.stdout, batch_id)
            publish_failed = published is None or not published.published
        for heading, lines in self._report.grouped():
            self._warn(heading)
            for line in lines:
                self.stdout.write(line)
        summary = self._report.summary(check_only=self.check_only) + publishing.published_suffix(published)
        if self.closing_note:
            summary += f"; {self.closing_note()}"
        self.stdout.write(summary)
        if self._failed:
            if not self.check_only:
                notify.notify(alert_text(self.trigger, self._failed, total))
            raise CommandError(f"{len(self._failed)} league-season(s) failed")
        if publish_failed:
            raise CommandError("Publish failed; the previous serving tables are still in place.")
        self.stdout.write(self.style.SUCCESS(f"{self.name} completed."))
        return summary

    @property
    def _verbose(self) -> bool:
        return self.verbosity >= 2

    def _warn(self, message: str) -> None:
        self.stdout.write(self.style.WARNING(message))
