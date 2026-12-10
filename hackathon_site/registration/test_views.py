import re
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.query import QuerySet
from django.forms.models import model_to_dict
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from rest_framework import status

from hackathon_site.tests import SetupUserMixin
from registration.forms import ApplicationForm
from registration.models import Application, Team, User
from registration.views import SignUpView


class SignUpViewTestCase(SetupUserMixin, TestCase):
    """
    Tests for the sign up view

    As with other templates, ideally this test would be performed with
    Selenium. Instead, for simplicity, tests are limited to making sure
    the templates render correctly.
    """

    def setUp(self):
        super().setUp()
        self.view = reverse("registration:signup")

    def test_signup_get(self):
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_displays_errors(self):
        """
        Test that the template displays field errors

        All field errors are rendered the same, so using the field
        missing error is the simplest
        """
        response = self.client.post(self.view, {})
        self.assertContains(response, "This field is required", count=6)

    def test_valid_submit_redirect(self):
        data = {
            "email": "testuser@email.com",
            "first_name": "Foo",
            "last_name": "Bar",
            "password1": "abcdef456",
            "password2": "abcdef456",
            "g-recaptcha-response": "PASSED",
        }
        response = self.client.post(self.view, data)
        self.assertRedirects(response, reverse("registration:signup_complete"))
        redirected_response = response.client.get(response.url)
        self.assertContains(redirected_response, "Activate your account")

    def test_lowercases_username(self):
        data = {
            "email": "Testuser@email.com",
            "first_name": "Foo",
            "last_name": "Bar",
            "password1": "abcdef456",
            "password2": "abcdef456",
            "g-recaptcha-response": "PASSED",
        }
        self.client.post(self.view, data)
        self.assertTrue(
            User.objects.filter(
                username="testuser@email.com", email="testuser@email.com"
            ).exists()
        )

    def test_redirects_user_to_dashboard_if_authenticated(self):
        self._login()
        response = self.client.get(self.view)
        self.assertRedirects(response, reverse("event:dashboard"))


class SignUpClosedViewTestCase(TestCase):
    def setUp(self):
        self.view = reverse("registration:signup_closed")

    @override_settings(REGISTRATION_OPEN_DATE=None)
    def test_opening_date_not_announced(self):
        response = self.client.get(self.view)
        self.assertContains(response, "Applications have not opened yet")
        self.assertContains(response, "will be announced soon")

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 2, tzinfo=settings.TZ_INFO)
    )
    @override_settings(
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 3, tzinfo=settings.TZ_INFO)
    )
    @patch("registration.views._now")
    def test_not_open_yet(self, mock_now):
        mock_now.return_value = datetime(2020, 1, 1, tzinfo=settings.TZ_INFO)
        response = self.client.get(self.view)
        self.assertContains(response, "Applications have not opened yet")
        self.assertContains(
            response, settings.REGISTRATION_OPEN_DATE.strftime("%B %-d, %Y")
        )

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 1, tzinfo=settings.TZ_INFO)
    )
    @override_settings(
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 3, tzinfo=settings.TZ_INFO)
    )
    @patch("registration.views._now")
    def test_registration_open(self, mock_now):
        mock_now.return_value = datetime(2020, 1, 2, tzinfo=settings.TZ_INFO)
        response = self.client.get(self.view)
        self.assertContains(response, "Applications are open!")
        self.assertContains(response, reverse("registration:signup"))

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 1, tzinfo=settings.TZ_INFO)
    )
    @override_settings(
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 2, tzinfo=settings.TZ_INFO)
    )
    @patch("registration.views._now")
    def test_closed(self, mock_now):
        mock_now.return_value = datetime(2020, 1, 3, tzinfo=settings.TZ_INFO)
        response = self.client.get(self.view)
        self.assertContains(response, "Applications have closed")
        self.assertContains(
            response, settings.REGISTRATION_CLOSE_DATE.strftime("%B %-d, %Y")
        )


class ActivationViewTestCase(SetupUserMixin, TestCase):
    """
    Test the activation view
    """

    def setUp(self):
        super().setUp()
        self.view_name = "registration:activate"

        self.activation_key = SignUpView().get_activation_key(self.user)

    def _build_view(self, activation_key):
        return reverse(self.view_name, kwargs={"activation_key": activation_key})

    def test_invalid_key(self):
        response = self.client.get(self._build_view("i-am-fake"))
        self.assertContains(response, "Activation link is invalid")
        self.assertContains(response, settings.CONTACT_EMAIL)

    def test_account_already_activated(self):
        self.user.is_active = True
        self.user.save()
        response = self.client.get(self._build_view(self.activation_key))
        self.assertContains(response, "Account already activated")
        self.assertContains(response, reverse("event:login"))
        self.assertNotContains(response, settings.CONTACT_EMAIL)

    @override_settings(ACCOUNT_ACTIVATION_DAYS=0)
    def test_activation_link_expired(self):
        response = self.client.get(self._build_view(self.activation_key))
        self.assertContains(response, "Activation link has expired")
        self.assertContains(response, settings.CONTACT_EMAIL)

    def test_successful_activation(self):
        self.user.is_active = False
        self.user.save()
        activation_key = SignUpView().get_activation_key(self.user)
        response = self.client.get(self._build_view(activation_key))
        self.assertRedirects(response, reverse("event:login"))


class ApplicationViewTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.view = reverse("registration:application")

        self.data = {
            "age": "18",
            "pronouns": "he-him",
            "gender": "man",
            "phone_number": "1234567890",
            "city": "Toronto",
            "country": "canada",
            "dietary_restrictions": "halal",
            "tshirt_size": "L",
            "under_represented_group": "no",
            "sexual_identity": "heterosexual-or-straight",
            "highest_formal_education": "secondary-or-high-school",
            "school": "UofT",
            "study_level": "graduate",
            "graduation_year": "2025",
            "program": "computer science",
            "how_many_hackathons": "2",
            "past_hackathon_info": "n/a",
            "community_problem": "foo",
            "proud_project": "foo",
            "deadline_plan": "foo",
            "discovery_method": "instagram",
            "conduct_agree": True,
            "logistics_agree": True,
        }

        self.team = Team.objects.create()

        self.post_data = self.data.copy()
        self.post_data["resume"] = SimpleUploadedFile(
            "my_resume.pdf", b"%PDF-1.4\nsome content", content_type="application/pdf"
        )

    def test_requires_login(self):
        response = self.client.get(self.view)
        self.assertRedirects(response, f"{reverse('event:login')}?next={self.view}")

    def test_displays_errors(self):
        """
        Test that the template displays errors. All fields are rendered the same.
        """
        self._login()
        form = ApplicationForm(user=self.user)
        num_required_fields = len(
            [field for field in form.fields.values() if field.required]
        )

        response = self.client.post(self.view, {})
        self.assertContains(response, "This field is required", num_required_fields)

    def test_creates_application(self):
        self._login()
        response = self.client.post(self.view, data=self.post_data)
        self.assertRedirects(response, reverse("event:dashboard"))
        self.assertEqual(Application.objects.count(), 1)
        self.assertEqual(Application.objects.first().user, self.user)

    @staticmethod
    def _checkbox_tag(response, name):
        content = response.content.decode()
        return re.search(rf'<input[^>]*name="{name}"[^>]*>', content).group(0)

    def test_saves_ticked_optional_checkboxes_as_true(self):
        """Browsers post a ticked checkbox as "on"; it used to be saved as NULL"""
        self._login()
        data = {**self.post_data, "email_agree": "on", "resume_sharing": "on"}
        response = self.client.post(self.view, data=data)
        self.assertRedirects(response, reverse("event:dashboard"))
        application = Application.objects.get(user=self.user)
        self.assertIs(application.email_agree, True)
        self.assertIs(application.resume_sharing, True)

    def test_saves_unticked_optional_checkboxes_as_false(self):
        self._login()
        response = self.client.post(self.view, data=self.post_data)
        self.assertRedirects(response, reverse("event:dashboard"))
        application = Application.objects.get(user=self.user)
        self.assertIs(application.email_agree, False)
        self.assertIs(application.resume_sharing, False)

    def test_keeps_checkboxes_ticked_after_validation_error(self):
        self._login()
        data = {
            **self.post_data,
            "conduct_agree": "on",
            "logistics_agree": "on",
            "email_agree": "on",
            "resume_sharing": "on",
            "deadline_plan": "",
        }
        response = self.client.post(self.view, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for name in (
            "conduct_agree",
            "logistics_agree",
            "email_agree",
            "resume_sharing",
        ):
            self.assertIn('checked="checked"', self._checkbox_tag(response, name))

    def test_required_checkboxes_are_required_in_the_browser(self):
        self._login()
        response = self.client.get(self.view)
        for name in ("conduct_agree", "logistics_agree"):
            self.assertIn("required", self._checkbox_tag(response, name))
        for name in ("email_agree", "resume_sharing"):
            self.assertNotIn("required", self._checkbox_tag(response, name))

    def test_resume_sharing_is_not_under_mlh_disclaimer(self):
        """
        The MLH disclaimer covers the 3 MLH checkboxes after it; sharing resumes with
        sponsors is separate, so it goes before the disclaimer
        """
        self._login()
        content = self.client.get(self.view).content.decode()
        disclaimer = content.index(
            "The following 3 checkboxes are for this partnership"
        )
        self.assertLess(content.index('name="resume_sharing"'), disclaimer)
        for name in ("conduct_agree", "logistics_agree", "email_agree"):
            self.assertGreater(content.index(f'name="{name}"'), disclaimer)

    def test_rejects_html_resume_sent_as_pdf(self):
        self._login()
        data = {
            **self.post_data,
            "resume": SimpleUploadedFile(
                "cv.html",
                b"<html><script>alert(document.cookie)</script></html>",
                content_type="application/pdf",
            ),
        }
        response = self.client.post(self.view, data=data)
        self.assertContains(response, "Unsupported file type. Allowed file types: PDF.")
        self.assertEqual(Application.objects.count(), 0)

    def test_keeps_school_after_validation_error(self):
        """
        The school is put back into the form with JS after an error. It must not be
        HTML-escaped there, or "Queen's" comes back (and is saved) as "Queen&#39;s".
        """
        self._login()
        data = {**self.post_data, "school": "Queen's A&M", "deadline_plan": ""}
        response = self.client.post(self.view, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(
            response, 'const selectedSchool = "Queen\\u0027s A\\u0026M";'
        )
        self.assertNotContains(response, 'const selectedSchool = "Queen&#39;s')
        # Also rendered as the selected option, in case the school list can't load
        self.assertContains(response, '<option value="Queen&#39;s A&amp;M" selected>')

    def test_redirects_if_has_application(self):
        Application.objects.create(user=self.user, team=self.team, **self.data)
        self._login()
        response = self.client.get(self.view)
        self.assertRedirects(response, reverse("event:dashboard"))
        response = self.client.post(self.view, data=self.post_data)
        self.assertRedirects(response, reverse("event:dashboard"))

    @patch("registration.views.is_registration_open")
    def test_redirects_if_registration_closed(self, mock_is_registration_open):
        mock_is_registration_open.return_value = False
        self._login()
        response = self.client.get(self.view)
        self.assertRedirects(response, reverse("event:dashboard"))
        response = self.client.post(self.view, data=self.post_data)
        self.assertRedirects(response, reverse("event:dashboard"))


class ApplicationAdminTestCase(SetupUserMixin, TestCase):
    """
    Saving an application in the admin validates its stored resume again. That used
    to crash, because the resume validator needs a new upload.
    """

    def setUp(self):
        super().setUp()
        User.objects.create_superuser(
            username="admin@example.com",
            email="admin@example.com",
            password="adminpass123",
        )
        self.client.login(username="admin@example.com", password="adminpass123")
        self.application = self._apply_as_user(self.user, gender="man")
        # Fill in the other required fields, as a real applicant would have
        for field in Application._meta.concrete_fields:
            if field.blank or not field.editable or field.is_relation:
                continue
            if getattr(self.application, field.attname) == "":
                choices = field.choices or []
                value = next((choice for choice, _ in choices if choice), "x")
                setattr(self.application, field.attname, value)
        self.application.save()

    def _form_data(self, prefix=""):
        """The application's current values, without uploading a new resume"""
        return {
            prefix + key: "" if value is None else value
            for key, value in model_to_dict(
                self.application, exclude=["resume"]
            ).items()
        }

    def test_save_application_without_new_resume(self):
        # The stored resume doesn't even exist on disk
        self.assertFalse(
            self.application.resume.storage.exists(self.application.resume.name)
        )
        url = reverse(
            "admin:registration_application_change", args=[self.application.pk]
        )
        response = self.client.post(url, {**self._form_data(), "city": "Montreal"})
        self.assertRedirects(
            response,
            reverse("admin:registration_application_changelist"),
            fetch_redirect_response=False,
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.city, "Montreal")

    def test_save_team_with_applications(self):
        team = self.application.team
        url = reverse("admin:registration_team_change", args=[team.pk])
        data = {
            "team_code": team.team_code,
            "applications-TOTAL_FORMS": 1,
            "applications-INITIAL_FORMS": 1,
            "applications-MIN_NUM_FORMS": 0,
            "applications-MAX_NUM_FORMS": 1000,
            **self._form_data(prefix="applications-0-"),
        }
        response = self.client.post(url, data)
        self.assertRedirects(
            response,
            reverse("admin:registration_team_changelist"),
            fetch_redirect_response=False,
        )


class MiscRegistrationViewsTestCase(TestCase):
    """
    Tests for the straggler registration views, that are just
    defined in the urlconf with TemplateViews.
    """

    def test_signup_complete(self):
        response = self.client.get(reverse("registration:signup_complete"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Test that the default from email was passed in as a context variable
        self.assertContains(response, settings.DEFAULT_FROM_EMAIL)


class LeaveTeamViewTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()

        self.view = reverse("registration:leave-team")

    def test_requires_login(self):
        response = self.client.get(self.view)
        self.assertRedirects(response, f"{reverse('event:login')}?next={self.view}")

    def test_bad_response_for_no_application(self):
        self._login()
        response = self.client.post(self.view)
        self.assertContains(
            response,
            "You have not submitted an application.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def test_leaves_and_deletes_empty_team(self):
        self._login()
        self._apply()
        initial_team_id = self.user.application.team.id

        response = self.client.post(self.view)
        self.assertRedirects(response, reverse("event:dashboard"))
        self.user.application.refresh_from_db()
        self.assertNotEqual(self.user.application.team.id, initial_team_id)
        self.assertEqual(Team.objects.count(), 1)

    def test_leaves_and_does_not_delete_nonempty_team(self):
        self._login()
        application = self._apply()
        new_user = User.objects.create_user(
            username="bob@ross.com", password="hithere987"
        )
        self._apply_as_user(new_user, team=application.team)

        initial_team_id = self.user.application.team.id

        response = self.client.post(self.view)
        self.assertRedirects(response, reverse("event:dashboard"))
        self.user.application.refresh_from_db()
        self.assertNotEqual(self.user.application.team.id, initial_team_id)
        self.assertEqual(Team.objects.count(), 2)

    def test_locks_team_before_leaving(self):
        """
        The team must be locked so it can't be deleted while someone else is
        joining it. SQLite ignores select_for_update, so check that it is requested.
        """
        self._login()
        self._apply()

        with patch.object(
            QuerySet,
            "select_for_update",
            autospec=True,
            side_effect=QuerySet.select_for_update,
        ) as mock_select_for_update:
            response = self.client.post(self.view)

        self.assertRedirects(response, reverse("event:dashboard"))
        mock_select_for_update.assert_called_once()
        self.assertIs(mock_select_for_update.call_args.args[0].model, Team)

    @patch("registration.views.is_registration_open")
    def test_registration_has_closed(self, mock_is_registration_open):
        mock_is_registration_open.return_value = False
        self._login()
        response = self.client.post(self.view)
        self.assertContains(
            response,
            "You cannot change teams after registration has closed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def test_get_does_not_leave_team(self):
        """
        Leaving needs a POST, so a link or redirect from another site can't take
        someone off their team
        """
        self._login()
        team = self._apply().team
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.user.application.refresh_from_db()
        self.assertEqual(self.user.application.team, team)

    def test_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.login(username=self.user.username, password=self.password)
        team = self._apply().team
        response = client.post(self.view)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.user.application.refresh_from_db()
        self.assertEqual(self.user.application.team, team)

    def test_cannot_leave_after_review(self):
        """Like the dashboard, teams are fixed once the application is reviewed"""
        self._login()
        team = self._apply().team
        self._review(status="Accepted")
        response = self.client.post(self.view)
        self.assertContains(
            response,
            "You cannot change teams after your application has been reviewed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
        self.user.application.refresh_from_db()
        self.assertEqual(self.user.application.team, team)


@unittest.skipIf(not settings.RSVP, "Not using RSVP")
class RSVPViewTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.view_accept = reverse("registration:rsvp", kwargs={"rsvp": "yes"})
        self.view_decline = reverse("registration:rsvp", kwargs={"rsvp": "no"})

    def test_bad_response_for_no_application(self):
        self._login()
        response = self.client.get(self.view_accept)
        self.assertContains(
            response,
            "You have not submitted an application.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def test_bad_response_for_not_reviewed(self):
        self._login()
        self._apply()
        response = self.client.get(self.view_accept)
        self.assertContains(
            response,
            "Your application has not yet been reviewed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def test_bad_response_for_not_accepted(self):
        self._login()
        self._apply()
        self._review(status="Waitlisted")
        response = self.client.get(self.view_accept)
        self.assertContains(
            response,
            "You cannot RSVP since your application has not yet been accepted.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def test_decline_no_profile_and_redirects(self):
        self._login()
        self._apply()
        self._review()

        response = self.client.get(self.view_decline)
        self.user.application.refresh_from_db()

        self.assertFalse(self.user.application.rsvp)
        self.assertFalse(hasattr(self.user, "profile"))
        self.assertRedirects(response, reverse("event:dashboard"))

    def test_accept_create_profile_and_redirects(self):
        self._login()
        self._apply()
        self._review()

        response = self.client.get(self.view_accept)
        self.user.application.refresh_from_db()

        self.assertTrue(self.user.application.rsvp)
        # TODO: decide whether to create profile when rsvp
        # self.assertTrue(hasattr(self.user, "profile"))
        self.assertRedirects(response, reverse("event:dashboard"))

    def test_redirects_to_dashboard_if_rsvp_deadline_passed(self):
        self._login()
        self._apply()
        self._review(
            decision_sent_date=datetime.now().replace(tzinfo=settings.TZ_INFO).date()
            - timedelta(days=settings.RSVP_DAYS + 1)
        )

        response = self.client.get(self.view_accept)
        self.user.application.refresh_from_db()

        self.assertIsNone(self.user.application.rsvp)
        self.assertRedirects(response, reverse("event:dashboard"))
