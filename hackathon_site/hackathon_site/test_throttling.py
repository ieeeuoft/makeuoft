import re
import time
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from event.models import User
from hackathon_site.tests import SetupUserMixin
from hackathon_site.throttling import (
    AttemptLimit,
    FAILED_LOGINS,
    FAILED_TEAM_JOINS,
    PASSWORD_RESET_EMAILS,
    TOO_MANY_LOGINS_MESSAGE,
    TOO_MANY_TEAM_JOINS_MESSAGE,
)
from registration.models import Team as RegistrationTeam

INVALID_LOGIN_MESSAGE = "Please enter a correct username and password"


class AttemptLimitTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.limit = AttemptLimit("test", limit=3, window=60)

    def test_blocks_once_the_limit_is_reached(self):
        for _ in range(2):
            self.limit.add_attempt("someone@example.com")
            self.assertFalse(self.limit.is_blocked("someone@example.com"))

        # Usernames are compared ignoring case and surrounding spaces
        self.limit.add_attempt(" Someone@Example.com ")
        self.assertTrue(self.limit.is_blocked("SOMEONE@example.com"))
        self.assertFalse(self.limit.is_blocked("someone.else@example.com"))

    def test_clear(self):
        for _ in range(3):
            self.limit.add_attempt("someone@example.com")
        self.limit.clear("someone@example.com")
        self.assertFalse(self.limit.is_blocked("someone@example.com"))

    def test_block_ends_with_the_window(self):
        for _ in range(3):
            self.limit.add_attempt("someone@example.com")
        with patch("time.time", return_value=time.time() + 61):
            self.assertFalse(self.limit.is_blocked("someone@example.com"))

    @patch("hackathon_site.throttling.cache")
    def test_cache_errors_block_nothing(self, mock_cache):
        """Logging in doesn't depend on Redis being up"""
        mock_cache.get.side_effect = ConnectionError
        mock_cache.add.side_effect = ConnectionError
        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            self.limit.add_attempt("someone@example.com")
            self.assertFalse(self.limit.is_blocked("someone@example.com"))


class FailedLoginLimitTestCase(SetupUserMixin, APITestCase):
    """
    Failed logins are limited per account, not per IP address: in production every
    request can come from the proxy's address.
    """

    def _fail_logins(self, username, count=FAILED_LOGINS.limit):
        for _ in range(count):
            response = self.client.post(
                reverse("event:login"), {"username": username, "password": "wrong"}
            )
            self.assertContains(response, INVALID_LOGIN_MESSAGE)

    def _site_login(self, username=None, password=None):
        return self.client.post(
            reverse("event:login"),
            {
                "username": username or self.user.username,
                "password": password or self.password,
            },
        )

    def test_site_login_blocked_after_failed_attempts(self):
        self._fail_logins(self.user.username)

        # Even the right password is refused until the block ends
        response = self._site_login()
        self.assertContains(response, TOO_MANY_LOGINS_MESSAGE)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_block_does_not_reveal_accounts(self):
        """Unregistered usernames are counted and blocked the same way"""
        self._fail_logins("nobody@example.com")
        response = self._site_login("nobody@example.com", "wrong")
        self.assertContains(response, TOO_MANY_LOGINS_MESSAGE)
        self.assertNotContains(response, INVALID_LOGIN_MESSAGE)

    def test_other_accounts_can_still_log_in(self):
        self._fail_logins("someone.else@example.com")
        response = self._site_login()
        self.assertRedirects(
            response, reverse("event:dashboard"), fetch_redirect_response=False
        )

    def test_successful_login_starts_the_count_again(self):
        self._fail_logins(self.user.username, FAILED_LOGINS.limit - 1)
        self._site_login()
        self.client.logout()

        self._fail_logins(self.user.username, FAILED_LOGINS.limit - 1)
        self._site_login()
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_submission_without_password_does_not_start_the_count_again(self):
        self._fail_logins(self.user.username, FAILED_LOGINS.limit - 1)
        self.client.post(reverse("event:login"), {"username": self.user.username})
        self._fail_logins(self.user.username, 1)

        response = self._site_login()
        self.assertContains(response, TOO_MANY_LOGINS_MESSAGE)

    def test_admin_login_blocked_after_failed_attempts(self):
        self.user.is_staff = True
        self.user.save()
        for _ in range(FAILED_LOGINS.limit):
            response = self.client.post(
                reverse("admin:login"),
                {"username": self.user.username, "password": "wrong"},
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.post(
            reverse("admin:login"),
            {"username": self.user.username, "password": self.password},
        )
        self.assertContains(response, TOO_MANY_LOGINS_MESSAGE)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_api_login_blocked_after_failed_attempts(self):
        for _ in range(FAILED_LOGINS.limit):
            response = self.client.post(
                reverse("api:rest_login"),
                {"email": self.user.email, "password": "wrong"},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.post(
            reverse("api:rest_login"),
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(), {"non_field_errors": [TOO_MANY_LOGINS_MESSAGE]}
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logins_share_one_count(self):
        """Switching between the site, admin and API logins gives no more tries"""
        self._fail_logins(self.user.username, FAILED_LOGINS.limit - 1)
        self.client.post(
            reverse("api:rest_login"),
            {"email": self.user.email, "password": "wrong"},
            format="json",
        )
        response = self._site_login()
        self.assertContains(response, TOO_MANY_LOGINS_MESSAGE)


class PasswordResetEndsLoginBlockTestCase(SetupUserMixin, TestCase):
    def test_reset_password_ends_login_block(self):
        for _ in range(FAILED_LOGINS.limit):
            self.client.post(
                reverse("event:login"),
                {"username": self.user.username, "password": "wrong"},
            )
        response = self.client.post(
            reverse("event:login"),
            {"username": self.user.username, "password": self.password},
        )
        self.assertContains(response, TOO_MANY_LOGINS_MESSAGE)

        self.client.post(reverse("event:reset_password"), {"email": self.user.email})
        reset_link = re.search(
            r"http://testserver(/accounts/reset_password_confirm/[^/]+/[^/]+/)",
            mail.outbox[0].body,
        ).group(1)
        response = self.client.get(reset_link)
        self.client.post(
            response.url,
            {"new_password1": "N3w!Passw0rdXyz", "new_password2": "N3w!Passw0rdXyz"},
        )

        response = self.client.post(
            reverse("event:login"),
            {"username": self.user.username, "password": "N3w!Passw0rdXyz"},
        )
        self.assertRedirects(
            response, reverse("event:dashboard"), fetch_redirect_response=False
        )


class PasswordResetLimitTestCase(SetupUserMixin, TestCase):
    def _request_reset(self, email):
        response = self.client.post(reverse("event:reset_password"), {"email": email})
        # Always the same answer, whether or not an email was sent
        self.assertRedirects(response, reverse("event:reset_password_done"))

    def test_reset_emails_are_limited_per_address(self):
        for _ in range(PASSWORD_RESET_EMAILS.limit + 2):
            self._request_reset(self.user.email)
        self.assertEqual(len(mail.outbox), PASSWORD_RESET_EMAILS.limit)

    def test_other_addresses_are_not_limited(self):
        other_user = User.objects.create_user(
            username="other@bar.com", email="other@bar.com", password="foobar123"
        )
        for _ in range(PASSWORD_RESET_EMAILS.limit):
            self._request_reset(self.user.email)
        self._request_reset(other_user.email)
        self.assertEqual(mail.outbox[-1].to, [other_user.email])


class TeamJoinLimitTestCase(SetupUserMixin, TestCase):
    """Team codes can't be guessed to join other teams or see their members"""

    def setUp(self):
        super().setUp()
        self.view = reverse("event:dashboard")
        self._apply()
        self._login()

    def _fail_joins(self, count=FAILED_TEAM_JOINS.limit):
        for i in range(count):
            response = self.client.post(self.view, {"team_code": f"ZZZ{i:02}"})
            self.assertContains(response, "does not exist")

    def test_join_blocked_after_wrong_codes(self):
        team = RegistrationTeam.objects.create()
        self._fail_joins()

        response = self.client.post(self.view, {"team_code": team.team_code})
        self.assertContains(response, TOO_MANY_TEAM_JOINS_MESSAGE)
        self.user.application.refresh_from_db()
        self.assertNotEqual(self.user.application.team, team)

        # Nothing is revealed about other codes either
        response = self.client.post(self.view, {"team_code": "NOPE1"})
        self.assertContains(response, TOO_MANY_TEAM_JOINS_MESSAGE)
        self.assertNotContains(response, "does not exist")

    def test_joining_a_team_still_works_below_the_limit(self):
        team = RegistrationTeam.objects.create()
        self._fail_joins(FAILED_TEAM_JOINS.limit - 1)

        response = self.client.post(self.view, {"team_code": team.team_code})
        self.assertRedirects(response, self.view)
        self.user.application.refresh_from_db()
        self.assertEqual(self.user.application.team, team)


def broken_cache():
    """A cache whose every call fails, like production's with an empty REDIS_URI"""
    error = ConnectionError("Error connecting to None:6379")
    mock_cache = MagicMock()
    for method in ("get", "add", "incr", "set", "delete"):
        getattr(mock_cache, method).side_effect = error
    return mock_cache


@patch("hackathon_site.throttling.cache", new_callable=broken_cache)
class BrokenCacheTestCase(SetupUserMixin, APITestCase):
    """Without a working cache, nothing is limited, but nothing breaks either"""

    def test_site_login(self, _):
        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("event:login"),
                {"username": self.user.username, "password": "wrong"},
            )
        self.assertContains(response, INVALID_LOGIN_MESSAGE)

        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("event:login"),
                {"username": self.user.username, "password": self.password},
            )
        self.assertRedirects(
            response, reverse("event:dashboard"), fetch_redirect_response=False
        )

    def test_admin_login(self, _):
        self.user.is_staff = True
        self.user.save()
        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("admin:login"),
                {"username": self.user.username, "password": self.password},
            )
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_api_login(self, _):
        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("api:rest_login"),
                {"email": self.user.email, "password": self.password},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_password_reset(self, _):
        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("event:reset_password"), {"email": self.user.email}
            )
        self.assertRedirects(response, reverse("event:reset_password_done"))
        self.assertEqual(len(mail.outbox), 1)

    def test_team_join(self, _):
        self._apply()
        self._login()
        team = RegistrationTeam.objects.create()
        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("event:dashboard"), {"team_code": "NOPE1"}
            )
        self.assertContains(response, "Team NOPE1 does not exist.")

        with self.assertLogs("hackathon_site.throttling", "WARNING"):
            response = self.client.post(
                reverse("event:dashboard"), {"team_code": team.team_code}
            )
        self.assertRedirects(response, reverse("event:dashboard"))
        self.user.application.refresh_from_db()
        self.assertEqual(self.user.application.team, team)
