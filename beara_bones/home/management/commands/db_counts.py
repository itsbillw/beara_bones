"""Print the row count of every model as JSON, to compare before and after a dump/load."""

import json

from django.core.management.base import BaseCommand

from home.db_counts import model_counts


class Command(BaseCommand):
    help = "Print the row count per model as sorted JSON"

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(model_counts(), sort_keys=True, indent=2))
