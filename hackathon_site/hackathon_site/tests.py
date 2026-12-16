import re
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytz
from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings

from event.models import User, Team as EventTeam, Profile
from hackathon_site.utils import (
    is_registration_open,
    is_registration_upcoming,
    local_isoformat,
)
from registration.models import Application, Team as RegistrationTeam
from review.models import Review


class SetupUserMixin:
    def setUp(self):
        # Failed logins and other attempts are counted in the cache (see
        # hackathon_site.throttling), which every test in the run shares
        cache.clear()
        self.password = "foobar123"
        self.user = User.objects.create_user(
            username="foo@bar.com",
            password=self.password,
            first_name="Test",
            last_name="Bar",
            email="foo@bar.com",
        )

    def _login(self, permissions=None):
        if permissions is not None:
            for permission in permissions:
                self.user.user_permissions.add(permission)

        self.client.login(username=self.user.username, password=self.password)

    @staticmethod
    def _make_profile(user, team=None):
        if team is None:
            team = EventTeam.objects.create()

        profile_data = {
            "id_provided": True,
            "attended": False,
            "acknowledge_rules": True,
            "e_signature": True,
        }

        return Profile.objects.create(user=user, team=team, **profile_data)

    @staticmethod
    def _apply_as_user(user, team=None, **kwargs):
        if team is None:
            team = RegistrationTeam.objects.create()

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
            "resume_sharing": True,
            "resume": "uploads/resumes/my_resume.pdf",
            **kwargs,
        }
        return Application.objects.create(user=user, team=team, **application_data)

    def _apply(self):
        return self._apply_as_user(self.user)

    @staticmethod
    def _get_random_email():
        """
        Return a random email not associated with any user
        """
        uuid = uuid4().hex
        email = f"{uuid[:10]}@{uuid[10:20]}.com"
        while User.objects.filter(username=email).exists():
            uuid = uuid4().hex
            email = f"{uuid[:10]}@{uuid[10:20]}.com"
        return email

    def _create_user_set(self):
        user1 = self.user
        user2 = self.user2 = User.objects.create_user(
            username="frank@johnston.com",
            password="hellothere31415",
            email="frank@johnston.com",
            first_name="Frank",
            last_name="Johnston",
        )
        user3 = self.user3 = User.objects.create_user(
            username="franklin@carmichael.com",
            password="supersecret456",
            email="franklin@carmichael.com",
            first_name="Franklin",
            last_name="Carmichael",
        )
        user4 = self.user4 = User.objects.create_user(
            username="lawren@harris.com",
            password="wxyz7890",
            email="lawren@harris.com",
            first_name="Lawren",
            last_name="Harris",
        )
        return [user1, user2, user3, user4]

    def _make_full_registration_team(self, team=None, self_users=True, num_users=4):
        if team is None:
            team = RegistrationTeam.objects.create()
        if self_users:
            for user in self._create_user_set():
                self._apply_as_user(user, team)
        else:
            for user_number in range(1, num_users + 1):
                random_email = self._get_random_email()
                new_user = User.objects.create_user(
                    username=random_email,
                    password="foobar123",
                    email=random_email,
                    first_name=f"John{user_number}",
                    last_name=f"Doe{user_number}",
                )
                self._apply_as_user(new_user, team)
        return team

    def _make_event_team(self, team=None, self_users=True, num_users=4):
        if team is None:
            team = EventTeam.objects.create()
        if self_users:
            for user in self._create_user_set():
                self._make_profile(user, team)
        else:
            for user_number in range(1, num_users + 1):
                random_email = self._get_random_email()
                new_user = User.objects.create_user(
                    username=random_email,
                    password="foobar123",
                    email=random_email,
                    first_name=f"John{user_number}",
                    last_name=f"Doe{user_number}",
                )
                self._make_profile(new_user, team)
        return team

    def _review(
        self,
        application=None,
        reviewer=None,
        **kwargs,
    ):
        if application is None:
            application = self.user.application

        if reviewer is None:
            try:
                self.reviewer = User.objects.get(username="arther@lismer.com")
            except User.DoesNotExist:
                self.reviewer = User.objects.create_user(
                    username="arther@lismer.com", password="abcdef123"
                )
                reviewer = self.reviewer

        decision_sent_date = kwargs.pop(
            "decision_sent_date", datetime.now().replace(tzinfo=settings.TZ_INFO).date()
        )

        default_kwargs = {
            "reviewer": reviewer,
            "application": application,
            "interest": 10,
            "experience": 10,
            "quality": 10,
            "status": "Accepted",
            "reviewer_comments": "Very good",
            "decision_sent_date": decision_sent_date,
        }
        default_kwargs.update(kwargs)

        self.review = Review.objects.create(**default_kwargs)

    def _make_event_profile(self, user=None, team=None):
        if team is None:
            team = EventTeam.objects.create()

        if user is None:
            user = self.user

        return Profile.objects.create(user=user, team=team, phone_number="1234567890")


@override_settings(IN_TESTING=False)
class IsRegistrationOpenTestCase(TestCase):
    @override_settings(REGISTRATION_OPEN_DATE=None)
    def test_no_opening_date(self):
        self.assertFalse(is_registration_open())

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 2, tzinfo=settings.TZ_INFO)
    )
    @patch("hackathon_site.utils.datetime")
    def test_not_open_yet(self, mock_datetime):
        mock_datetime.now.return_value.replace.return_value = datetime(
            2020, 1, 1, tzinfo=settings.TZ_INFO
        )
        self.assertFalse(is_registration_open())

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 1, tzinfo=settings.TZ_INFO)
    )
    @override_settings(
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 3, tzinfo=settings.TZ_INFO)
    )
    @patch("hackathon_site.utils.datetime")
    def test_is_open(self, mock_datetime):
        mock_datetime.now.return_value.replace.return_value = datetime(
            2020, 1, 2, tzinfo=settings.TZ_INFO
        )
        self.assertTrue(is_registration_open())

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2019, 12, 31, tzinfo=settings.TZ_INFO)
    )
    @override_settings(
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 1, tzinfo=settings.TZ_INFO)
    )
    @patch("hackathon_site.utils.datetime")
    def test_not_open_anymore(self, mock_datetime):
        mock_datetime.now.return_value.replace.return_value = datetime(
            2020, 1, 2, tzinfo=settings.TZ_INFO
        )
        self.assertFalse(is_registration_open())

    @patch("hackathon_site.utils.datetime")
    def test_configured_dates_flip_at_toronto_wall_clock(self, mock_datetime):
        """
        REGISTRATION_OPEN_DATE and REGISTRATION_CLOSE_DATE are compared against
        datetime.now().replace(tzinfo=TZ_INFO), so applications must open and close
        at the exact Toronto wall-clock time configured in settings.
        """
        if settings.REGISTRATION_OPEN_DATE is None:
            self.skipTest("REGISTRATION_OPEN_DATE is not set")
        open_wall_clock = settings.REGISTRATION_OPEN_DATE.replace(tzinfo=None)
        close_wall_clock = settings.REGISTRATION_CLOSE_DATE.replace(tzinfo=None)
        for now, expected in [
            (open_wall_clock - timedelta(seconds=1), False),
            (open_wall_clock, True),
            (close_wall_clock - timedelta(seconds=1), True),
            (close_wall_clock, False),
        ]:
            mock_datetime.now.return_value = now
            self.assertEqual(is_registration_open(), expected, now)


@override_settings(IN_TESTING=False)
class IsRegistrationUpcomingTestCase(TestCase):
    @override_settings(IN_TESTING=True)
    def test_never_upcoming_in_testing(self):
        self.assertFalse(is_registration_upcoming())

    @override_settings(REGISTRATION_OPEN_DATE=None)
    def test_no_opening_date(self):
        self.assertTrue(is_registration_upcoming())
        self.assertFalse(is_registration_open())

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 2, tzinfo=settings.TZ_INFO),
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 3, tzinfo=settings.TZ_INFO),
    )
    @patch("hackathon_site.utils.datetime")
    def test_before_opening_date(self, mock_datetime):
        mock_datetime.now.return_value.replace.return_value = datetime(
            2020, 1, 1, tzinfo=settings.TZ_INFO
        )
        self.assertTrue(is_registration_upcoming())
        self.assertFalse(is_registration_open())

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 2, tzinfo=settings.TZ_INFO),
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 3, tzinfo=settings.TZ_INFO),
    )
    @patch("hackathon_site.utils.datetime")
    def test_at_opening_date(self, mock_datetime):
        mock_datetime.now.return_value.replace.return_value = datetime(
            2020, 1, 2, tzinfo=settings.TZ_INFO
        )
        self.assertFalse(is_registration_upcoming())
        self.assertTrue(is_registration_open())

    @override_settings(
        REGISTRATION_OPEN_DATE=datetime(2020, 1, 1, tzinfo=settings.TZ_INFO),
        REGISTRATION_CLOSE_DATE=datetime(2020, 1, 3, tzinfo=settings.TZ_INFO),
    )
    @patch("hackathon_site.utils.datetime")
    def test_after_closing_date(self, mock_datetime):
        mock_datetime.now.return_value.replace.return_value = datetime(
            2020, 1, 4, tzinfo=settings.TZ_INFO
        )
        self.assertFalse(is_registration_upcoming())
        self.assertFalse(is_registration_open())

    @patch("hackathon_site.utils.datetime")
    def test_configured_dates_give_exactly_one_state(self, mock_datetime):
        """
        Upcoming, open and closed follow each other at the exact Toronto wall-clock
        times configured in settings, with no gap or overlap.
        """
        if settings.REGISTRATION_OPEN_DATE is None:
            self.skipTest("REGISTRATION_OPEN_DATE is not set")
        open_wall_clock = settings.REGISTRATION_OPEN_DATE.replace(tzinfo=None)
        close_wall_clock = settings.REGISTRATION_CLOSE_DATE.replace(tzinfo=None)
        for now, expected in [
            (open_wall_clock - timedelta(days=7), "upcoming"),
            (open_wall_clock - timedelta(seconds=1), "upcoming"),
            (open_wall_clock, "open"),
            (close_wall_clock - timedelta(seconds=1), "open"),
            (close_wall_clock, "closed"),
            (close_wall_clock + timedelta(days=7), "closed"),
        ]:
            mock_datetime.now.return_value = now
            upcoming = is_registration_upcoming()
            is_open = is_registration_open()
            state = "upcoming" if upcoming else "open" if is_open else "closed"
            self.assertFalse(upcoming and is_open, now)
            self.assertEqual(state, expected, now)


class LocalIsoformatTestCase(TestCase):
    def test_setting_built_with_tzinfo_gets_real_offset(self):
        # datetime(..., tzinfo=TZ_INFO) carries pytz's LMT offset (-05:18)
        self.assertEqual(
            local_isoformat(datetime(2027, 1, 28, 23, 59, tzinfo=settings.TZ_INFO)),
            "2027-01-28T23:59:00-05:00",
        )

    def test_localized_datetime_is_unchanged(self):
        self.assertEqual(
            local_isoformat(settings.TZ_INFO.localize(datetime(2027, 2, 7, 23, 59))),
            "2027-02-07T23:59:00-05:00",
        )

    def test_other_timezones_are_converted(self):
        self.assertEqual(
            local_isoformat(datetime(2027, 2, 8, 4, 59, tzinfo=pytz.utc)),
            "2027-02-07T23:59:00-05:00",
        )

    def test_daylight_saving_time(self):
        self.assertEqual(
            local_isoformat(datetime(2026, 7, 1, 12, 0, tzinfo=settings.TZ_INFO)),
            "2026-07-01T12:00:00-04:00",
        )


class EventDateSettingsTestCase(TestCase):
    """
    Sanity checks for the dates in settings, which change every year. These check
    invariants rather than specific dates.
    """

    def test_registration_and_event_dates_are_in_order(self):
        if settings.REGISTRATION_OPEN_DATE is not None:
            self.assertLess(
                settings.REGISTRATION_OPEN_DATE, settings.REGISTRATION_CLOSE_DATE
            )
        self.assertLess(settings.REGISTRATION_CLOSE_DATE, settings.EVENT_START_DATE)
        self.assertLess(settings.EVENT_START_DATE, settings.EVENT_END_DATE)

    def test_hardware_sign_out_window_overlaps_event(self):
        self.assertLess(
            settings.HARDWARE_SIGN_OUT_START_DATE, settings.HARDWARE_SIGN_OUT_END_DATE
        )
        self.assertLess(settings.HARDWARE_SIGN_OUT_START_DATE, settings.EVENT_END_DATE)
        self.assertGreater(
            settings.HARDWARE_SIGN_OUT_END_DATE, settings.EVENT_START_DATE
        )

    def test_sign_in_times_are_chronological_and_during_event(self):
        times = [event["time"] for event in settings.SIGN_IN_TIMES]
        self.assertEqual(times, sorted(times))
        for time in times:
            self.assertTrue(
                settings.EVENT_START_DATE <= time < settings.EVENT_END_DATE, time
            )

    def test_wall_clock_dates_are_built_with_tzinfo(self):
        """
        hackathon_site.utils compares these against
        datetime.now().replace(tzinfo=TZ_INFO), so they must use tzinfo=TZ_INFO
        (not TZ_INFO.localize) to be compared on Toronto wall-clock time.
        """
        for value in [
            settings.REGISTRATION_OPEN_DATE,
            settings.REGISTRATION_CLOSE_DATE,
            settings.EVENT_START_DATE,
            settings.EVENT_END_DATE,
            *(event["time"] for event in settings.SIGN_IN_TIMES),
        ]:
            if value is not None:
                self.assertIs(value.tzinfo, settings.TZ_INFO, value)

    def test_hardware_sign_out_dates_are_localized(self):
        """
        hardware.serializers compares these against datetime.now(TZ_INFO), so they
        must be built with TZ_INFO.localize to carry the real EST/EDT offset.
        """
        for value in [
            settings.HARDWARE_SIGN_OUT_START_DATE,
            settings.HARDWARE_SIGN_OUT_END_DATE,
        ]:
            self.assertEqual(
                value.utcoffset(),
                settings.TZ_INFO.localize(value.replace(tzinfo=None)).utcoffset(),
                value,
            )

    def test_hss_sign_out_dates_match_settings(self):
        constants = Path(
            settings.BASE_DIR, "dashboard", "frontend", "src", "constants.js"
        ).read_text(encoding="utf-8")
        for js_name, expected in [
            ("hardwareSignOutStartDate", settings.HARDWARE_SIGN_OUT_START_DATE),
            ("hardwareSignOutEndDate", settings.HARDWARE_SIGN_OUT_END_DATE),
        ]:
            match = re.search(
                rf'export const {js_name} = new Date\("([^"]+)"\);', constants
            )
            self.assertIsNotNone(match, f"{js_name} must be an ISO 8601 string")
            self.assertEqual(datetime.fromisoformat(match.group(1)), expected)


class TeamSizeSettingsTestCase(TestCase):
    def test_teams_need_3_to_4_members(self):
        self.assertEqual(settings.MIN_MEMBERS, 3)
        self.assertEqual(settings.MAX_MEMBERS, 4)

    def test_hss_team_size_matches_settings(self):
        constants = Path(
            settings.BASE_DIR, "dashboard", "frontend", "src", "constants.js"
        ).read_text(encoding="utf-8")
        for js_name, expected in [
            ("minTeamSize", settings.MIN_MEMBERS),
            ("maxTeamSize", settings.MAX_MEMBERS),
        ]:
            match = re.search(rf"export const {js_name} = (\d+);", constants)
            self.assertIsNotNone(match, f"{js_name} must be a number")
            self.assertEqual(int(match.group(1)), expected)
