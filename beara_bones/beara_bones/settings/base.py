"""Shared Django settings for beara_bones."""

import os
from datetime import timedelta
from pathlib import Path

from django.utils.csp import CSP
from dotenv import load_dotenv

# Project root (directory containing manage.py).
BASE_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BASE_DIR.parent

load_dotenv(REPO_ROOT / ".env")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    "django_htmx",
    "django_tasks_db",
    "axes",
    "home",
    "data",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Last, as django-axes asks: it turns a locked-out sign-in into the lockout page.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "beara_bones.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.csp",
                "home.context_processors.self_hosted_services",
                "home.context_processors.site_meta",
                "home.context_processors.release",
                "home.context_processors.contact",
            ],
            "builtins": ["home.templatetags.icons"],
        },
    },
]

WSGI_APPLICATION = "beara_bones.wsgi.application"

# AxesStandaloneBackend comes first: it refuses a locked-out attempt before any password is checked.
AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", "home.auth_backends.CaseInsensitiveModelBackend"]

# Login throttling (django-axes) for the admin's sign-in page: five failed sign-ins for one username from one
# address lock that pair out for 15 minutes; a success clears the count. Usernames are lower-cased first
# (sign-in ignores case). NGINX's limit_req on the login path caps the rate on top.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False  # 15 minutes from the lockout, not from the last try
AXES_DISABLE_ACCESS_LOG = True  # no row per successful sign-in; failed attempts are still recorded
AXES_USERNAME_CALLABLE = "home.throttle.username"
AXES_CLIENT_IP_CALLABLE = "home.throttle.client_ip"
AXES_LOCKOUT_TEMPLATE = "home/locked_out.html"
# Read the client address from X-Real-IP (set by NGINX). prod.py turns it on; elsewhere anyone could send it.
TRUST_X_REAL_IP = False

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Europe/Madrid"
USE_I18N = True
USE_TZ = True

# One database for development, CI and production: Postgres over TCP with a password.
# The defaults match compose.yaml (`make db-up`); production sets all five in .env.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "beara"),
        "USER": os.getenv("DB_USER", "beara"),
        "PASSWORD": os.getenv("DB_PASSWORD", "beara"),
        "HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    },
}

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# No page may be framed, not even by this site, as the CSP's frame-ancestors 'none' says.
# In production NGINX sends this header in place of Django's: keep docs/deployment.md the same.
X_FRAME_OPTIONS = "DENY"

# Django 5.1 removed STATICFILES_STORAGE; it must be configured via STORAGES.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "beara_bones.storage.StaticFilesStorage"},
}

# One file-based cache, shared by every Granian worker and the task worker. It holds
# rendered football data, crests and Uptime Kuma statuses: a few hundred small files at
# most, so there's no need for Redis. Past MAX_ENTRIES, Django culls a third of them.
FOOTBALL_DASHBOARD_CACHE_TIMEOUT = 600
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": BASE_DIR / "cache",
        "OPTIONS": {"MAX_ENTRIES": 1000},
        "TIMEOUT": FOOTBALL_DASHBOARD_CACHE_TIMEOUT,
    },
    # Crests apart, so serving many crests can't evict the season payloads above. A subfolder: the file
    # cache only lists (and culls) the files directly in its own folder.
    "crests": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": BASE_DIR / "cache" / "crests",
        "OPTIONS": {"MAX_ENTRIES": 2000},
        "TIMEOUT": 60 * 60 * 24,
    },
    # What the processes tell each other about a file store in trouble (home/file_store.py). Apart, as a note
    # that was culled could mean a wrong message to the owner.
    "file_store_notes": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": BASE_DIR / "cache" / "file_store_notes",
    },
    # Link previews (data/previews.py), apart for the same reason as the crests. They are the largest files here:
    # the limit keeps them under 150 MB (ADR-0032). An old one is drawn again in its own place, so the week only
    # clears away the links that nobody asks for any more.
    "previews": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": BASE_DIR / "cache" / "previews",
        "OPTIONS": {"MAX_ENTRIES": 1000},
        "TIMEOUT": 60 * 60 * 24 * 7,
    },
}
# Off-site backups (home/offsite.py): an rclone remote path such as "offsite:beara", and the scratch
# database the twice-monthly restore test loads the newest dump into (default: <DB_NAME>_restore_test).
BACKUP_REMOTE = os.getenv("BACKUP_REMOTE", "").strip()
RESTORE_TEST_DB_NAME = os.getenv("RESTORE_TEST_DB_NAME", "").strip()

# Telegram messages when a page fails (home/error_alerts.py). Only production sends them.
ERROR_ALERTS = False

# The deployed commit, for the API ETags; empty means ask git (data/http_cache.py).
RELEASE_ID = os.getenv("RELEASE_ID", "")

# Background tasks: Django's built-in Tasks framework with the database backend
# (django-tasks-db). Tasks are rows in the database; `manage.py db_worker` runs them.
TASKS = {
    "default": {
        "BACKEND": "django_tasks_db.DatabaseBackend",
        "QUEUES": ["default"],
    },
}
# Set TASK_WORKER=true once a db_worker is running (docs/deployment.md). Without one, a
# queued task would never run, so pipeline refreshes start a subprocess instead.
TASK_WORKER = os.getenv("TASK_WORKER", "").strip().lower() in {"1", "true", "yes"}

# Log to stderr, which systemd passes to the journal (`journalctl -u beara-web`), and
# which adds the time. Django's default only logs to the console with DEBUG on, so
# without this a production 500 left no trace. LOG_LEVEL=DEBUG shows more.
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(levelname)s [%(name)s] %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        # Replaces Django's own console handler, which only logs with DEBUG on.
        "django": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
        # Soda logs every contract check at INFO (about 100 lines per league-season) and httpx
        # every request. The pipeline reports failed checks itself, so keep these to warnings
        # unless LOG_LEVEL=DEBUG.
        "soda": {"level": "DEBUG" if LOG_LEVEL == "DEBUG" else "WARNING"},
        "httpx": {"level": "DEBUG" if LOG_LEVEL == "DEBUG" else "WARNING"},
    },
}

LOGIN_URL = "admin:login"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# pytest runs the tests, with settings of their own (settings/test.py); `manage.py test` says so.
TEST_RUNNER = "beara_bones.runner.UsePytest"

# Content Security Policy (Django's built-in CSP middleware).
# Scripts: same-origin files only, plus inline <script nonce="{{ csp_nonce }}"> blocks;
# no inline event handlers or eval. Styles allow inline because htmx and the page scripts
# set style attributes. Every asset is self-hosted, so nothing else needs allowing.
# Set CSP_REPORT_ONLY=true to send the policy as report-only (logs, doesn't block).
CONTENT_SECURITY_POLICY = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CSP.NONCE],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, "data:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
CSP_REPORT_ONLY = os.getenv("CSP_REPORT_ONLY", "").strip().lower() in {"1", "true", "yes"}
SECURE_CSP = {} if CSP_REPORT_ONLY else CONTENT_SECURITY_POLICY
SECURE_CSP_REPORT_ONLY = CONTENT_SECURITY_POLICY if CSP_REPORT_ONLY else {}

# How visitors reach the site's owner. The site shows them to everyone, so nothing private goes here.
# Each one left empty (the default) leaves its link out. Without an email there is no security.txt.
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "").strip()
MASTODON_URL = os.getenv("MASTODON_URL", "").strip()
INSTAGRAM_URL = os.getenv("INSTAGRAM_URL", "").strip()

# A public Uptime Kuma instance, e.g. https://status.example.com. Empty (the default) disables
# the landing page's status dots and the footer pulse.
UPTIME_KUMA_URL = os.getenv("UPTIME_KUMA_URL", "").strip()
UPTIME_KUMA_STATUS_SLUG = os.getenv("UPTIME_KUMA_STATUS_SLUG", "status").strip()
# The monitor that tracks this site, shown as the "site is up" stat on the landing page.
UPTIME_KUMA_SITE_MONITOR = os.getenv("UPTIME_KUMA_SITE_MONITOR", "Django").strip()

# Live CPU, temperature, memory and so on for the About page, read from a Netdata agent
# on the same machine (e.g. http://127.0.0.1:19999). Empty disables the section.
NETDATA_URL = os.getenv("NETDATA_URL", "").strip()
