"""Tests of the home app: the static files as production serves them (hashed names)."""

import re
import tempfile
from io import StringIO
from pathlib import Path

from beara_bones.settings.base import STORAGES
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from home.models import AboutMe

from .test_about_me_page import BREAK, PREVIEW, database_stopped

IMPORT = re.compile(r'(?:from|import)\s*"\./([^"]+)"')


class CollectStaticTests(SimpleTestCase):
    """`make deploy` runs collectstatic, which works out every file's hashed name."""

    def test_every_module_import_gets_its_hashed_name(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            with override_settings(STORAGES=STORAGES, STATIC_ROOT=root):
                # Fails if modules import each other in a circle, or are nested too deep for the storage.
                call_command("collectstatic", interactive=False, verbosity=0)
            folder = Path(root) / "data" / "js" / "season"
            hashed = [path for path in folder.glob("*.js") if re.search(r"\.[0-9a-f]{12}\.js$", path.name)]
            self.assertIn("main", {path.name.split(".")[0] for path in hashed})
            for path in hashed:
                for name in IMPORT.findall(path.read_text()):
                    with self.subTest(module=path.name, imports=name):
                        self.assertRegex(name, r"^\w+\.[0-9a-f]{12}\.js$")
                        self.assertTrue((folder / name).exists())


class AboutMePagesTests(TestCase):
    def test_the_about_me_pages_open_with_the_live_file_names(self) -> None:
        """A mistyped file name is an error page on the live site, and passes everywhere else."""
        call_command("seed_demo_about_me", "--force", stdout=StringIO())
        with tempfile.TemporaryDirectory() as root, override_settings(STORAGES=STORAGES, STATIC_ROOT=root):
            call_command("collectstatic", interactive=False, verbosity=0)
            self.assertRegex(self._open("/about/me"), r"home/css/about_me\.[0-9a-f]{12}\.css")
            with database_stopped():
                self.assertIn(BREAK, self._open("/about/me", status=503))
            self.client.force_login(get_user_model().objects.create_superuser("owner"))
            form = self._open(reverse("admin:home_aboutme_change", args=[1]))
            self.assertRegex(form, r"home/css/admin_about_me\.[0-9a-f]{12}\.css")
            AboutMe.objects.update(shown=False)
            self.assertIn(PREVIEW, self._open("/about/me").replace("&#x27;", "'"))

    def _open(self, path: str, *, status: int = 200) -> str:
        response = self.client.get(path)
        self.assertEqual(response.status_code, status)
        return response.content.decode()
