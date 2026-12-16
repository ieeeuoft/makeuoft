"""
Limits on repeated attempts (failed logins, password reset emails, team codes),
counted in the cache (Redis in production).

In production, requests reach Django through nginx and the Docker Swarm ingress, so
REMOTE_ADDR can be the same proxy address for everyone. These limits are therefore
never per IP address: they are per account (the submitted username or email, or the
signed-in user), so one person reaching a limit can't lock anyone else out.
"""

import hashlib
import logging

from django import forms
from django.core.cache import cache

logger = logging.getLogger(__name__)


class AttemptLimit:
    """
    Allows ``limit`` attempts per key in a window of ``window`` seconds, counted from
    the first attempt. Once the limit is reached, ``is_blocked`` is true until the
    window ends.

    If the cache can't be reached, nothing is blocked (and a warning is logged):
    logging in, password resets and joining teams must keep working without Redis.
    """

    def __init__(self, scope, limit, window):
        self.scope = scope
        self.limit = limit
        self.window = window

    def _cache_key(self, key):
        # Hashed, so emails aren't stored in the cache and any key is valid
        digest = hashlib.sha256(str(key).strip().lower().encode()).hexdigest()
        return f"attempts:{self.scope}:{digest}"

    def is_blocked(self, key):
        try:
            return cache.get(self._cache_key(key), 0) >= self.limit
        except Exception as error:
            logger.warning("Could not read the %s attempts: %r", self.scope, error)
            return False

    def add_attempt(self, key):
        cache_key = self._cache_key(key)
        try:
            # add() does nothing if the key exists, so the window starts at the
            # first attempt
            cache.add(cache_key, 0, timeout=self.window)
            try:
                cache.incr(cache_key)
            except ValueError:
                # The window ended between add() and incr()
                cache.set(cache_key, 1, timeout=self.window)
        except Exception as error:
            logger.warning("Could not count a %s attempt: %r", self.scope, error)

    def clear(self, key):
        try:
            cache.delete(self._cache_key(key))
        except Exception as error:
            logger.warning("Could not clear the %s attempts: %r", self.scope, error)


# Shared by the main site, admin and hardware site (API) logins
FAILED_LOGINS = AttemptLimit("login", limit=10, window=15 * 60)
PASSWORD_RESET_EMAILS = AttemptLimit("password-reset", limit=5, window=60 * 60)
FAILED_TEAM_JOINS = AttemptLimit("team-join", limit=20, window=15 * 60)

# The same for every username, registered or not, so it doesn't reveal accounts
TOO_MANY_LOGINS_MESSAGE = (
    "Too many failed login attempts. Please wait 15 minutes and try again, or "
    "reset your password."
)
TOO_MANY_TEAM_JOINS_MESSAGE = (
    "Too many incorrect team codes. Please wait 15 minutes and try again."
)


class LimitFailedLoginsMixin:
    """
    For AuthenticationForm subclasses: after FAILED_LOGINS.limit failed attempts for
    a username, refuse it (even with the right password) until the window ends.
    """

    def clean(self):
        username = self.cleaned_data.get("username")
        if not username:
            return super().clean()

        if FAILED_LOGINS.is_blocked(username):
            raise forms.ValidationError(
                TOO_MANY_LOGINS_MESSAGE, code="too_many_attempts"
            )

        try:
            cleaned_data = super().clean()
        except forms.ValidationError:
            FAILED_LOGINS.add_attempt(username)
            raise

        # Only a successful login starts the count again (not, say, a submission
        # without a password, which never tries to authenticate)
        if self.get_user() is not None:
            FAILED_LOGINS.clear(username)
        return cleaned_data
