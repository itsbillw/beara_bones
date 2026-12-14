"""
URL routing for the home app.

Included from project urls.py at '' so these paths are at the site root.
Use {% url 'home:index' %}, etc., in templates.
"""

from django.urls import path

from .views import about_me, football_teaser, index, poetry, service_status, site_pulse

app_name = "home"
urlpatterns = [
    path("", index, name="index"),
    path("about", about_me, name="about"),
    path("_landing/status", service_status, name="service_status"),
    path("_site/pulse", site_pulse, name="site_pulse"),
    path("_landing/football", football_teaser, name="football_teaser"),
    path("if-", poetry, name="if-"),  # Poem page; name has hyphen to match title.
]
