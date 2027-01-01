"""
URL routing for the home app.

Included from project urls.py at '' so these paths are at the site root.
Use {% url 'home:index' %}, etc., in templates.
"""

from django.contrib.sitemaps.views import sitemap
from django.urls import path

from . import site_files
from .views import (
    about_me,
    about_site,
    football_teaser,
    healthz,
    index,
    pi_vitals,
    poetry,
    service_status,
    site_pulse,
)

app_name = "home"
urlpatterns = [
    path("", index, name="index"),
    path("about", about_site, name="about"),
    path("about/me", about_me, name="about_me"),
    path("_landing/status", service_status, name="service_status"),
    path("_site/pulse", site_pulse, name="site_pulse"),
    path("healthz", healthz, name="healthz"),
    path("_about/vitals", pi_vitals, name="pi_vitals"),
    path("_landing/football", football_teaser, name="football_teaser"),
    path("if-", poetry, name="if-"),  # Poem page; name has hyphen to match title.
    # Well-known files (see site_files.py).
    path("sitemap.xml", sitemap, {"sitemaps": site_files.SITEMAPS}, name="sitemap"),
    path("robots.txt", site_files.robots_txt, name="robots_txt"),
    path(".well-known/security.txt", site_files.security_txt, name="security_txt"),
    path("site.webmanifest", site_files.webmanifest, name="webmanifest"),
    path("favicon.ico", site_files.favicon_ico, name="favicon"),
]
