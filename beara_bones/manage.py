#!/usr/bin/env python
"""
Django management script. Run from this directory (beara_bones/).

The settings module comes from, in order:
  1. DJANGO_SETTINGS_MODULE in the environment (e.g. set by the Makefile)
  2. DJANGO_SETTINGS_MODULE in the repo-root .env (e.g. beara_bones.settings.prod on the Pi)
  3. beara_bones.settings.dev
"""

import os
import sys
from pathlib import Path

REPO_ROOT_ENV = Path(__file__).resolve().parent.parent / ".env"


def load_env_file(path: Path = REPO_ROOT_ENV) -> None:
    """Load .env so it can choose the settings module; existing env vars win."""
    from dotenv import load_dotenv

    load_dotenv(path, override=False)


def main() -> None:
    """Run administrative tasks."""
    load_env_file()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "beara_bones.settings.dev")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?",
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
