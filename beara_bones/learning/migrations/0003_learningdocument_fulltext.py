"""No-op: this was a MariaDB-only FULLTEXT index on learning documents.

The site now runs on Postgres, which has its own full-text search. This migration stays
in the graph, empty, so that databases that already applied it and migrations that depend
on it keep working.
"""

from typing import Any

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0002_learningdocument_author_and_more"),
    ]

    operations: list[Any] = []
