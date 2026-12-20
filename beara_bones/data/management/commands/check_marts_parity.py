"""
Check that the serving marts reproduce today's site on every league-season (Project D, before D2).

Compares data_fixture with serving.fct_matches, then today's Python builders and today's page code
(under node) with the marts' answers. Prints one line per difference, the expected teaser
differences in their own group, then one summary line; -v 2 adds a line per league-season.
Exits 0 only with 0 differ, 0 inputs differ, Elo and head-to-head identical, and every payload
within 2x today's gzipped size. Needs node (only for this command): exits 2 without it.
Prints at most parity.MAX_PRINTED_LINES difference lines; all of them are in data/football/parity/
differences.json, kept when the check isn't clean. Takes the pipeline lock, as publish_marts does, so
a refresh can't reload data_fixture or republish serving between the two sides' reads.
See data/parity.py.
"""

from django.core.management.base import BaseCommand, CommandError

from data import parity
from data.batch_report import quiet_pipeline_logs
from football.locking import PipelineLock


class Command(BaseCommand):
    help = "Compare today's football facts with the serving marts' on every league-season (needs node)"

    def handle(self, *args, **options):
        node = parity.node_path()
        if node is None:
            raise CommandError(parity.NODE_HINT, returncode=2)
        verbosity = options.get("verbosity", 1)
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        work_dir = parity.parity_dir()
        with lock, quiet_pipeline_logs(verbosity):
            try:
                report = parity.run_parity(work_dir, node=node)
            except parity.NodeFailed as exc:
                raise CommandError(str(exc)) from exc
        if verbosity >= 2:
            for _, line in sorted(report.per_league_season.items()):
                self.stdout.write(line)
        for line in report.printed_differences(work_dir / parity.DIFFERENCES_FILE):
            self.stdout.write(line)
        if report.teaser:
            self.stdout.write(
                self.style.WARNING(
                    f"Teaser differences, expected (spec, Known disagreements: name order, undated games): "
                    f"{len(report.teaser)}"
                )
            )
            for line in report.teaser:
                self.stdout.write(f"  {line}")
        for heading, lines in report.batch.grouped():
            self.stdout.write(self.style.WARNING(heading))
            for line in lines:
                self.stdout.write(line)
        self.stdout.write(report.summary())
        if not report.clean:
            raise CommandError("The marts differ from today's site; see the lines above.")
