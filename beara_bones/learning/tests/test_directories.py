"""Tests of the learning vault: directories."""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from learning.forms import InviteSignupForm
from learning.models import (
    LearningDirectory,
)
from learning.tree_utils import active_directory_path, build_directory_tree

User = get_user_model()


class LearningTreeUtilsTests(TestCase):
    def setUp(self) -> None:
        self.user = User.objects.create_user("treeuser", "t@example.com", "pass")
        self.root = LearningDirectory.objects.create(
            owner=self.user,
            name="Root",
            slug="root",
        )
        self.child = LearningDirectory.objects.create(
            owner=self.user,
            name="Child",
            slug="child",
            parent=self.root,
        )

    def test_build_directory_tree_nests_children(self) -> None:
        dirs = list(LearningDirectory.objects.filter(owner=self.user))
        tree = build_directory_tree(dirs)
        self.assertEqual(len(tree), 1)
        self.assertEqual(tree[0].directory.id, self.root.id)
        self.assertEqual(len(tree[0].children), 1)
        self.assertEqual(tree[0].children[0].directory.id, self.child.id)

    def test_active_directory_path_includes_ancestors(self) -> None:
        path = active_directory_path(self.child)
        self.assertEqual(path, {self.root.id, self.child.id})


class DirectoryNameCaseTests(TestCase):
    """The database refuses folder names that differ only by case, as the old database did."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("casey", "case@example.com", "pass")

    def _make(self, name: str, parent: LearningDirectory | None = None) -> LearningDirectory:
        folder: LearningDirectory = LearningDirectory.objects.create(
            owner=self.user, name=name, slug=name.lower(), parent=parent
        )
        return folder

    def test_directory_names_unique_ignoring_case(self) -> None:
        parent = self._make("Docs")
        self._make("Notes", parent)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._make("notes", parent)

    def test_same_name_different_case_allowed_in_other_parent(self) -> None:
        first = self._make("Docs")
        second = self._make("More")
        self._make("Notes", first)
        self._make("notes", second)
        self.assertEqual(LearningDirectory.objects.filter(name__iexact="notes").count(), 2)

    def test_name_taken_compares_lowered_names_like_the_constraint(self) -> None:
        # The Kelvin sign lower-cases to "k": the constraint, name_taken and zip imports must agree.
        self._make("Kilo")
        self.assertTrue(LearningDirectory.name_taken(self.user, None, "KILO"))
        self.assertTrue(LearningDirectory.name_taken(self.user, None, "\u212ailo"))

    def test_signup_refuses_username_differing_only_by_case(self) -> None:
        User.objects.create_user("bill", "b@example.com", "pass")
        form = InviteSignupForm(
            {
                "username": "Bill",
                "email": "x@example.com",
                "password1": "a-long-Pass-phrase-93",  # pragma: allowlist secret
                "password2": "a-long-Pass-phrase-93",  # pragma: allowlist secret
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)
