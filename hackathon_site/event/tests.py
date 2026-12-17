import re
from unittest.mock import patch
from datetime import datetime, timedelta, date

from django.core import mail
from django.contrib.auth.models import Group
from django.conf import settings
from django.db.models.query import QuerySet
from django.forms import CheckboxInput
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from event.forms import InterestForm
from event.models import (
    Profile,
    User,
    Team as EventTeam,
    InterestSubmission,
    UserActivity,
)
from hackathon_site.tests import SetupUserMixin
from hackathon_site.utils import strftime
from registration.forms import JoinTeamForm
from registration.models import Team as RegistrationTeam, Application

from event.serializers import (
    UserSerializer,
    GroupSerializer,
    ProfileSerializer,
    CurrentProfileSerializer,
    ProfileInUserSerializer,
    ProfileInTeamSerializer,
    UserInProfileSerializer,
    UserReviewStatusSerializer,
    ProfileCreateResponseSerializer,
)
from review.models import Review


class ProfileTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )

    def test_creates_profile_with_provided_team(self):
        team = EventTeam.objects.create()
        profile = Profile.objects.create(user=self.user, team=team)
        self.assertEqual(EventTeam.objects.count(), 1)
        self.assertEqual(profile.team, team)

    def test_creates_team_if_not_provided(self):
        profile = Profile.objects.create(user=self.user)
        self.assertEqual(EventTeam.objects.count(), 1)
        self.assertEqual(EventTeam.objects.first(), profile.team)


class ProfileSignalTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )
        self.team = EventTeam.objects.create()
        self.profile = Profile.objects.create(user=self.user, team=self.team)

    def test_remove_team_when_empty(self):
        self.profile.delete()
        self.assertEqual(EventTeam.objects.count(), 0)

    def test_cascade_on_delete_user(self):
        self.user.delete()
        self.assertEqual(EventTeam.objects.count(), 0)

    def test_keep_team_when_not_empty(self):
        second_user = User.objects.create(
            username="bar@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )
        second_profile = Profile.objects.create(user=second_user, team=self.team)
        self.profile.delete()
        self.assertEqual(EventTeam.objects.count(), 1)
        second_profile.delete()
        self.assertEqual(EventTeam.objects.count(), 0)


LOGIN_NAV_LINK = f'<a class="account-link" href="{reverse("event:login")}">Log in</a>'
APPLICATIONS_CLOSED_HERO = "Applications have closed."
# The interest form and the script that searches its school field
INTEREST_PANEL = 'id="updates"'
INTEREST_LINK = 'href="#updates"'
SCHOOL_LIST = "event/js/school-search.js"
INTEREST_SUCCESS_MESSAGE = "recorded your interest"
INTEREST_OPEN_MESSAGE = "Applications for MakeUofT 2027 are now open!"
INTEREST_CLOSED_MESSAGE = "Your interest registration was not saved because"

# A pinned application period, so assertions on rendered dates don't depend on the
# configured dates
OPEN_DATE = datetime(2026, 12, 16, 0, 0, 0, tzinfo=settings.TZ_INFO)
CLOSE_DATE = datetime(2027, 1, 21, 23, 59, 0, tzinfo=settings.TZ_INFO)


class IndexViewTestCase(SetupUserMixin, TestCase):
    """
    Tests for the landing page template.

    We test the landing page links before applications open (upcoming), while they
    are open, and after they close.
    """

    def setUp(self):
        super().setUp()
        self.view = reverse("event:index")

    def test_index_view(self):
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # The Apply button appears in the header and the hero
        self.assertContains(
            response,
            f'href="{reverse("registration:signup")}" class="colorBtn colorBtn--gold">Apply',
            count=2,
        )
        self.assertNotContains(response, "Register your interest")
        self.assertContains(response, "Apply")
        self.assertContains(response, reverse("registration:signup"))
        # Applications are open, so the interest form and its school list are gone
        self.assertNotContains(response, INTEREST_PANEL)
        self.assertNotContains(response, INTEREST_LINK)
        self.assertNotContains(response, SCHOOL_LIST)
        self.assertNotContains(response, APPLICATIONS_CLOSED_HERO)

    def test_logout_button_renders_when_logged_in(self):
        self._login()
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, "Log out")

    def test_links_to_application_when_not_applied_and_registration_open(self):
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Continue application")
        self.assertContains(response, reverse("registration:application"))

    @patch("event.views.is_registration_open")
    def test_links_to_dashboard_when_not_applied_and_registration_closed(
        self, mock_is_registration_open
    ):
        mock_is_registration_open.return_value = False
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Go to dashboard")
        self.assertContains(response, reverse("event:dashboard"))

    def test_links_to_dashboard_when_applied(self):
        self._login()
        self._apply()
        response = self.client.get(self.view)
        self.assertContains(response, "Go to dashboard")
        self.assertContains(response, reverse("event:dashboard"))

    @patch("event.views.is_registration_upcoming")
    @patch("event.views.is_registration_open")
    def test_no_apply_button_when_registration_closed(
        self, mock_is_registration_open, mock_is_registration_upcoming
    ):
        mock_is_registration_open.return_value = False
        mock_is_registration_upcoming.return_value = False
        response = self.client.get(self.view)
        self.assertNotContains(response, reverse("registration:signup"))
        self.assertNotContains(response, INTEREST_LINK)

    @patch("event.views.is_registration_upcoming")
    @patch("event.views.is_registration_open")
    def test_interest_form_renders(
        self, mock_is_registration_open, mock_is_registration_upcoming
    ):
        """The public MLH interest form and its checkboxes render on the page."""
        mock_is_registration_open.return_value = False
        mock_is_registration_upcoming.return_value = True
        response = self.client.get(self.view)
        self.assertContains(response, "Register your interest")
        self.assertContains(response, "MLH Code of Conduct")
        self.assertContains(response, 'name="conduct_agree"')
        self.assertContains(response, 'name="logistics_agree"')
        self.assertContains(response, 'name="email_agree"')
        self.assertContains(response, "data-school-search")

    @patch("event.views.is_registration_upcoming", return_value=False)
    @patch("event.views.is_registration_open", return_value=False)
    def test_home_after_registration(
        self, _mock_is_registration_open, _mock_is_registration_upcoming
    ):
        response = self.client.get(self.view)
        self.assertContains(response, "Applications have closed")
        self.assertNotContains(response, "Register your interest")
        self.assertContains(response, reverse("event:login"))

    @patch("event.views.is_registration_upcoming")
    @patch("event.views.is_registration_open")
    def test_interest_form_and_cta_before_registration_opens(
        self, mock_is_registration_open, mock_is_registration_upcoming
    ):
        mock_is_registration_open.return_value = False
        mock_is_registration_upcoming.return_value = True
        response = self.client.get(self.view)
        self.assertContains(response, INTEREST_PANEL)
        self.assertContains(response, INTEREST_LINK)
        # The MLH schools list is only offered with the interest form
        self.assertContains(response, SCHOOL_LIST)
        self.assertNotContains(response, reverse("registration:signup"))
        self.assertNotContains(response, APPLICATIONS_CLOSED_HERO)

    @patch("event.views.is_registration_upcoming")
    @patch("event.views.is_registration_open")
    def test_closed_message_and_no_interest_form_after_registration_closes(
        self, mock_is_registration_open, mock_is_registration_upcoming
    ):
        mock_is_registration_open.return_value = False
        mock_is_registration_upcoming.return_value = False
        response = self.client.get(self.view)
        self.assertContains(response, APPLICATIONS_CLOSED_HERO)
        self.assertNotContains(response, "Register your interest")
        self.assertNotContains(response, INTEREST_PANEL)
        self.assertNotContains(response, 'name="conduct_agree"')
        self.assertNotContains(response, SCHOOL_LIST)

    @patch("event.views.is_registration_upcoming")
    @patch("event.views.is_registration_open")
    def test_no_closed_message_for_logged_in_users(
        self, mock_is_registration_open, mock_is_registration_upcoming
    ):
        mock_is_registration_open.return_value = False
        mock_is_registration_upcoming.return_value = False
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Go to dashboard")
        self.assertNotContains(response, APPLICATIONS_CLOSED_HERO)

    @patch("event.views.is_registration_upcoming")
    @patch("event.views.is_registration_open")
    def test_logged_in_users_see_interest_form_before_registration_opens(
        self, mock_is_registration_open, mock_is_registration_upcoming
    ):
        mock_is_registration_open.return_value = False
        mock_is_registration_upcoming.return_value = True
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Go to dashboard")
        self.assertContains(response, INTEREST_PANEL)
        self.assertNotContains(response, APPLICATIONS_CLOSED_HERO)

    def test_login_link_for_anonymous_users_in_every_state(self):
        states = {
            "upcoming": (False, True),
            "open": (True, False),
            "closed": (False, False),
        }
        for state, (is_open, is_upcoming) in states.items():
            with self.subTest(state=state):
                with patch(
                    "event.views.is_registration_open", return_value=is_open
                ), patch(
                    "event.views.is_registration_upcoming", return_value=is_upcoming
                ):
                    response = self.client.get(self.view)
                # The same navigation serves desktop and the mobile menu
                self.assertContains(response, LOGIN_NAV_LINK, count=1)

    def test_no_login_link_when_logged_in(self):
        self._login()
        response = self.client.get(self.view)
        self.assertNotContains(response, LOGIN_NAV_LINK)
        self.assertContains(response, "Log out")

    def test_hardware_faq_shows_sign_out_window_from_settings(self):
        response = self.client.get(self.view)
        for value in [
            settings.HARDWARE_SIGN_OUT_START_DATE,
            settings.HARDWARE_SIGN_OUT_END_DATE,
        ]:
            self.assertContains(response, strftime(value, "%B %-d at %-I:%M %p"))
        self.assertNotContains(response, "first day of the hackathon")


class NavbarTestCase(TestCase):
    def test_mobile_menu_shows_login_link_on_pages_without_nav_links(self):
        # The activation failed page defines no nav_links of its own
        response = self.client.get(
            reverse("registration:activate", kwargs={"activation_key": "i-am-fake"})
        )
        self.assertContains(response, 'class="menu-toggle"', count=1)
        self.assertContains(response, LOGIN_NAV_LINK, count=1)

    def test_no_login_link_on_the_login_page(self):
        response = self.client.get(reverse("event:login"))
        self.assertNotContains(response, LOGIN_NAV_LINK)

    def test_no_google_analytics(self):
        """Universal Analytics stopped in 2023, and it saw activation links"""
        for view in ("event:index", "event:login"):
            with self.subTest(view=view):
                response = self.client.get(reverse(view))
                self.assertNotContains(response, "googletagmanager")
                self.assertNotContains(response, "gtag(")


class InterestSubmissionViewTestCase(TestCase):
    """Tests for the public MLH interest form on the landing page, which is only
    accepted before applications open."""

    def setUp(self):
        # Registration is upcoming unless a test says otherwise
        open_patcher = patch("event.views.is_registration_open", return_value=False)
        upcoming_patcher = patch(
            "event.views.is_registration_upcoming", return_value=True
        )
        self.mock_is_registration_open = open_patcher.start()
        self.mock_is_registration_upcoming = upcoming_patcher.start()
        self.addCleanup(open_patcher.stop)
        self.addCleanup(upcoming_patcher.stop)

        self.view = reverse("event:index")
        self.valid_data = {
            "first_name": "Foo",
            "last_name": "Bar",
            "email": "foo@bar.com",
            "age": 18,
            "phone_number": "+1 (123) 456-7890",
            "school": "University of Toronto",
            "study_level": "graduate",
            "country": "Canada",
            "conduct_agree": "on",
            "logistics_agree": "on",
            "email_agree": "on",
        }

    def test_valid_submission_creates_record_and_redirects(self):
        response = self.client.post(self.view, data=self.valid_data)
        self.assertRedirects(response, self.view)
        self.assertEqual(InterestSubmission.objects.count(), 1)
        submission = InterestSubmission.objects.first()
        self.assertEqual(submission.email, "foo@bar.com")
        # phone number is stripped down to digits on save
        self.assertEqual(submission.phone_number, "11234567890")
        # A ticked box posts "on"; it used to be saved as NULL
        self.assertIs(submission.email_agree, True)
        self.assertIs(submission.conduct_agree, True)
        self.assertIs(submission.logistics_agree, True)

    def test_missing_required_checkboxes_is_invalid(self):
        data = {**self.valid_data}
        del data["conduct_agree"]
        del data["logistics_agree"]
        response = self.client.post(self.view, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(InterestSubmission.objects.count(), 0)

    def test_email_agree_is_optional(self):
        data = {**self.valid_data}
        del data["email_agree"]
        response = self.client.post(self.view, data=data)
        self.assertRedirects(response, self.view)
        self.assertEqual(InterestSubmission.objects.count(), 1)
        self.assertIs(InterestSubmission.objects.first().email_agree, False)

    def test_email_agree_is_a_checkbox(self):
        field = InterestForm().fields["email_agree"]
        self.assertIsInstance(field.widget, CheckboxInput)
        self.assertFalse(field.required)
        self.assertIn("MLH and DEV", field.help_text)

    def test_keeps_checkboxes_ticked_after_validation_error(self):
        response = self.client.post(self.view, data={**self.valid_data, "age": ""})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        content = response.content.decode()
        for name in ("conduct_agree", "logistics_agree", "email_agree"):
            tag = re.search(rf'<input[^>]*name="{name}"[^>]*>', content).group(0)
            self.assertIn('checked="checked"', tag)
            # The required boxes are also required in the browser
            if name == "email_agree":
                self.assertNotIn("required", tag)
            else:
                self.assertIn("required", tag)

    def test_missing_required_field_is_invalid(self):
        data = {**self.valid_data}
        del data["school"]
        response = self.client.post(self.view, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(InterestSubmission.objects.count(), 0)

    def test_keeps_school_after_validation_error(self):
        data = {**self.valid_data, "school": "Queen's A&M \\", "age": ""}
        response = self.client.post(self.view, data=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Rendered as the text input's value. The browser decodes the attribute, so
        # "Queen's" isn't saved as "Queen&#39;s" on resubmit.
        school = re.search(r'<input[^>]*name="school"[^>]*>', response.content.decode())
        self.assertIsNotNone(school)
        self.assertIn('value="Queen&#39;s A&amp;M \\"', school.group(0))
        self.assertIn("data-school-search", school.group(0))
        # Escaped once, not twice
        self.assertNotIn("&amp;#39;", school.group(0))

    def test_phone_number_matches_application_rules(self):
        """The interest form accepts the same phone numbers as the application"""
        self.assertIs(
            InterestSubmission._meta.get_field("phone_number").validators[0],
            Application._meta.get_field("phone_number").validators[0],
        )
        for number in ["(416) 555-1234", "416.555.1234", "+1 (416) 555-1234"]:
            with self.subTest(number=number):
                form = InterestForm(data={**self.valid_data, "phone_number": number})
                self.assertTrue(form.is_valid(), msg=form.errors)

        for number in ["1-------------------", "12345678"]:
            with self.subTest(number=number):
                form = InterestForm(data={**self.valid_data, "phone_number": number})
                self.assertFalse(form.is_valid())
                self.assertIn(
                    "Enter a valid phone number.", form.errors["phone_number"]
                )

    def test_names_follow_sign_up_rules(self):
        form = InterestForm(
            data={
                **self.valid_data,
                "first_name": " José María ",
                "last_name": "O’Brien-Smith",
            }
        )
        self.assertTrue(form.is_valid(), msg=form.errors)
        self.assertEqual(form.cleaned_data["first_name"], "José María")

        # These would also run as formulas in a spreadsheet export
        for name in ('=HYPERLINK("http://a.ca")', "+1", "@cmd", "Bob1"):
            with self.subTest(name=name):
                form = InterestForm(
                    data={**self.valid_data, "first_name": name, "last_name": name}
                )
                self.assertFalse(form.is_valid())
                for field in ("first_name", "last_name"):
                    self.assertIn("Please enter a valid name", form.errors[field][0])

    def test_invalid_name_is_not_saved(self):
        data = {**self.valid_data, "first_name": "=1+2"}
        response = self.client.post(self.view, data=data)
        self.assertContains(response, "Please enter a valid name")
        self.assertEqual(InterestSubmission.objects.count(), 0)

    def test_age_choices_do_not_overlap(self):
        choices = dict(InterestForm().fields["age"].choices)
        self.assertEqual(choices[22], "22")
        self.assertEqual(choices[23], "23+")
        self.assertNotIn("22+", choices.values())

    def test_success_message_shown_once_in_open_interest_form(self):
        response = self.client.post(self.view, data=self.valid_data, follow=True)
        self.assertRedirects(response, self.view)
        # In the interest panel, which opens to show it, and not again in the banner
        self.assertContains(response, INTEREST_SUCCESS_MESSAGE, count=1)
        self.assertContains(response, f"{INTEREST_PANEL} open data-feedback")

        response = self.client.get(self.view)
        self.assertNotContains(response, INTEREST_SUCCESS_MESSAGE)
        self.assertNotContains(response, "data-feedback")

    def test_one_submission_per_email(self):
        self.client.post(
            self.view, data={**self.valid_data, "email": "Dup@Example.com"}
        )
        response = self.client.post(
            self.view,
            data={**self.valid_data, "email": "dup@example.com", "first_name": "New"},
            follow=True,
        )
        # The repeat looks the same as a first submission
        self.assertRedirects(response, self.view)
        self.assertContains(response, INTEREST_SUCCESS_MESSAGE)

        submission = InterestSubmission.objects.get()
        self.assertEqual(submission.email, "dup@example.com")
        # The first submission is kept unchanged
        self.assertEqual(submission.first_name, "Foo")

    def test_submission_with_existing_duplicates(self):
        """Duplicates saved before submissions were deduplicated don't cause errors"""
        for email in ["Dup@Example.com", "dup@example.com"]:
            InterestSubmission.objects.create(
                **{
                    **self.valid_data,
                    "email": email,
                    "conduct_agree": True,
                    "logistics_agree": True,
                    "email_agree": True,
                }
            )
        response = self.client.post(
            self.view, data={**self.valid_data, "email": "DUP@example.com"}
        )
        self.assertRedirects(response, self.view)
        self.assertEqual(InterestSubmission.objects.count(), 2)

    def test_email_is_lowercased(self):
        self.client.post(self.view, data={**self.valid_data, "email": "Foo@Bar.COM"})
        self.assertEqual(InterestSubmission.objects.get().email, "foo@bar.com")

    def test_not_saved_once_registration_opens(self):
        self.mock_is_registration_open.return_value = True
        self.mock_is_registration_upcoming.return_value = False
        response = self.client.post(self.view, data=self.valid_data, follow=True)
        self.assertRedirects(response, reverse("registration:signup"))
        self.assertEqual(InterestSubmission.objects.count(), 0)
        # Shown on the sign up page, and only once
        self.assertContains(response, INTEREST_OPEN_MESSAGE, count=1)
        response = self.client.get(reverse("registration:signup"))
        self.assertNotContains(response, INTEREST_OPEN_MESSAGE)

    def test_not_saved_once_registration_opens_when_logged_in(self):
        User.objects.create_user(username="foo@bar.com", password="foobar123")
        self.client.login(username="foo@bar.com", password="foobar123")
        self.mock_is_registration_open.return_value = True
        self.mock_is_registration_upcoming.return_value = False
        response = self.client.post(self.view, data=self.valid_data, follow=True)
        # The sign up page would send them on to the dashboard, which shows no
        # messages
        self.assertRedirects(response, self.view)
        self.assertEqual(InterestSubmission.objects.count(), 0)
        self.assertContains(response, INTEREST_OPEN_MESSAGE, count=1)
        self.assertContains(response, "Continue application")

    def test_not_saved_after_registration_closes(self):
        self.mock_is_registration_upcoming.return_value = False
        response = self.client.post(self.view, data=self.valid_data, follow=True)
        self.assertRedirects(response, self.view)
        self.assertEqual(InterestSubmission.objects.count(), 0)
        self.assertContains(response, INTEREST_CLOSED_MESSAGE, count=1)
        self.assertContains(response, APPLICATIONS_CLOSED_HERO)
        self.assertNotContains(response, INTEREST_PANEL)

        # The message is shown only once
        response = self.client.get(self.view)
        self.assertNotContains(response, INTEREST_CLOSED_MESSAGE)

    def test_invalid_submission_redirects_when_not_upcoming(self):
        self.mock_is_registration_upcoming.return_value = False
        for is_open, redirect_url in [
            (True, reverse("registration:signup")),
            (False, self.view),
        ]:
            with self.subTest(is_open=is_open):
                self.mock_is_registration_open.return_value = is_open
                response = self.client.post(self.view, data={})
                self.assertRedirects(
                    response, redirect_url, fetch_redirect_response=False
                )
                self.assertEqual(InterestSubmission.objects.count(), 0)


@override_settings(REGISTRATION_OPEN_DATE=OPEN_DATE, REGISTRATION_CLOSE_DATE=CLOSE_DATE)
class LandingApplicationInfoTestCase(TestCase):
    """
    The "Who can apply?" FAQ answer shows the minimum age, and "When can I apply?"
    shows the application period for the current state, both rendered from settings.
    """

    WHO = (
        "MakeUofT welcomes post-secondary students of all experience levels. "
        f"You must be at least {settings.MINIMUM_AGE} to participate."
    )
    UPCOMING = (
        "Applications open on December 16, 2026 and close on January 21, 2027 at "
        "11:59 PM ET."
    )
    OPEN = "Applications are open until January 21, 2027 at 11:59 PM ET."
    NOT_ANNOUNCED = "Applications will open soon."
    CLOSED = "Applications for MakeUofT 2027 have closed."
    SIGN_UP = "Sign up for updates and we’ll email you when applications open."
    APPLY_EARLY = "We review applications on a rolling basis, so apply early."
    HEAR_BACK = "Decisions go out by email on a rolling basis."

    def setUp(self):
        self.view = reverse("event:index")

    def get(self, is_open, is_upcoming):
        with patch("event.views.is_registration_open", return_value=is_open), patch(
            "event.views.is_registration_upcoming", return_value=is_upcoming
        ):
            return self.client.get(self.view)

    def faq_answer(self, response, question):
        """The text of a FAQ answer, with tags removed and whitespace collapsed"""
        match = re.search(
            "<summary>"
            + re.escape(question)
            + r'.*?</summary>\s*<div class="faq-answer">(.*?)</div>',
            response.content.decode(),
            re.S,
        )
        self.assertIsNotNone(match)
        return " ".join(re.sub(r"<[^>]+>", "", match.group(1)).split())

    def when(self, response):
        return self.faq_answer(response, "When can I apply?")

    def test_applications_upcoming(self):
        response = self.get(is_open=False, is_upcoming=True)
        self.assertEqual(
            self.when(response), f"{self.UPCOMING} {self.SIGN_UP} {self.APPLY_EARLY}"
        )
        self.assertEqual(self.faq_answer(response, "Who can apply?"), self.WHO)
        self.assertContains(response, self.HEAR_BACK)

    def test_applications_open(self):
        response = self.get(is_open=True, is_upcoming=False)
        self.assertEqual(self.when(response), f"{self.OPEN} {self.APPLY_EARLY}")
        self.assertEqual(self.faq_answer(response, "Who can apply?"), self.WHO)
        self.assertContains(response, self.HEAR_BACK)
        self.assertNotContains(response, "later this year")

    @override_settings(REGISTRATION_OPEN_DATE=None)
    def test_opening_date_not_announced(self):
        response = self.get(is_open=False, is_upcoming=True)
        self.assertEqual(
            self.when(response),
            f"{self.NOT_ANNOUNCED} {self.SIGN_UP} {self.APPLY_EARLY}",
        )
        self.assertContains(response, self.HEAR_BACK)

    def test_applications_closed(self):
        response = self.get(is_open=False, is_upcoming=False)
        self.assertEqual(self.when(response), self.CLOSED)
        self.assertEqual(self.faq_answer(response, "Who can apply?"), self.WHO)
        # Decisions are still sent on a rolling basis, but "apply early" makes no
        # sense once applications have closed
        self.assertContains(response, self.HEAR_BACK)
        self.assertNotContains(response, "apply early")

    @override_settings(MINIMUM_AGE=18)
    def test_minimum_age_from_settings(self):
        response = self.get(is_open=True, is_upcoming=False)
        self.assertIn(
            "You must be at least 18 to participate.",
            self.faq_answer(response, "Who can apply?"),
        )

    @override_settings(IN_TESTING=False)
    @patch("hackathon_site.utils.datetime")
    def test_answer_follows_the_clock(self, mock_datetime):
        """
        With the real registration state helpers, the answer changes at the exact
        Toronto wall-clock times of the application period
        """
        for now, expected in [
            (datetime(2026, 12, 15, 23, 59, 59), self.UPCOMING),
            (datetime(2026, 12, 16, 0, 0, 0), self.OPEN),
            (datetime(2027, 1, 21, 23, 58, 59), self.OPEN),
            (datetime(2027, 1, 21, 23, 59, 0), self.CLOSED),
        ]:
            with self.subTest(now=now):
                mock_datetime.now.return_value = now
                response = self.client.get(self.view)
                answer = self.when(response)
                self.assertIn(expected, answer)
                self.assertContains(response, self.HEAR_BACK)
                for other in {self.UPCOMING, self.OPEN, self.CLOSED} - {expected}:
                    self.assertNotIn(other, answer)


class LandingContentTestCase(TestCase):
    """Landing page content for MakeUofT 2027"""

    def setUp(self):
        self.view = reverse("event:index")

    def test_last_years_schedule_is_shown_for_now(self):
        # Last year's times, labelled as such, until the 2027 schedule is set
        response = self.client.get(self.view)
        self.assertContains(response, "<h2>Weekend schedule</h2>")
        self.assertContains(
            response,
            "For now, the times below are from last year’s schedule. We’ll confirm "
            "the 2027 schedule closer to the event.",
        )
        content = response.content.decode()
        for day, first, last in [
            ("Saturday", "Participant registration", "Hardware room closes for the"),
            ("Sunday", "Hardware room opens", "Closing ceremony"),
        ]:
            with self.subTest(day=day):
                section = re.search(
                    rf'<h3 id="schedule-{day.lower()}">.*?</ol>', content, re.S
                ).group()
                self.assertEqual(section.count("<li>"), 7)
                self.assertIn(first, section)
                self.assertIn(last, section)
        self.assertNotContains(response, "Schedule (2026)")
        # The "Full schedule" button linked to the 2026 participant package
        self.assertNotContains(response, "Full schedule")
        self.assertNotContains(response, "1Ui_ymFZ0fvkTWReaLKW9xdoBdV8rvJ56uL9ls9XOkmk")

    def test_no_placeholder_themes_or_venue(self):
        response = self.client.get(self.view)
        self.assertContains(response, "The makeathon is fully in person")
        self.assertNotContains(response, "TBD")

    def test_faq_team_size_matches_team_settings(self):
        words = {2: "two", 3: "three", 4: "four", 5: "five"}
        team_size = f"{words[settings.MIN_MEMBERS]} to {words[settings.MAX_MEMBERS]}"
        response = self.client.get(self.view)
        self.assertContains(response, f"Teams have {team_size} members, including you.")
        self.assertContains(
            response, f"You’ll need a team of {team_size} to order hardware."
        )
        # Last year's team size must not come back
        self.assertNotContains(response, "two to four")
        self.assertNotContains(response, "2 to 4")

    def test_no_stray_character_after_carousel(self):
        response = self.client.get(self.view)
        self.assertNotContains(response, "\u00e5")

    def test_ieee_link_uses_host_with_valid_certificate(self):
        # The certificate only covers ieee.utoronto.ca, not www.ieee.utoronto.ca
        response = self.client.get(self.view)
        self.assertContains(response, '<a href="https://ieee.utoronto.ca">', count=1)
        self.assertNotContains(response, "www.ieee.utoronto.ca")

    @override_settings(
        REGISTRATION_OPEN_DATE=OPEN_DATE,
        REGISTRATION_CLOSE_DATE=CLOSE_DATE,
        EVENT_START_DATE=datetime(2027, 2, 13, 8, 0, 0, tzinfo=settings.TZ_INFO),
    )
    def test_countdown_dates_use_toronto_offset(self):
        """
        The countdown gets ISO 8601 dates with the real Toronto offset (not pytz's
        LMT -05:18), so it counts down to the same instant in every browser timezone
        """
        response = self.client.get(self.view)
        self.assertContains(response, 'data-open="2026-12-16T00:00:00-05:00"')
        self.assertContains(response, 'data-close="2027-01-21T23:59:00-05:00"')
        self.assertContains(response, 'data-start="2027-02-13T08:00:00-05:00"')
        self.assertContains(response, 'data-start-title="Countdown to February 13"')

    @override_settings(
        REGISTRATION_OPEN_DATE=OPEN_DATE,
        REGISTRATION_CLOSE_DATE=CLOSE_DATE,
        EVENT_START_DATE=datetime(2027, 2, 13, 8, 0, 0, tzinfo=settings.TZ_INFO),
    )
    def test_countdown_caption_names_the_date_counted_down_to(self):
        """
        While applications are open, the countdown runs to the deadline, so the
        caption under it gives the deadline rather than the event dates
        """
        deadline = "Apply by January 21, 2027 at 11:59 PM ET"
        event = "Saturday, February 13 – Sunday, February 14"
        cases = [
            (True, False, deadline),
            (False, True, "Applications open December 16, 2026"),
            (False, False, event),
        ]
        for is_open, is_upcoming, caption in cases:
            with self.subTest(open=is_open, upcoming=is_upcoming), patch(
                "event.views.is_registration_open", return_value=is_open
            ), patch("event.views.is_registration_upcoming", return_value=is_upcoming):
                response = self.client.get(self.view)
                self.assertContains(response, f"<p>{caption}</p>", html=True)
                # Each milestone's caption, for when the countdown moves on
                self.assertContains(response, f'data-close-caption="{deadline}"')
                self.assertContains(
                    response,
                    'data-open-caption="Applications open December 16, 2026"',
                )
                self.assertContains(response, f'data-start-caption="{event}"')

    @override_settings(REGISTRATION_OPEN_DATE=None)
    def test_no_application_countdown_until_opening_date_is_announced(self):
        response = self.client.get(self.view)
        self.assertNotContains(response, "data-open=")
        self.assertNotContains(response, "data-close=")
        # The event itself can still be counted down to
        self.assertContains(response, "data-start=")


class DashboardTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.view = reverse("event:dashboard")

    def test_redirects_to_login(self):
        """
        Redirects to the login page when not logged in
        """
        response = self.client.get(self.view)
        self.assertRedirects(response, f"{reverse('event:login')}?next={self.view}")

    def test_renders_when_logged_in(self):
        """
        Renders the dashboard when logged in

        Once the dashboard is fully implemented, this test should
        be complemented with a whole suite of tests depending on
        the user's progress through the application, etc.
        """
        self._login()
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, "Dashboard")

    def test_dashboard_when_not_applied(self):
        """
        Test the dashboard when the user has not applied

        It should:
        - Link to the application page
        - Have a note about applying before forming a team
        """
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Complete your application")
        self.assertContains(response, "Application Incomplete")
        self.assertContains(response, reverse("registration:application"))
        if settings.TEAMS:
            self.assertContains(
                response,
                "You must complete your application before you can form a team",
            )

    def test_dashboard_when_applied(self):
        """
        Test the dashboard after the user has applied
        """
        self._login()
        self._apply()
        response = self.client.get(self.view)
        self.assertNotContains(response, reverse("registration:application"))
        if settings.TEAMS:
            self.assertNotContains(
                response,
                "You must complete your application before you can form a team",
            )
        self.assertContains(response, "Application Complete")

        if settings.TEAMS:
            # Leave team link appears
            self.assertContains(response, "Leave team")
            self.assertContains(response, reverse("registration:leave-team"))

            # Team code appears
            self.assertContains(response, self.user.application.team.team_code)

            # Join team form appears
            self.assertContains(response, "Join a different team")

    def test_dashboard_when_application_reviewed_but_decision_not_sent(self):
        """
        Test the dashboard after the user's application has been reviewed but a decision
        has not been sent to the user yet. The user's dashboard should display the same
        as when they have just completed their application
        """
        self._login()
        self._apply()
        self._review(decision_sent_date=None)

        response = self.client.get(self.view)
        self.assertNotContains(response, reverse("registration:application"))
        if settings.TEAMS:
            self.assertNotContains(
                response,
                "You must complete your application before you can form a team",
            )
        self.assertContains(response, "Application Complete")

        if settings.TEAMS:
            # Can't join teams anymore because reviewed
            self.assertNotContains(response, "Join a different team")

    def test_dashboard_when_accepted_waiting_for_rsvp(self):
        """
        Test the dashboard when the user has been accepted and the IEEE team is waiting
        for their RSVP.
        """
        if settings.RSVP:
            self._login()
            self._apply()
            self._review()
            response = self.client.get(self.view)

            self.assertContains(response, "Accepted, awaiting RSVP")
            self.assertContains(
                response, f"You've been accepted into {settings.HACKATHON_NAME}!"
            )

            # Buttons for RSVP appear
            self.assertContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

            if settings.TEAMS:
                # Can't join teams anymore because reviewed
                self.assertNotContains(response, "Join a different team")
        else:
            pass

    def test_dashboard_when_waitlisted(self):
        """
        Test the dashboard when user has been waitlisted
        """
        self._login()
        self._apply()
        self._review(status="Waitlisted")
        response = self.client.get(self.view)

        self.assertContains(response, "Waitlisted")
        self.assertContains(
            response, f"You've been waitlisted for {settings.HACKATHON_NAME}"
        )
        # Buttons for RSVP don't appear
        if settings.RSVP:
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

        if settings.TEAMS:
            # Can't join teams anymore because reviewed
            self.assertNotContains(response, "Join a different team")

    def test_dashboard_when_rejected(self):
        """
        Test the dashboard when user has been rejected
        """
        self._login()
        self._apply()
        self._review(status="Rejected")
        response = self.client.get(self.view)

        self.assertContains(response, "Rejected")
        self.assertContains(
            response, f"You've been rejected from {settings.HACKATHON_NAME}"
        )

        # Buttons for RSVP don't appear
        if settings.RSVP:
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

        if settings.TEAMS:
            # Can't join teams anymore because reviewed
            self.assertNotContains(response, "Join a different team")

    def test_dashboard_rsvp_offer_accepted_and_before_rsvp_deadline(self):
        """
        Test the dashboard when user has RSVPed yes and they are still within the RSVP deadline
        """
        if settings.RSVP:
            self._login()
            self._apply()
            self._review()
            self.user.application.rsvp = True
            self.user.application.save()
            self.user.application.refresh_from_db()

            response = self.client.get(self.view)

            self.assertContains(response, "Will Attend (Accepted)")
            self.assertContains(response, f"See you at {settings.HACKATHON_NAME}!")
            self.assertContains(response, f"{settings.CHAT_ROOM[0]}")
            self.assertContains(response, f"{settings.CHAT_ROOM[1]}")

            # Button to decline still appears and button to accept is gone
            self.assertContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )

            if settings.TEAMS:
                # Can't join teams anymore because reviewed
                self.assertNotContains(response, "Join a different team")
        else:
            pass

    def test_dashboard_rsvp_offer_declined_and_before_rsvp_deadline(self):
        """
        Test the dashboard when user has RSVPed no and they are still within the RSVP deadline
        """
        if settings.RSVP:
            self._login()
            self._apply()
            self._review()
            self.user.application.rsvp = False
            self.user.application.save()
            self.user.application.refresh_from_db()

            response = self.client.get(self.view)

            self.assertContains(response, "Cannot Attend (Declined)")
            self.assertContains(
                response, f"Hope to see you next year at {settings.HACKATHON_NAME}"
            )

            # Button to accept still appears and button to decline is gone
            self.assertContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

            if settings.TEAMS:
                # Can't join teams anymore because reviewed
                self.assertNotContains(response, "Join a different team")
        else:
            pass

    def test_dashboard_rsvp_offer_accepted_and_rsvp_deadline_passed(self):
        """
        Test the dashboard when user has RSVPed yes and the RSVP deadline has passed
        """
        if settings.RSVP:
            self._login()
            self._apply()
            decision_sent_date = datetime.now().replace(
                tzinfo=settings.TZ_INFO
            ) - timedelta(days=settings.RSVP_DAYS + 1)

            self._review(decision_sent_date=decision_sent_date)
            self.user.application.rsvp = True
            self.user.application.save()
            self.user.application.refresh_from_db()

            response = self.client.get(self.view)

            self.assertContains(
                response,
                f"Thanks for confirming your position at {settings.HACKATHON_NAME}! We look forward to seeing you there.",
            )
            self.assertContains(
                response, "Note that you cannot change your RSVP at this time."
            )
            self.assertContains(response, "The RSVP deadline has passed.")

            # Buttons for RSVP don't appear anymore because rsvp deadline passed
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

            if settings.TEAMS:
                # Can't join teams anymore because reviewed
                self.assertNotContains(response, "Join a different team")
        else:
            pass

    def test_dashboard_rsvp_offer_declined_and_rsvp_deadline_passed(self):
        """
        Test the dashboard when user has RSVPed no and the RSVP deadline has passed
        """
        if settings.RSVP:
            self._login()
            self._apply()
            decision_sent_date = datetime.now().replace(
                tzinfo=settings.TZ_INFO
            ) - timedelta(days=settings.RSVP_DAYS + 1)

            self._review(decision_sent_date=decision_sent_date)
            self.user.application.rsvp = False
            self.user.application.save()
            self.user.application.refresh_from_db()

            response = self.client.get(self.view)

            self.assertContains(
                response,
                f"We regret to see that you will not be joining us this year at {settings.HACKATHON_NAME}.",
            )
            self.assertContains(
                response, "Unfortunately you cannot change your RSVP at this time."
            )
            self.assertContains(response, "The RSVP deadline has passed.")

            # Buttons for RSVP don't appear anymore because rsvp deadline passed
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

            if settings.TEAMS:
                # Can't join teams anymore because reviewed
                self.assertNotContains(response, "Join a different team")
        else:
            pass

    def test_dashboard_no_rsvp_and_rsvp_deadline_passed(self):
        """
        Test the dashboard when user has not given an RSVP and the RSVP deadline has passed
        """
        if settings.RSVP:
            self._login()
            self._apply()
            decision_sent_date = datetime.now().replace(
                tzinfo=settings.TZ_INFO
            ) - timedelta(days=settings.RSVP_DAYS + 1)

            self._review(decision_sent_date=decision_sent_date)

            response = self.client.get(self.view)

            self.assertContains(response, "It appears you haven't RSVPed.")
            self.assertContains(
                response,
                "Unfortunately the RSVP deadline has passed and you cannot change your RSVP at this time.",
            )

            # Buttons for RSVP don't appear anymore because rsvp deadline passed
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "yes"})
            )
            self.assertNotContains(
                response, reverse("registration:rsvp", kwargs={"rsvp": "no"})
            )

            if settings.TEAMS:
                # Can't join teams anymore because reviewed
                self.assertNotContains(response, "Join a different team")
        else:
            pass

    @patch("event.views.is_registration_upcoming", return_value=False)
    @patch("event.views.is_registration_open")
    def test_when_not_applied_and_applications_closed(
        self, mock_is_registration_open, _mock_is_registration_upcoming
    ):
        mock_is_registration_open.return_value = False
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Applications have closed")
        self.assertNotContains(response, "Complete your application")
        if settings.TEAMS:
            self.assertNotContains(response, "Apply as a team")

    @override_settings(
        REGISTRATION_OPEN_DATE=OPEN_DATE, REGISTRATION_CLOSE_DATE=CLOSE_DATE
    )
    @patch("event.views.is_registration_upcoming", return_value=True)
    @patch("event.views.is_registration_open", return_value=False)
    def test_when_not_applied_and_applications_upcoming(
        self, _mock_is_registration_open, _mock_is_registration_upcoming
    ):
        self._login()
        response = self.client.get(self.view)
        self.assertContains(
            response, '<h2 class="formH2">Applications open on December 16, 2026</h2>'
        )
        self.assertContains(
            response, "The deadline to apply is January 21, 2027 at 11:59 PM ET."
        )
        self.assertContains(response, reverse("event:index") + "#updates")
        self.assertNotContains(response, "Applications have closed")
        self.assertNotContains(response, "Complete your application")
        self.assertNotContains(response, reverse("registration:application"))
        if settings.TEAMS:
            self.assertNotContains(response, "Apply as a team")

    @override_settings(REGISTRATION_OPEN_DATE=None)
    @patch("event.views.is_registration_upcoming", return_value=True)
    @patch("event.views.is_registration_open", return_value=False)
    def test_when_not_applied_and_opening_date_not_announced(
        self, _mock_is_registration_open, _mock_is_registration_upcoming
    ):
        self._login()
        response = self.client.get(self.view)
        self.assertContains(response, "Applications have not opened yet")
        self.assertContains(response, "will open soon")
        # The interest form on the landing page is the way to hear when they open
        self.assertContains(response, reverse("event:index") + "#updates")
        self.assertNotContains(response, "Applications open on")
        self.assertNotContains(response, "Applications have closed")
        self.assertNotContains(response, "Complete your application")

    @override_settings(
        IN_TESTING=False,
        REGISTRATION_OPEN_DATE=OPEN_DATE,
        REGISTRATION_CLOSE_DATE=CLOSE_DATE,
    )
    @patch("hackathon_site.utils.datetime")
    def test_when_not_applied_follows_the_clock(self, mock_datetime):
        """
        With the real registration state helpers, a user without an application
        sees the opening date until the exact Toronto wall-clock opening time, and
        "closed" only from the closing time
        """
        self._login()
        for now, expected, absent in [
            (
                datetime(2026, 12, 15, 23, 59, 59),
                "Applications open on December 16, 2026",
                ["Complete your application", "Applications have closed"],
            ),
            (
                datetime(2026, 12, 16, 0, 0, 0),
                "Complete your application",
                ["Applications open on", "Applications have closed"],
            ),
            (
                datetime(2027, 1, 21, 23, 58, 59),
                "Complete your application",
                ["Applications open on", "Applications have closed"],
            ),
            (
                datetime(2027, 1, 21, 23, 59, 0),
                "Applications have closed",
                ["Applications open on", "Complete your application"],
            ),
        ]:
            with self.subTest(now=now):
                mock_datetime.now.return_value = now
                response = self.client.get(self.view)
                self.assertContains(response, expected)
                for text in absent:
                    self.assertNotContains(response, text)

    @patch("event.views.is_registration_open")
    def test_shows_submitted_application_after_applications_closed(
        self, mock_is_registration_open
    ):
        mock_is_registration_open.return_value = False
        self._login()
        self._apply()
        response = self.client.get(self.view)
        self.assertContains(response, "Your application has been submitted!")
        if settings.TEAMS:
            self.assertNotContains(response, "Spots remaining on your team")

    def test_join_team(self):
        """
        Once the user has applied and before they have been reviewed, they can join
        a different team
        """
        if settings.TEAMS:
            self._login()
            self._apply()

            new_team = RegistrationTeam.objects.create()
            data = {"team_code": new_team.team_code}
            response = self.client.post(self.view, data=data)
            self.assertRedirects(response, self.view)
            redirected_response = self.client.get(response.url)
            self.assertContains(redirected_response, new_team.team_code)
        else:
            pass

    def test_join_team_shows_errors(self):
        if settings.TEAMS:
            self._login()
            self._apply()

            # This team code is longer than the max allowed, so no chance that team
            # happens to be created already
            data = {"team_code": "123456"}
            response = self.client.post(self.view, data=data)
            self.assertContains(response, "Team 123456 does not exist.")
        else:
            pass

    def test_join_team_ignores_case_and_spaces(self):
        if settings.TEAMS:
            self._login()
            self._apply()
            team = RegistrationTeam.objects.create(team_code="A7C51")

            response = self.client.post(self.view, data={"team_code": " a7c 51 "})

            self.assertRedirects(response, self.view)
            self.user.application.refresh_from_db()
            self.assertEqual(self.user.application.team, team)
        else:
            pass

    def test_leave_team_is_a_post_form(self):
        if settings.TEAMS:
            self._login()
            self._apply()
            response = self.client.get(self.view)
            content = response.content.decode()
            form = re.search(
                r'<form\s+method="post"\s+action="'
                + re.escape(reverse("registration:leave-team"))
                + r'"[^>]*>(.*?)</form>',
                content,
                re.S,
            )
            self.assertIsNotNone(form)
            self.assertIn('name="csrfmiddlewaretoken"', form.group(1))
            self.assertIn("Leave team", form.group(1))
            self.assertNotIn(f'href="{reverse("registration:leave-team")}"', content)
        else:
            pass

    def _assert_post_redirects_without_changes(self):
        teams = {a.pk: a.team_id for a in Application.objects.all()}
        new_team = RegistrationTeam.objects.create()
        response = self.client.post(self.view, data={"team_code": new_team.team_code})
        self.assertRedirects(response, self.view)
        self.assertEqual({a.pk: a.team_id for a in Application.objects.all()}, teams)

    def test_post_without_application_redirects(self):
        """The dashboard has no form to submit; this used to be a 500 error"""
        self._login()
        self._assert_post_redirects_without_changes()

    @patch("event.views.is_registration_open")
    def test_post_after_registration_closed_redirects(self, mock_is_registration_open):
        """e.g. a join form left open in another tab until after the deadline"""
        self._login()
        self._apply()
        mock_is_registration_open.return_value = False
        self._assert_post_redirects_without_changes()

    def test_post_after_review_redirects(self):
        self._login()
        self._apply()
        self._review()
        self._assert_post_redirects_without_changes()

    def test_staff_post_redirects(self):
        self.user.is_staff = True
        self.user.save()
        self._login()
        self._assert_post_redirects_without_changes()

    def test_renders_all_team_members(self):
        if settings.TEAMS:
            self._login()
            self._apply()

            user2 = User.objects.create(
                username="bob@ross.com",
                first_name="Bob",
                last_name="Ross",
                password="abcdef123",
            )
            team = self.user.application.team
            self._apply_as_user(user2, team)

            response = self.client.get(self.view)

            for member in User.objects.filter(application__team_id=team.id):
                self.assertContains(response, f"{member.first_name} {member.last_name}")

            self.assertContains(response, "Team members (2/4)")
        else:
            pass

    def test_removes_message_to_share_team_code_if_full(self):
        if settings.TEAMS:
            self._login()
            self._make_full_registration_team()

            response = self.client.get(self.view)
            self.assertContains(response, "Team members (4/4)")
            self.assertNotContains(
                response,
                "Share your team code with your teammates, or join their team instead.",
            )
        else:
            pass

    def test_team_section_shows_team_size_requirement(self):
        """
        Teams competing must have 3 to 4 members, but individuals can still apply
        on their own
        """
        if settings.TEAMS:
            self._login()
            self._apply()

            response = self.client.get(self.view)
            words = {2: "two", 3: "three", 4: "four", 5: "five"}
            self.assertContains(
                response,
                f"Teams competing at {settings.HACKATHON_NAME} must have "
                f"{words[settings.MIN_MEMBERS]} to {words[settings.MAX_MEMBERS]} "
                "members",
            )
            self.assertContains(response, "You can apply on your own")
            self.assertNotContains(response, "up to 4 people")
            self.assertNotContains(response, "two to four")
        else:
            pass

    def _make_applicant(self, email, team=None):
        user = User.objects.create_user(
            username=email, email=email, password="foobar123", first_name=email
        )
        self._apply_as_user(user, team)
        return user

    def _join_while(self, team_code, concurrent_change):
        """
        POST a join, running ``concurrent_change`` after JoinTeamForm has validated
        the team code but before the join is saved, as a concurrent request could
        """
        real_clean_team_code = JoinTeamForm.clean_team_code

        def clean_team_code(form):
            cleaned = real_clean_team_code(form)
            concurrent_change()
            return cleaned

        with patch.object(JoinTeamForm, "clean_team_code", clean_team_code):
            return self.client.post(self.view, data={"team_code": team_code})

    def test_join_team_rechecks_team_size_before_saving(self):
        """
        If another applicant takes the last spot on a team after the join form is
        validated, the join is refused and the team does not go over MAX_MEMBERS
        """
        if settings.TEAMS:
            self._login()
            self._apply()
            old_team = self.user.application.team
            team = RegistrationTeam.objects.create()
            for i in range(RegistrationTeam.MAX_MEMBERS - 1):
                self._make_applicant(f"member{i}@example.com", team)
            late_joiner = self._make_applicant("late@example.com")

            def late_joiner_takes_last_spot():
                application = late_joiner.application
                application.team = team
                application.save()

            response = self._join_while(team.team_code, late_joiner_takes_last_spot)

            self.assertContains(response, f"Team {team.team_code} is full.")
            self.assertEqual(team.applications.count(), RegistrationTeam.MAX_MEMBERS)
            self.user.application.refresh_from_db()
            self.assertEqual(self.user.application.team, old_team)
        else:
            pass

    def test_join_team_rechecks_review_before_saving(self):
        """
        If a member of the team is reviewed after the join form is validated, the
        join is refused
        """
        if settings.TEAMS:
            self._login()
            self._apply()
            old_team = self.user.application.team
            team = RegistrationTeam.objects.create()
            member = self._make_applicant("member@example.com", team)

            def member_is_reviewed():
                self._review(application=member.application, decision_sent_date=None)

            response = self._join_while(team.team_code, member_is_reviewed)

            self.assertContains(
                response, f"Team {team.team_code} is no longer taking new members."
            )
            self.assertEqual(team.applications.count(), 1)
            self.user.application.refresh_from_db()
            self.assertEqual(self.user.application.team, old_team)
        else:
            pass

    def test_join_team_rechecks_team_exists_before_saving(self):
        """
        If a team is deleted after the join form is validated (its last member left
        it), the join is refused instead of crashing
        """
        if settings.TEAMS:
            self._login()
            self._apply()
            old_team = self.user.application.team
            team = RegistrationTeam.objects.create()
            team_code = team.team_code
            member = self._make_applicant("member@example.com", team)

            def last_member_leaves():
                application = member.application
                application.team = RegistrationTeam.objects.create()
                application.save()
                team.delete()

            response = self._join_while(team_code, last_member_leaves)

            self.assertContains(response, f"Team {team_code} does not exist.")
            self.user.application.refresh_from_db()
            self.assertEqual(self.user.application.team, old_team)
        else:
            pass

    def test_join_team_fills_last_spot_and_deletes_empty_team(self):
        if settings.TEAMS:
            self._login()
            self._apply()
            old_team = self.user.application.team
            team = RegistrationTeam.objects.create()
            for i in range(RegistrationTeam.MAX_MEMBERS - 1):
                self._make_applicant(f"member{i}@example.com", team)

            response = self.client.post(self.view, data={"team_code": team.team_code})

            self.assertRedirects(response, self.view)
            self.assertEqual(team.applications.count(), RegistrationTeam.MAX_MEMBERS)
            self.assertFalse(RegistrationTeam.objects.filter(pk=old_team.pk).exists())
        else:
            pass

    def test_join_team_locks_teams(self):
        """
        SQLite ignores select_for_update, so check that the join asks to lock the
        teams (it matters on PostgreSQL)
        """
        if settings.TEAMS:
            self._login()
            self._apply()
            team = RegistrationTeam.objects.create()

            with patch.object(
                QuerySet,
                "select_for_update",
                autospec=True,
                side_effect=QuerySet.select_for_update,
            ) as mock_select_for_update:
                response = self.client.post(
                    self.view, data={"team_code": team.team_code}
                )

            self.assertRedirects(response, self.view)
            mock_select_for_update.assert_called_once()
            self.assertIs(
                mock_select_for_update.call_args.args[0].model, RegistrationTeam
            )
        else:
            pass

    def test_qr_code_payload_is_not_html_escaped(self):
        """
        The sign-in QR code is built in a script, where HTML entities are not decoded,
        so the payload must be JSON-encoded instead of HTML-escaped
        """
        self.user.first_name = "Zoë"
        self.user.last_name = "O'Brien & Co"
        self.user.email = "o'brien@example.com"
        self.user.save()
        # The check-in QR code is shown once accepted (and RSVP'd)
        self._review(application=self._apply_as_user(self.user, rsvp=True))
        self._login()
        response = self.client.get(self.view)
        self.assertContains(
            response,
            'value: "Zo\\u00eb;O\\u0027Brien \\u0026 Co;o\\u0027brien@example.com",',
        )
        self.assertNotContains(response, "O&#39;Brien &amp; Co;o&#39;brien")

    def test_hardware_section_shows_sign_out_window_from_settings(self):
        self._login()
        response = self.client.get(self.view)
        for value in [
            settings.HARDWARE_SIGN_OUT_START_DATE,
            settings.HARDWARE_SIGN_OUT_END_DATE,
        ]:
            self.assertContains(response, strftime(value, "%A, %B %-d at %-I:%M %p"))
        self.assertNotContains(response, "February 10th")
        # The "read the FAQ" links must land on the FAQ, not on this section
        self.assertContains(response, 'id="faq"', count=1)


class AdminDashboardTestCase(SetupUserMixin, TestCase):
    """
    The admin dashboard's buttons open the pages that list every submitted
    application, and its totals come from the database
    """

    def setUp(self):
        super().setUp()
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save()
        self.applicants = [
            User.objects.create_user(
                username=f"applicant{i}@example.com",
                email=f"applicant{i}@example.com",
                password="Applicant-pass-2027",
                first_name=f"Applicant{i}",
                last_name="Tester",
            )
            for i in range(3)
        ]
        # Two on one team, and one on their own
        team = RegistrationTeam.objects.create()
        self.applications = [
            self._apply_as_user(self.applicants[0], team),
            self._apply_as_user(self.applicants[1], team),
            self._apply_as_user(self.applicants[2]),
        ]
        Review.objects.create(
            application=self.applications[0],
            reviewer=self.user,
            interest=5,
            quality=5,
            experience=5,
            status="Accepted",
        )
        self._login()
        self.view = reverse("event:dashboard")

    def test_buttons_open_the_application_pages(self):
        response = self.client.get(self.view)
        next_team = reverse("review:next")
        applications = reverse("review:applications")
        self.assertContains(response, f'<form method="post" action="{next_team}">')
        self.assertContains(
            response,
            '<button type="submit" class="colorBtn colorBtn--gold">Review next team',
        )
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertContains(
            response,
            f'<a href="{applications}" class="colorBtn">All applications</a>',
        )
        self.assertContains(
            response,
            f'<a href="{reverse("event:qr-scanner")}" class="colorBtn">Scan QR code</a>',
        )
        self.assertNotContains(response, 'href=""')

    def test_review_buttons_need_review_permissions(self):
        """
        Staff who can't view applications don't get buttons that would only
        lead to a 403
        """
        self.user.is_superuser = False
        self.user.save()
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("review:next"))
        self.assertNotContains(response, reverse("review:applications"))
        self.assertContains(response, "Scan QR code")

    def test_all_applications_lists_every_application(self):
        response = self.client.get(reverse("review:applications"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context_data["result_count"], 3)
        for applicant in self.applicants:
            self.assertContains(response, applicant.email)

    def test_review_next_team_opens_a_team_waiting_for_review(self):
        response = self.client.post(reverse("review:next"))
        # The shared team is older and still has an unreviewed member
        team = self.applications[0].team
        self.assertRedirects(response, reverse("review:team", args=[team.id]))
        response = self.client.get(reverse("review:team", args=[team.id]))
        self.assertContains(response, "Applicant0")
        self.assertContains(response, "Applicant1")
        self.assertNotContains(response, "Applicant2")

    def test_view_applications_lists_every_application(self):
        response = self.client.get(reverse("admin:registration_application_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["cl"].result_count, 3)
        for applicant in self.applicants:
            self.assertContains(response, f"{applicant.first_name} Tester")

    def test_review_applications_lists_every_team(self):
        response = self.client.get(reverse("admin:review_teamreview_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["cl"].result_count, 2)
        for application in self.applications:
            self.assertContains(response, application.team.team_code)
        # Opening a team shows each member's application to review
        team = self.applications[0].team
        response = self.client.get(
            reverse("admin:review_teamreview_change", args=[team.id])
        )
        self.assertContains(response, "Applicant0 Tester")
        self.assertContains(response, "Applicant1 Tester")

    def test_totals_come_from_the_database(self):
        response = self.client.get(self.view)
        for label, total in [
            ("Applicant accounts", 3),
            ("Submitted applications", 3),
            ("Reviewed applications", 1),
        ]:
            self.assertContains(
                response, f"<tr><td>{label}</td><td>{total}</td></tr>", html=True
            )
        # The old placeholder numbers
        self.assertNotContains(response, "<td>345</td>")
        self.assertNotContains(response, "<td>215</td>")


class QRScannerViewTestCase(SetupUserMixin, TestCase):
    """The sign-in QR scanner records attendance and meals, so it is staff only"""

    def setUp(self):
        super().setUp()
        self.view = reverse("event:qr-scanner")
        self.participant = User.objects.create_user(
            username="participant@example.com",
            email="participant@example.com",
            password="foobar123",
        )
        application = self._apply_as_user(self.participant, rsvp=True)
        self._review(application=application)

    def test_requires_login(self):
        response = self.client.get(self.view)
        self.assertRedirects(response, f"{reverse('event:login')}?next={self.view}")

    def test_forbidden_for_participants(self):
        self._login()
        self.assertEqual(
            self.client.get(self.view).status_code, status.HTTP_403_FORBIDDEN
        )

        response = self.client.post(self.view, data={"email": self.participant.email})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(UserActivity.objects.count(), 0)

    @patch("event.views.get_curr_sign_in_time")
    def test_staff_can_sign_participants_in(self, mock_get_curr_sign_in_time):
        mock_get_curr_sign_in_time.return_value = "sign_in"
        self.user.is_staff = True
        self.user.save()
        self._login()

        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # The scanner reads the email from the end of the QR code
        self.assertContains(response, "data[data.length - 1]")

        response = self.client.post(self.view, data={"email": self.participant.email})
        self.assertRedirects(response, self.view)
        self.assertIsNotNone(UserActivity.objects.get(user=self.participant).sign_in)

    @patch("event.views.is_hackathon_happening")
    def test_staff_post_outside_the_event_redirects(self, mock_is_hackathon_happening):
        """The scanner has no form outside the event; this used to be a 500 error"""
        mock_is_hackathon_happening.return_value = False
        self.user.is_staff = True
        self.user.save()
        self._login()
        response = self.client.post(self.view, data={"email": self.participant.email})
        self.assertRedirects(response, self.view)
        self.assertEqual(UserActivity.objects.count(), 0)


class LogInViewTestCase(SetupUserMixin, TestCase):
    """
    Tests for the login template.

    This view uses django.contrib.auth.forms.AuthenticationForm, so no direct
    form testing is required.

    Ideally, selenium should be used for a full test of the view UI.
    For practicality reasons, tests for templates with forms are limited to
    POSTing raw data at this time.
    """

    def setUp(self):
        super().setUp()
        self.view = reverse("event:login")

    def test_login_get(self):
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_submit_login_missing_username_and_password(self):
        response = self.client.post(self.view, {"username": "", "password": ""})
        self.assertContains(response, "This field is required", count=2)

    def test_submit_login_invalid_credentials(self):
        response = self.client.post(
            self.view, {"username": "fake@email.com", "password": "abc123"}
        )
        self.assertContains(response, "Please enter a correct email and password")

    def test_submit_login_valid_credentials(self):
        response = self.client.post(
            self.view, {"username": self.user.username, "password": self.password}
        )
        self.assertEqual(response.url, settings.LOGIN_REDIRECT_URL)

    def test_submit_login_uppercase_username(self):
        response = self.client.post(
            self.view,
            {"username": self.user.username.upper(), "password": self.password},
        )
        self.assertEqual(response.url, settings.LOGIN_REDIRECT_URL)

    def test_account_not_activated_yet(self):
        """
        Someone who hasn't clicked their activation link is told so, instead of
        being told their password is wrong
        """
        self.user.is_active = False
        self.user.save()
        response = self.client.post(
            self.view,
            {"username": self.user.username.upper(), "password": self.password},
        )
        self.assertContains(response, "Your account hasn&#39;t been activated yet.")
        self.assertContains(response, "you can sign up again with the same email")
        self.assertNotContains(response, "Please enter a correct email")
        self.assertNotIn("_auth_user_id", self.client.session)

    @patch("event.forms.is_registration_open", return_value=False)
    def test_account_not_activated_when_applications_are_not_open(self, _):
        """Signing up again is only suggested while it is possible"""
        self.user.is_active = False
        self.user.save()
        response = self.client.post(
            self.view, {"username": self.user.username, "password": self.password}
        )
        self.assertContains(response, "Your account hasn&#39;t been activated yet.")
        self.assertNotContains(response, "sign up again")

    def test_account_not_activated_needs_right_password(self):
        self.user.is_active = False
        self.user.save()
        response = self.client.post(
            self.view, {"username": self.user.username, "password": "wrong"}
        )
        self.assertContains(response, "Please enter a correct email and password")
        self.assertNotContains(response, "activated")

    def test_deactivated_account_gets_generic_error(self):
        """An account turned off after being used is not a pending sign-up"""
        self.user.is_active = False
        self.user.last_login = timezone.now()
        self.user.save()
        response = self.client.post(
            self.view, {"username": self.user.username, "password": self.password}
        )
        self.assertContains(response, "Please enter a correct email and password")
        self.assertNotContains(response, "activated")


class LogOutViewTestCase(SetupUserMixin, TestCase):
    """
    Tests for the logout template. We simply redirect to the homepage.

    This view uses django.contrib.auth.views.LogoutView, so no logic testing
    is required.
    """

    def setUp(self):
        super().setUp()
        self.view = reverse("event:logout")
        self._login()

    def test_logout_get(self):
        response = self.client.get(self.view)
        self.assertRedirects(response, settings.LOGOUT_REDIRECT_URL)


class PasswordChangeTestCase(SetupUserMixin, TestCase):
    """
    Tests for the password change template if already logged in.

    This view uses django.contrib.auth.views.PasswordChangeView and
    django.contrib.auth.views.PasswordChangeDoneView so no logic testing
    is required.
    """

    def setUp(self):
        super().setUp()
        self.view = reverse("event:change_password")
        self._login()

    def test_change_password_get(self):
        response = self.client.get(self.view)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_valid_submit_redirect(self):
        data = {
            "old_password": self.password,
            "new_password1": "abcdef456",
            "new_password2": "abcdef456",
        }
        response = self.client.post(self.view, data)
        self.assertRedirects(response, reverse("event:change_password_done"))
        redirected_response = response.client.get(response.url)
        self.assertContains(
            redirected_response, "Your password was changed successfully"
        )


class PasswordResetTestCase(SetupUserMixin, TestCase):
    """
    Tests for the password reset template (reset password without login).

    This view uses django.contrib.auth.views.PasswordResetView,
    django.contrib.auth.views.PasswordResetDoneView,
    django.contrib.auth.views.PasswordResetConfirmView, and
    django.contrib.auth.views.PasswordResetCompleteView, so no logic testing
    is required.
    """

    def setUp(self):
        super().setUp()
        self.view_request_reset = reverse("event:reset_password")

    def test_reset_password_get(self):
        response = self.client.get(self.view_request_reset)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_reset_password_valid_submit_redirect(self):
        data = {"email": self.user.email}
        response = self.client.post(self.view_request_reset, data)
        self.assertRedirects(response, reverse("event:reset_password_done"))
        redirected_response = response.client.get(response.url)
        self.assertContains(redirected_response, "Password reset sent")

        self.assertIn(settings.HACKATHON_NAME, mail.outbox[0].subject)

    def test_reset_email_has_plain_text_and_html_parts(self):
        self.user.first_name = "O'Brien"
        self.user.save()
        self.client.post(self.view_request_reset, {"email": self.user.email})

        message = mail.outbox[0]
        self.assertNotIn("<", message.body)
        self.assertIn("Hello O'Brien,", message.body)
        self.assertRegex(
            message.body, r"\nhttp://testserver/accounts/reset_password_confirm/\S+/\n"
        )
        html, mimetype = message.alternatives[0]
        self.assertEqual(mimetype, "text/html")
        self.assertIn("Reset Password</a>", html)

    def test_reset_password_confirm_get(self):
        data = {"email": self.user.email}
        self.client.post(self.view_request_reset, data)

        clean = re.compile("<.*?>")
        clean_mail_body = re.sub(clean, "", mail.outbox[0].body)

        reset_link = [
            line for line in clean_mail_body.split("\n") if "http://testserver/" in line
        ][0]

        uid_hash = reset_link.split("/")[-3]

        response = self.client.get(reset_link)
        self.assertRedirects(
            response,
            reverse("event:reset_password_confirm", args=[uid_hash, "set-password"]),
        )
        redirected_response = response.client.get(response.url)
        self.assertContains(redirected_response, "Reset password")

    def test_reset_password_confirm_valid_submit_redirect(self):
        user_data = {"email": self.user.email}
        self.client.post(self.view_request_reset, user_data)

        clean = re.compile("<.*?>")
        clean_mail_body = re.sub(clean, "", mail.outbox[0].body)

        reset_link = [
            line for line in clean_mail_body.split("\n") if "http://testserver/" in line
        ][0]

        response = self.client.get(reset_link)
        response.client.get(response.url)
        new_password_data = {"new_password1": "abcdabcd", "new_password2": "abcdabcd"}

        submitted_response = self.client.post(response.url, new_password_data)

        self.assertRedirects(
            submitted_response, reverse("event:reset_password_complete")
        )
        redirected_response = self.client.get(submitted_response.url)
        self.assertContains(
            redirected_response, "Your password has been successfully reset"
        )


class UserSerializerTestCase(TestCase):
    def test_serializer(self):
        team = EventTeam.objects.create()
        group = Group.objects.create(name="Test")
        user = User.objects.create()
        user.groups.add(group)

        Profile.objects.create(
            user=user,
            team=team,
        )

        user_serialized = UserSerializer(user).data
        profile_serialized = ProfileInUserSerializer(user.profile).data
        group_serialized = GroupSerializer(user.groups, many=True).data

        user_expected = {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "profile": profile_serialized,
            "groups": group_serialized,
        }

        self.assertEqual(user_expected, user_serialized)


class UserInProfileSerializerTestCase(TestCase):
    def test_serializer(self):
        team = EventTeam.objects.create()

        user = User.objects.create()

        Profile.objects.create(
            user=user,
            team=team,
        )

        user_serialized = UserInProfileSerializer(user).data

        user_expected = {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
        }

        self.assertEqual(user_expected, user_serialized)


class GroupSerializerTestCase(TestCase):
    def test_serializer(self):
        group = Group.objects.create(name="Test")
        group_serialized = GroupSerializer(group).data
        group_expected = {
            "id": group.id,
            "name": group.name,
        }
        self.assertEqual(group_expected, group_serialized)


class ProfileSerializerTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )

    def test_serializer(self):
        team = EventTeam.objects.create()

        profile = Profile.objects.create(
            user=self.user, team=team, phone_number="1234567890"
        )
        profile_serialized = ProfileSerializer(profile).data
        profile_expected = {
            "id": profile.id,
            "id_provided": profile.id_provided,
            "attended": profile.attended,
            "acknowledge_rules": profile.acknowledge_rules,
            "e_signature": profile.e_signature,
            "team": team.id,
            "phone_number": profile.phone_number,
        }
        self.assertEqual(profile_expected, profile_serialized)


class CurrentProfileSerializerTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )

    def test_readonly_serializer_fields(self):
        self.assertEqual(
            CurrentProfileSerializer.Meta.read_only_fields,
            ("id", "team", "id_provided", "attended", "phone_number"),
        )


class CreateProfileSerializerTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )
        self.team = RegistrationTeam.objects.create()

        application_data = {
            "age": "18",
            "gender": "no-answer",
            "ethnicity": "no-answer",
            "phone_number": "1234567890",
            "school": "UofT",
            "study_level": "other",
            "graduation_year": 2020,
            "conduct_agree": True,
            "logistics_agree": True,
            "email_agree": True,
            "resume": "uploads/resumes/my_resume.pdf",
        }
        self.application = Application.objects.create(
            user=self.user, team=self.team, **application_data
        )
        self.profile = Profile.objects.create(user=self.user)

    def test_serializer(self):
        profile_create_response = {
            "id_provided": self.profile.id_provided,
            "attended": self.profile.attended,
            "acknowledge_rules": self.profile.acknowledge_rules,
            "e_signature": self.profile.e_signature,
            "team": self.profile.team.team_code,
            "phone_number": self.application.phone_number,
        }
        serialized_profile = ProfileCreateResponseSerializer(
            data=profile_create_response
        )
        self.assertEqual(serialized_profile.is_valid(), True)
        self.assertEqual(profile_create_response, serialized_profile.data)


class ProfileInUserSerializerTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )

    def test_serializer(self):
        team = EventTeam.objects.create()

        profile = Profile.objects.create(
            user=self.user, team=team, phone_number="1234567890"
        )
        profile_serialized = ProfileInUserSerializer(profile).data

        profile_expected = {
            "id": profile.id,
            "id_provided": profile.id_provided,
            "attended": profile.attended,
            "acknowledge_rules": profile.acknowledge_rules,
            "e_signature": profile.e_signature,
            "user": UserInProfileSerializer(profile.user).data,
            "phone_number": profile.phone_number,
        }

        self.assertEqual(profile_expected, profile_serialized)


class ProfileInTeamSerilializerTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password="foobar123",
            first_name="Foo",
            last_name="Bar",
        )

    def test_serializer(self):
        team = EventTeam.objects.create()

        profile = Profile.objects.create(
            user=self.user, team=team, phone_number="1234567890"
        )
        profile_serialized = ProfileInTeamSerializer(profile).data

        profile_expected = {
            "id": profile.id,
            "id_provided": profile.id_provided,
            "attended": profile.attended,
            "acknowledge_rules": profile.acknowledge_rules,
            "e_signature": profile.e_signature,
            "user": UserInProfileSerializer(profile.user).data,
            "phone_number": profile.phone_number,
        }

        self.assertEqual(profile_expected, profile_serialized)


class UserReviewStatusSerializerTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.application = self._apply_as_user(self.user)

    def test_serializer(self):
        self._review()
        user_serialized = UserReviewStatusSerializer(self.user).data

        user_expected = {
            "id": self.user.id,
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
            "email": self.user.email,
            "review_status": self.review.status,
        }

        self.assertEqual(user_expected, user_serialized)

    def test_serializer_no_review(self):
        user_serialized = UserReviewStatusSerializer(self.user).data

        user_expected = {
            "id": self.user.id,
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
            "email": self.user.email,
            "review_status": "None",
        }

        self.assertEqual(user_expected, user_serialized)

    def test_serializer_review_but_not_sent(self):
        self._review(application=self.application, decision_sent_date=None)
        user_serialized = UserReviewStatusSerializer(self.user).data

        user_expected = {
            "id": self.user.id,
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
            "email": self.user.email,
            "review_status": "None",
        }

        self.assertEqual(user_expected, user_serialized)


class TeamModelTest(TestCase):
    def test_project_description_char_limit(self):
        team = EventTeam.objects.create(team_code="ABC")
        project_description = "a" * 500  # Create a string of 500 characters
        team.project_description = project_description
        team.save()

        # Retrieve the team from the database and check if the project_description is saved correctly
        updated_team = EventTeam.objects.get(team_code="ABC")
        self.assertEqual(updated_team.project_description, project_description)

    def test_project_description_default_null(self):
        team = EventTeam.objects.create(team_code="XYZ")
        self.assertIsNone(
            team.project_description
        )  # Check if the project_description is initially None

    def test_project_description_field_exists(self):
        team = EventTeam.objects.create(team_code="123")
        self.assertTrue(
            hasattr(team, "project_description")
        )  # Check if the project_description field exists
