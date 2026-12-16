from dj_rest_auth.serializers import LoginSerializer as _LoginSerializer
from dj_rest_auth.views import LoginView as _LoginView
from rest_framework.exceptions import ValidationError

from hackathon_site.throttling import FAILED_LOGINS, TOO_MANY_LOGINS_MESSAGE


class LoginSerializer(_LoginSerializer):
    """
    Counts failed logins with the main site's login form (by username or email, not
    by IP address), and refuses a blocked account even with the right password.
    """

    def validate(self, attrs):
        account = attrs.get("email") or attrs.get("username")
        if not account:
            return super().validate(attrs)

        if FAILED_LOGINS.is_blocked(account):
            raise ValidationError(TOO_MANY_LOGINS_MESSAGE)

        try:
            attrs = super().validate(attrs)
        except ValidationError:
            FAILED_LOGINS.add_attempt(account)
            raise

        FAILED_LOGINS.clear(account)
        return attrs


class LoginView(_LoginView):
    serializer_class = LoginSerializer
