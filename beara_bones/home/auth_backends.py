"""Sign-in that ignores the case of the username, as the old database's collation did."""

from typing import Any

from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User
from django.http import HttpRequest
from django.views.decorators.debug import sensitive_variables

UserModel = get_user_model()


class CaseInsensitiveModelBackend(ModelBackend):
    """``ModelBackend`` that finds the user with ``username__iexact``.

    If two accounts differ only by case, nobody is authenticated: guessing could
    sign someone into the wrong account. A unique index on ``LOWER(username)`` makes
    that impossible in the database; the refusal stays as defence in depth.
    """

    @sensitive_variables("password")
    def authenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs: Any,
    ) -> User | None:
        if username is None:
            username = kwargs.get(UserModel.USERNAME_FIELD)
        if username is None or password is None:
            return None
        matches = list(UserModel._default_manager.filter(**{f"{UserModel.USERNAME_FIELD}__iexact": username})[:2])
        if len(matches) == 1:
            user = matches[0]
            if user.check_password(password) and self.user_can_authenticate(user):
                return user
            return None
        # No match, or an ambiguous one: run the hasher anyway so timing doesn't reveal which.
        UserModel().set_password(password)
        return None

    @sensitive_variables("password")
    async def aauthenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs: Any,
    ) -> User | None:
        return await sync_to_async(self.authenticate)(request, username=username, password=password, **kwargs)
