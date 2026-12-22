"""Tests of the home app: db counts."""

import io
import json
import tempfile
from pathlib import Path

from data.models import League, PipelineRun, Season
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, TransactionTestCase

from home.db_counts import CUTOVER_EXCLUDES, model_counts


class DbCountsTests(TestCase):
    def test_counts_every_concrete_model(self) -> None:
        User = get_user_model()
        before = model_counts()
        User.objects.create_user("alice", "a@example.com", "pw-1")
        User.objects.create_user("bob", "b@example.com", "pw-2")
        after = model_counts()
        for label in ("auth.User", "learning.LearningDocument", "data.League", "auth.User_groups"):
            self.assertIn(label, after)
        # Fixture reads the pipeline's serving table (managed = False): not Django's to count or move.
        self.assertNotIn("data.Fixture", after)
        self.assertTrue(all(isinstance(n, int) for n in after.values()))
        self.assertEqual(after["auth.User"], User.objects.count())
        self.assertEqual(after["auth.User"], before["auth.User"] + 2)

    def test_command_prints_sorted_json(self) -> None:
        out = io.StringIO()
        call_command("db_counts", stdout=out)
        parsed = json.loads(out.getvalue())
        self.assertEqual(list(parsed), sorted(parsed))
        self.assertEqual(parsed, model_counts())


class CutoverRoundTripTests(TransactionTestCase):
    def test_dump_and_load_round_trip_keeps_counts_and_sequences(self) -> None:
        from django.contrib.admin.models import ADDITION, LogEntry
        from django.contrib.auth.models import Group, Permission
        from django.contrib.contenttypes.models import ContentType
        from learning.models import (
            LearningActivity,
            LearningDirectory,
            LearningDocument,
            LearningInvite,
            LearningStarred,
            LearningTag,
        )

        User = get_user_model()
        # Football data lives in the pipeline's serving tables, not in what the cutover moves.
        League.objects.create(id=990001, name="Cutover League", order=1)
        Season.objects.create(api_year=1999, display="1999/00")
        # A deleted user leaves a gap, so ids on the live site are not 1, 2, 3...
        User.objects.create_user("gone", "g@example.com", "pw-0").delete()
        user = User.objects.create_user("bill", "b@example.com", "pw-1")
        self.assertGreater(user.pk, 1)
        folder = LearningDirectory.objects.create(owner=user, name="Notes")
        tag = LearningTag.objects.create(owner=user, name="Spanish")
        doc = LearningDocument.objects.create(
            owner=user,
            directory=folder,
            title="Verbs",
            original_filename="verbs.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="docs/verbs.md",
        )
        doc.tags.add(tag)
        LearningInvite.objects.create(email="x@example.com", created_by=user)
        PipelineRun.objects.create(league_id=1, season_year=2025, source="cli")
        LearningActivity.objects.create(user=user, document=doc, last_page=3)
        LearningStarred.objects.create(user=user, document=doc)
        permission = Permission.objects.get(codename="view_user")
        group = Group.objects.create(name="Learners")
        group.permissions.add(permission)
        user.groups.add(group)
        user.user_permissions.add(permission)
        LogEntry.objects.create(
            user=user,
            content_type=ContentType.objects.get_for_model(User),
            object_id=str(user.pk),
            object_repr="bill",
            action_flag=ADDITION,
        )

        user_pk_before = user.pk
        through = LearningDocument.tags.through
        before = model_counts()
        before_links = through.objects.count()
        self.assertEqual(before_links, 1)

        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / "cutover.json"
            args = ["--natural-foreign"]
            # The serving tables are the pipeline's, and are there only if an earlier test published them.
            pipelines = [model._meta.label for model in apps.get_models() if not model._meta.managed]
            for name in (*CUTOVER_EXCLUDES, *pipelines):
                args += ["--exclude", name]
            call_command("dumpdata", *args, output=str(dump), verbosity=0)
            call_command("flush", interactive=False, verbosity=0)
            self.assertEqual(User.objects.count(), 0)
            call_command("loaddata", str(dump), verbosity=0)

        # The cutover keeps ids: admin log object_ids, users/<id>/ upload paths and cache keys use them
        self.assertEqual(User.objects.get(username=user.username).pk, user_pk_before)

        after = model_counts()
        excluded_apps = {n for n in CUTOVER_EXCLUDES if "." not in n}
        excluded_models = {n.lower() for n in CUTOVER_EXCLUDES if "." in n}
        compared = [
            label
            for label in before
            if label.split(".")[0] not in excluded_apps and label.lower() not in excluded_models
        ]
        self.assertIn("data.League", compared)
        self.assertNotIn("data.Fixture", compared)
        self.assertIn("learning.LearningDocument", compared)
        for link in ("auth.User_groups", "auth.User_user_permissions", "auth.Group_permissions"):
            self.assertIn(link, compared)
        # Every compared model must hold rows, so a model added later and left unseeded fails here
        # instead of passing as 0 == 0. Add a label to EXPECTED_EMPTY only if it can't be seeded.
        expected_empty: set[str] = set()
        for label in compared:
            if label not in expected_empty:
                self.assertGreater(before[label], 0, f"{label} is not seeded")
            self.assertEqual(after[label], before[label], label)
        self.assertEqual(through.objects.count(), before_links)

        # Sequences were reset by loaddata: new rows must not collide with loaded ones.
        PipelineRun.objects.create(league_id=2, season_year=2025, source="cli")
        Season.objects.create(api_year=2099, display="2099/00")
