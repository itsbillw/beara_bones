"""
WSGI entry point for production (Granian: `granian --interface wsgi beara_bones.wsgi:application`).

Exposes `application` for the WSGI server. Uses production settings by default.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "beara_bones.settings.prod")

application = get_wsgi_application()
