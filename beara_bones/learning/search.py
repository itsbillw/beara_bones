"""The full-text expression shared by the document search index and the search query."""

from django.contrib.postgres.search import SearchVector


def search_vector() -> SearchVector:
    """Title and filename as one tsvector; the index and the query must use this exact expression."""
    return SearchVector("title", "original_filename", config="simple")
