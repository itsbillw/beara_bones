"""The full-text expression shared by the document search index and the search query."""

from django.contrib.postgres.search import SearchVector
from django.db.models import CharField, F, Func, Value


def search_vector() -> SearchVector:
    """Title and filename as one tsvector; the index and the query must use this exact expression.

    Runs of non-word characters and underscores in the filename become spaces, so the simple
    parser indexes the words of "lecture-notes_2024.md" rather than one filename lexeme.
    """
    filename_words = Func(
        F("original_filename"),
        Value(r"[\W_]+"),
        Value(" "),
        Value("g"),
        function="regexp_replace",
        output_field=CharField(),
    )
    return SearchVector("title", filename_words, config="simple")
