"""Shared Django settings for beara_bones."""

import os
from pathlib import Path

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
    "django_htmx",
    "home",
    "data",
    "learning",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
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
                "home.context_processors.self_hosted_services",
            ],
        },
    },
]

WSGI_APPLICATION = "beara_bones.wsgi.application"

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

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
X_FRAME_OPTIONS = "SAMEORIGIN"

# Django 5.1 removed STATICFILES_STORAGE; it must be configured via STORAGES.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": BASE_DIR / "cache",
        "OPTIONS": {"MAX_ENTRIES": 100},
        "TIMEOUT": 600,
    },
}
FOOTBALL_DASHBOARD_CACHE_TIMEOUT = 600

REDIS_URL = os.getenv("REDIS_URL", "").strip()
if REDIS_URL:
    INSTALLED_APPS.append("django_rq")
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
            "TIMEOUT": FOOTBALL_DASHBOARD_CACHE_TIMEOUT,
        },
    }
    RQ_QUEUES = {
        "default": {
            "URL": REDIS_URL,
            "DEFAULT_TIMEOUT": 3600,
        },
    }

LOGIN_URL = "/learning/login/"
LOGIN_REDIRECT_URL = "/learning/"
LOGOUT_REDIRECT_URL = "/learning/"
LEARNING_MAX_UPLOAD_MB = int(os.getenv("LEARNING_MAX_UPLOAD_MB", "25"))
LEARNING_INVITE_EXPIRY_DAYS = int(os.getenv("LEARNING_INVITE_EXPIRY_DAYS", "7"))

# Public Uptime Kuma status page used for live status dots on the landing page.
# Set UPTIME_KUMA_URL to an empty string to disable.
UPTIME_KUMA_URL = os.getenv("UPTIME_KUMA_URL", "https://status.itsbillw.eu").strip()
UPTIME_KUMA_STATUS_SLUG = os.getenv("UPTIME_KUMA_STATUS_SLUG", "status").strip()
# The monitor that tracks this site, shown as the "site is up" stat on the landing page.
UPTIME_KUMA_SITE_MONITOR = os.getenv("UPTIME_KUMA_SITE_MONITOR", "Django").strip()
