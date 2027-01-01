"""Whether the About me page is shown, and who may see it (ADR-0031).

The lookups here ask the database, so they may raise `django.db.Error`. The callers catch that: a stopped
database mustn't take `/about` or the sitemap down with it.
"""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser, User

from home.models import AboutMe


def is_public(entry: AboutMe) -> bool:
    """True if visitors may see ``entry``. Without a name and a bold line there is nothing to show them."""
    return entry.shown and bool(entry.name) and bool(entry.bold_line)


def _may_preview(user: AbstractBaseUser | AnonymousUser) -> bool:
    # has_perm alone would allow an account that can't sign in to the admin.
    if not (isinstance(user, User) and user.is_active and user.is_staff):
        return False
    # Either right opens the form, as everywhere in Django's admin, so either one shows the saved page.
    return user.has_perm("home.view_aboutme") or user.has_perm("home.change_aboutme")


def entry_for(user: AbstractBaseUser | AnonymousUser) -> AboutMe | None:
    """The entry, if there is one and ``user`` may see it.

    One read of it, so that a save in between can't let a visitor see what was just hidden.
    """
    entry = AboutMe.objects.first()
    if entry is not None and (is_public(entry) or _may_preview(user)):
        return entry
    return None


def is_shown() -> bool:
    entry = AboutMe.objects.first()
    return entry is not None and is_public(entry)


def can_see(user: AbstractBaseUser | AnonymousUser) -> bool:
    return entry_for(user) is not None
