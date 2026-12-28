"""Tests of the home app: the static files as production serves them (hashed names)."""

import re
import tempfile
from pathlib import Path

from beara_bones.settings.base import STORAGES
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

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
