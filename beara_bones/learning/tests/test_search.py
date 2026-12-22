"""Tests of the learning vault: search."""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from learning.models import (
    LearningDirectory,
    LearningDocument,
)

User = get_user_model()


class LearningSearchTests(TransactionTestCase):
    """search on committed rows, as the site sees them"""

    def setUp(self) -> None:
        self.user = User.objects.create_user("vaultuser", "v@example.com", "pass")
        self.client.force_login(self.user)
        cache.clear()
        self.bob = User.objects.create_user("bob", "b@example.com", "pass")
        self._doc(self.user, "Python Basics", "python-basics.md")
        self._doc(self.user, "SQL Joins Explained", "joins.pdf")
        self._doc(self.bob, "Python Advanced", "advanced.md")

    def _doc(self, owner, title: str, filename: str) -> LearningDocument:
        directory, _ = LearningDirectory.objects.get_or_create(
            owner=owner,
            name="Docs",
            slug="docs",
        )
        document: LearningDocument = LearningDocument.objects.create(
            owner=owner,
            directory=directory,
            title=title,
            original_filename=filename,
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key=f"{owner.pk}-{filename}",
            size_bytes=10,
        )
        return document

    def _titles(self, query: str, **kwargs) -> list[str]:
        from learning.search_utils import search_documents

        return [d.title for d in search_documents(self.user, query, **kwargs)]

    def test_whole_word_match(self) -> None:
        self.assertEqual(self._titles("python"), ["Python Basics"])

    def test_prefix_match(self) -> None:
        self.assertEqual(self._titles("pyth"), ["Python Basics"])

    def test_filename_match(self) -> None:
        self.assertEqual(self._titles("joins.pdf"), ["SQL Joins Explained"])
        self._doc(self.user, "Week One", "lecture-notes_2024.md")
        for query in ("notes", "2024", "lecture-notes", "lecture_notes", "lect"):
            with self.subTest(query=query):
                self.assertEqual(self._titles(query), ["Week One"])

    def test_never_returns_other_users_documents(self) -> None:
        self.assertEqual(self._titles("advanced"), [])

    def test_empty_and_punctuation_queries_return_nothing(self) -> None:
        from learning.search_utils import search_documents

        for query in ("", "   ", "!!!"):
            with self.subTest(query=query):
                self.assertEqual(list(search_documents(self.user, query)), [])

    def test_punctuation_queries_do_not_error(self) -> None:
        for query in ('"', "-", "c++", "'; drop table x", '"python'):
            with self.subTest(query=query):
                self.assertIsInstance(self._titles(query), list)

    def test_results_ordered_by_title(self) -> None:
        self._doc(self.user, "Another Python", "another.md")
        self.assertEqual(self._titles("python"), ["Another Python", "Python Basics"])

    def test_limit_respected(self) -> None:
        self._doc(self.user, "Another Python", "another.md")
        self.assertEqual(len(self._titles("python", limit=1)), 1)

    def test_search_uses_index(self) -> None:
        from learning.search_utils import search_documents

        # The owner filter is selective on a tiny table, so give the planner a realistic one.
        directory = LearningDirectory.objects.get(owner=self.user, slug="docs")
        LearningDocument.objects.bulk_create(
            LearningDocument(
                owner=self.user,
                directory=directory,
                title=f"Filler {n}",
                original_filename=f"filler-{n}.md",
                content_type=LearningDocument.ContentType.MARKDOWN,
                storage_key=f"filler-{n}",
                size_bytes=10,
            )
            for n in range(500)
        )
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE learning_learningdocument")
        sql, params = search_documents(self.user, "python").query.sql_with_params()
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
            cursor.execute("EXPLAIN " + sql, params)
            plan = "\n".join(row[0] for row in cursor.fetchall())
        self.assertIn("learning_document_search", plan)

    def test_search_finds_document(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Unique Title XYZ",
            original_filename="unique.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.get(reverse("learning:search"), {"q": "Unique"})
        self.assertContains(response, "Unique Title XYZ")


class SearchUtilsTests(TestCase):
    """Document search helpers."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("searcher", "s@example.com", "pass")

    def test_search_empty_query_returns_none(self) -> None:
        from learning.search_utils import search_documents

        self.assertEqual(search_documents(self.user, "").count(), 0)
        self.assertEqual(search_documents(self.user, "   ").count(), 0)
