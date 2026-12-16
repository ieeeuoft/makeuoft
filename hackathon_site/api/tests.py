from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from event.models import User
from hackathon_site.tests import SetupUserMixin
from registration.forms import SignUpForm


class AuthAPITestCase(SetupUserMixin, APITestCase):
    """
    The hardware site logs in and out through the API. Nothing else from
    dj_rest_auth is exposed.
    """

    def test_login_and_logout(self):
        response = self.client.post(
            reverse("api:rest_login"),
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get(reverse("api:event:current-user"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.post(reverse("api:rest_logout"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get(reverse("api:event:current-user"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_with_wrong_password(self):
        response = self.client.post(
            reverse("api:rest_login"),
            {"email": self.user.email, "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_change_user_details(self):
        """
        Changing the username to someone else's email would stop them from signing
        up, and names aren't validated here like they are at sign up
        """
        self._login()
        response = self.client.patch(
            "/api/auth/user/",
            {
                "username": "future.applicant@uni.ca",
                "first_name": '=HYPERLINK("http://example.com")',
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "foo@bar.com")
        self.assertEqual(self.user.first_name, "Test")
        form = SignUpForm(
            data={
                "email": "future.applicant@uni.ca",
                "first_name": "Future",
                "last_name": "Applicant",
                "password1": "Sup3r$ecretPw!",
                "password2": "Sup3r$ecretPw!",
                "g-recaptcha-response": "PASSED",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_cannot_change_password_without_old_password(self):
        self._login()
        response = self.client.post(
            "/api/auth/password/change/",
            {"new_password1": "N3w!Passw0rdXyz", "new_password2": "N3w!Passw0rdXyz"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_password_reset_does_not_reveal_accounts(self):
        """
        It returned a server error for registered emails only. Passwords are reset
        on the main site.
        """
        self.client.raise_request_exception = False
        for email in ("nobody@example.com", self.user.email):
            response = self.client.post(
                "/api/auth/password/reset/", {"email": email}, format="json"
            )
            self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        response = self.client.post(
            "/api/auth/password/reset/confirm/",
            {
                "uid": "x",
                "token": "x",
                "new_password1": "N3w!Passw0rdXyz",
                "new_password2": "N3w!Passw0rdXyz",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password(self.password))
