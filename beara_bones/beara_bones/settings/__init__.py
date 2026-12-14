"""Django settings package. Use ``beara_bones.settings.dev`` or ``beara_bones.settings.prod``.

This package used to be a single ``beara_bones/settings.py`` module. An old
``DJANGO_SETTINGS_MODULE=beara_bones.settings`` (e.g. left in .env) would load this empty
package, and Django would start with no installed apps and fail with a confusing
"isn't in an application in INSTALLED_APPS" error. Fail clearly instead.
"""

import os

from django.core.exceptions import ImproperlyConfigured

if os.environ.get("DJANGO_SETTINGS_MODULE") == __name__:
    raise ImproperlyConfigured(
        "DJANGO_SETTINGS_MODULE=beara_bones.settings is no longer a settings module. "
        "Use beara_bones.settings.prod in production or beara_bones.settings.dev locally "
        "(check DJANGO_SETTINGS_MODULE in your .env)."
    )
