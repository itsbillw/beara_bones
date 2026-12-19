"""Sign-in that ignores the case of the username, as MariaDB's collation did."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

UserModel = get_user_model()


class CaseInsensitiveModelBackend(ModelBackend):
    """``ModelBackend`` that finds the user with ``username__iexact``.

    If two accounts differ only by case, nobody is authenticated: guessing could
    sign someone into the wrong account.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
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
