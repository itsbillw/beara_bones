"""Document search on Postgres full text (simple config, prefix matching)."""

import re

from django.contrib.auth.models import User
from django.contrib.postgres.search import SearchQuery
from django.db.models import QuerySet

from .models import LearningDocument
from .search import search_vector


def _term_query(term: str) -> str:
    """One whitespace-separated term as a raw tsquery clause, or "" if it has no word characters.

    Only letters and digits reach the tsquery (underscores and punctuation split a term into
    separate words, as in the index), so the user cannot inject tsquery syntax.
    """
    tokens = re.findall(r"[^\W_]+", term)
    if not tokens:
        return ""
    clause = " & ".join(f"{token}:*" for token in tokens)
    return f"({clause})" if len(tokens) > 1 else clause


def search_documents(user: User, query: str, limit: int = 50) -> QuerySet[LearningDocument]:
    """Search owned documents by title and filename; every word matches as a prefix."""
    terms = [_term_query(term) for term in query.split()]
    terms = [term for term in terms if term]
    if not terms:
        return LearningDocument.objects.none()

    tsquery = SearchQuery(" & ".join(terms), search_type="raw", config="simple")
    return (
        LearningDocument.objects.filter(owner=user)
        .select_related("directory")
        .alias(search=search_vector())
        .filter(search=tsquery)
        .order_by("title")[:limit]
    )
