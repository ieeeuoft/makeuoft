from datetime import date
from dateutil.relativedelta import relativedelta

from io import BytesIO
from unittest.mock import patch

from django.core.exceptions import FieldDoesNotExist
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.forms import CheckboxInput
from django.test import TestCase
from django_registration import validators
from django.conf import settings

from hackathon_site.tests import SetupUserMixin
from registration.models import User, Team, Application
from registration.forms import (
    ApplicationForm,
    FOLLOW_UP_QUESTIONS,
    JoinTeamForm,
    SignUpForm,
)


class SignUpFormTestCase(TestCase):
    def test_fields_required(self):
        form = SignUpForm()
        for field in (
            User.get_email_field_name(),
            "first_name",
            "last_name",
            "password1",
            "password2",
        ):
            self.assertTrue(form.fields[field].required)

    def test_has_email_validators(self):
        """
        Test that the necessary validators for email have been added.
        """
        form = SignUpForm()
        email_validators = form.fields["email"].validators
        self.assertTrue(
            any(isinstance(v, validators.HTML5EmailValidator) for v in email_validators)
        )
        self.assertTrue(validators.validate_confusables_email in email_validators)
        self.assertTrue(
            any(
                isinstance(v, validators.CaseInsensitiveUnique)
                for v in email_validators
            )
        )

    def test_email_uniqueness(self):
        """
        Test that the case insensitive validator for email was configured correctly
        """
        User.objects.create_user(
            username="foo@bar.com", email="foo@bar.com", password="foobar123"
        )
        data = {
            "email": "FOO@bar.com",
            "first_name": "Foo",
            "last_name": "Bar",
            "password1": "abcdef456",
            "password2": "abcdef456",
            "g-recaptcha-response": "PASSED",
        }

        form = SignUpForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("This email is unavailable", form.errors["email"])

    def test_sets_username_to_email(self):
        data = {
            "email": "foo@bar.com",
            "first_name": "Foo",
            "last_name": "Bar",
            "password1": "abcdef456",
            "password2": "abcdef456",
            "g-recaptcha-response": "PASSED",
        }
        form = SignUpForm(data=data)
        self.assertTrue(form.is_valid())
        user = form.save()
        self.assertEqual(user, User.objects.first())
        self.assertEqual(user.username, user.email)
        self.assertEqual(user.email, data["email"])

    def _build_name_form(self, first_name, last_name="Smith"):
        return SignUpForm(
            data={
                "email": "foo@bar.com",
                "first_name": first_name,
                "last_name": last_name,
                "password1": "abcdef456",
                "password2": "abcdef456",
                "g-recaptcha-response": "PASSED",
            }
        )

    def test_accepts_real_names(self):
        names = [
            "Mary-Jane",
            "José",
            "José",  # é written as e + a combining accent
            "O'Brien",
            "O’Brien",  # typographic apostrophe
            "Zoë",
            "St. John",
            "J.",
            "Nguyễn Văn",
            "李",
            "小龍",
            "प्रिया",  # Devanagari, with combining vowel signs
            "தமிழ்",
            "محمد‌رضا",  # Persian, with a zero-width non-joiner
            "Ngũgĩ wa Thiong'o",
            "D'Angelo-Smith Jr.",
        ]
        for name in names:
            with self.subTest(name=name):
                form = self._build_name_form(name, last_name=name)
                self.assertTrue(form.is_valid(), msg=form.errors)

    def test_rejects_digits_and_symbols(self):
        names = [
            "R2D2",
            "123",
            "<b>",
            "a;b",
            "x_y",
            "---",
            "Robert'); DROP",
            "Smile 😀",
            "a‮b",  # right-to-left override
            "‍",
        ]
        for name in names:
            with self.subTest(name=name):
                form = self._build_name_form(name, last_name=name)
                self.assertFalse(form.is_valid())
                for field in ("first_name", "last_name"):
                    self.assertIn(
                        "Please enter a valid name (letters, spaces, hyphens, "
                        "apostrophes and periods only).",
                        form.errors[field],
                    )

    def test_normalizes_names(self):
        form = self._build_name_form("  Mary\t Jane ", last_name="José")
        self.assertTrue(form.is_valid(), msg=form.errors)
        self.assertEqual(form.cleaned_data["first_name"], "Mary Jane")
        self.assertEqual(form.cleaned_data["last_name"], "José")

    def test_name_length_limit(self):
        form = self._build_name_form("a" * 50, last_name="b" * 50)
        self.assertTrue(form.is_valid(), msg=form.errors)

        form = self._build_name_form("a" * 51, last_name="b" * 51)
        self.assertFalse(form.is_valid())
        for field in ("first_name", "last_name"):
            self.assertIn(
                "This input seems too long to be a name, please enter a valid name",
                form.errors[field],
            )

    def test_name_inputs_have_same_maxlength_as_server(self):
        form = SignUpForm()
        for field in ("first_name", "last_name"):
            self.assertIn('maxlength="50"', str(form[field]))


class ApplicationFormTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()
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
        self.files = self._build_files()

    @staticmethod
    def _build_files(
        name="my_resume.pdf",
        size=12,
        content_type="application/pdf",
        content=b"%PDF-1.4\nsome_content",
    ):
        return {
            "resume": InMemoryUploadedFile(
                BytesIO(content),
                None,
                name,
                content_type,
                size,  # We're cheating by not making this the real size of the bytes
                # object, but this is the attribute that the validator checks.
                None,
                None,
            )
        }

    def _build_form(self, user=None, data=None, files=None):
        if user is None:
            user = self.user
        if data is None:
            data = self.data
        if files is None:
            files = self.files

        return ApplicationForm(user=user, data=data, files=files)

    def test_fields_are_required(self):
        optional_fields = {
            "linkedin",
            "github",
            "devpost",
            "email_agree",
            "resume_sharing",
            "rsvp",
            "conduct_agree",
            "logistics_agree",
            # Only required when how_many_hackathons is not "0", see the
            # test_past_hackathon_info_* tests below
            "past_hackathon_info",
        }
        for field in self.data:
            if field in optional_fields:
                continue
            bad_data = self.data.copy()
            del bad_data[field]

            form = self._build_form(data=bad_data)
            self.assertFalse(form.is_valid())
            self.assertIn(field, form.errors, msg=field)
            self.assertIn("This field is required.", form.errors[field], msg=field)

        # File field
        form = self._build_form(files={})
        self.assertFalse(form.is_valid())
        self.assertIn("resume", form.errors)
        self.assertIn("This field is required.", form.errors["resume"])

    def test_optional_consent_fields_are_checkboxes(self):
        """
        A ticked box saves True and an unticked one False, never NULL (which a
        Yes/No/Unknown select would save for the "on" a checkbox posts)
        """
        form = self._build_form()
        for field in ("email_agree", "resume_sharing"):
            self.assertIsInstance(form.fields[field].widget, CheckboxInput)
            self.assertFalse(form.fields[field].required)
            self.assertTrue(form.fields[field].help_text)

        for value, expected in (("on", True), ("True", True), ("False", False)):
            data = {**self.data, "email_agree": value, "resume_sharing": value}
            form = self._build_form(data=data)
            self.assertTrue(form.is_valid(), msg=form.errors)
            self.assertIs(form.cleaned_data["email_agree"], expected)
            self.assertIs(form.cleaned_data["resume_sharing"], expected)

        form = self._build_form()
        self.assertTrue(form.is_valid(), msg=form.errors)
        self.assertIs(form.cleaned_data["email_agree"], False)
        self.assertIs(form.cleaned_data["resume_sharing"], False)

    def test_user_already_has_application(self):
        team = Team.objects.create()
        Application.objects.create(
            user=self.user, team=team, resume="resume.pdf", **self.data
        )

        form = self._build_form()
        self.assertFalse(form.is_valid())
        self.assertIn(
            "User has already submitted an application.", form.non_field_errors()
        )

    def test_saving_adds_team_and_user(self):
        form = self._build_form()
        self.assertTrue(form.is_valid())
        instance = form.save()

        self.assertEqual(Application.objects.count(), 1)
        self.assertEqual(Application.objects.first(), instance)
        self.assertEqual(Team.objects.count(), 1)
        self.assertEqual(Team.objects.first(), instance.team)
        self.assertEqual(instance.user, self.user)

    def test_does_not_save_when_commit_false(self):
        form = self._build_form()
        form.save(commit=False)

        self.assertEqual(Team.objects.count(), 1)  # Team still gets created for the FK
        self.assertEqual(Application.objects.count(), 0)

    def test_phone_number_regex(self):
        valid_numbers = [
            "+1 123 456 7890",
            "+121234567890",
            "+1231234567890",
            "1234567890",
            "(123) 246-7890",
            "123 456 7890",
            "416.555.1234",
            "+44 20 7946 0958",
        ]
        for number in valid_numbers:
            data = self.data.copy()
            data["phone_number"] = number
            form = self._build_form(data=data)
            self.assertTrue(form.is_valid(), msg=number)

        invalid_numbers = [
            "abcdefghij",
            "+12341234567890",
            "12345678",
            "1-------------------",
        ]
        for number in invalid_numbers:
            data = self.data.copy()
            data["phone_number"] = number
            form = self._build_form(data=data)
            self.assertFalse(form.is_valid(), msg=number)
            self.assertIn("Enter a valid phone number.", form.errors["phone_number"])

    def test_written_response_word_limit(self):
        written_responses = (
            "past_hackathon_info",
            "community_problem",
            "proud_project",
            "deadline_plan",
        )
        for field in written_responses:
            with self.subTest(field=field):
                data = self.data.copy()
                data[field] = "  " + "word\n" * 250
                form = self._build_form(data=data)
                self.assertTrue(form.is_valid(), msg=form.errors)

                data[field] += "extra"
                form = self._build_form(data=data)
                self.assertFalse(form.is_valid())
                self.assertIn("Please use no more than 250 words.", form.errors[field])

    def test_past_hackathon_info_required_if_attended_a_hackathon(self):
        for how_many_hackathons in ("1", "2", "3", "4", "5 or more"):
            for past_hackathon_info in ("", "   ", None):
                with self.subTest(
                    how_many_hackathons=how_many_hackathons,
                    past_hackathon_info=past_hackathon_info,
                ):
                    data = self.data.copy()
                    data["how_many_hackathons"] = how_many_hackathons
                    if past_hackathon_info is None:
                        del data["past_hackathon_info"]
                    else:
                        data["past_hackathon_info"] = past_hackathon_info
                    form = self._build_form(data=data)
                    self.assertFalse(form.is_valid())
                    self.assertEqual(
                        form.errors["past_hackathon_info"],
                        [
                            "Since you've been to a hackathon before, please tell us "
                            "about your past hackathon experience."
                        ],
                    )
                    self.assertTrue(
                        form.has_error(
                            "past_hackathon_info", code="past_hackathon_info_required"
                        )
                    )
                    self.assertEqual(form.non_field_errors(), [])
                    self.assertEqual(list(form.errors), ["past_hackathon_info"])

    def test_past_hackathon_info_optional_for_first_hackathon(self):
        for past_hackathon_info in ("", "   ", None):
            with self.subTest(past_hackathon_info=past_hackathon_info):
                data = self.data.copy()
                data["how_many_hackathons"] = "0"
                if past_hackathon_info is None:
                    del data["past_hackathon_info"]
                else:
                    data["past_hackathon_info"] = past_hackathon_info
                form = self._build_form(data=data)
                self.assertTrue(form.is_valid(), msg=form.errors)

        data = self.data.copy()
        data["how_many_hackathons"] = "0"
        data["past_hackathon_info"] = ""
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)
        application = form.save()
        application.refresh_from_db()
        self.assertEqual(application.how_many_hackathons, "0")
        self.assertEqual(application.past_hackathon_info, "")

    def test_past_hackathon_info_kept_for_first_hackathon(self):
        data = self.data.copy()
        data["how_many_hackathons"] = "0"
        data["past_hackathon_info"] = "I went to a workshop once"
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)
        self.assertEqual(form.save().past_hackathon_info, "I went to a workshop once")

    def test_past_hackathon_info_not_required_by_field(self):
        """
        The field itself is optional (so the browser does not force first-time
        hackers to fill it in); the requirement is enforced in clean().
        """
        form = ApplicationForm(user=self.user)
        self.assertFalse(form.fields["past_hackathon_info"].required)
        # No HTML "required" attribute on the rendered textarea
        self.assertNotIn("required", str(form["past_hackathon_info"]))
        self.assertTrue(Application._meta.get_field("past_hackathon_info").blank)
        self.assertIn(
            "Only required if you've been to a hackathon before",
            Application._meta.get_field("past_hackathon_info").help_text,
        )

    def test_past_hackathon_info_word_limit_error_not_duplicated(self):
        data = self.data.copy()
        data["how_many_hackathons"] = "2"
        data["past_hackathon_info"] = "word " * 251
        form = self._build_form(data=data)
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors["past_hackathon_info"], ["Please use no more than 250 words."]
        )

    def test_past_hackathon_info_error_with_other_clean_errors(self):
        """
        The conditional requirement is reported even when another clean()
        check fails, so the applicant sees every problem at once.
        """
        data = self.data.copy()
        data["past_hackathon_info"] = ""
        data["pronouns"] = "other"
        data["free_response_pronouns"] = ""
        form = self._build_form(data=data)
        self.assertFalse(form.is_valid())
        self.assertTrue(
            form.has_error("past_hackathon_info", code="past_hackathon_info_required")
        )
        self.assertTrue(
            form.has_error("free_response_pronouns", code="free_response_pronouns")
        )

    def test_past_hackathon_info_not_required_if_how_many_hackathons_missing(self):
        """
        Without an answer to how_many_hackathons, only that field's own
        "This field is required." is reported
        """
        data = self.data.copy()
        del data["how_many_hackathons"]
        data["past_hackathon_info"] = ""
        form = self._build_form(data=data)
        self.assertFalse(form.is_valid())
        self.assertEqual(list(form.errors), ["how_many_hackathons"])

    def test_retired_2026_questions_removed(self):
        for field in (
            "what_past_experience",
            "why_participate",
            "what_technical_experience",
            "one_million_dollars_investment",
        ):
            with self.subTest(field=field):
                with self.assertRaises(FieldDoesNotExist):
                    Application._meta.get_field(field)
                self.assertNotIn(field, ApplicationForm.base_fields)

    def test_written_responses_can_exceed_old_character_limit(self):
        data = self.data.copy()
        data["community_problem"] = "longword " * 200
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)

    def test_phone_number_clean_up(self):
        unclean_to_clean_numbers = ("+1 (123) 246-7890", "11232467890")

        data = self.data.copy()
        data["phone_number"] = unclean_to_clean_numbers[0]
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)
        application = form.save()

        self.assertEqual(application.phone_number, unclean_to_clean_numbers[1])

    def test_graduation_year_validator(self):
        def assert_bad_graduation_year(form):
            self.assertFalse(form.is_valid())
            self.assertIn(
                "Enter a realistic graduation year.", form.errors["graduation_year"]
            )

        year_min = 2000
        year_max = 2035

        data = self.data.copy()
        data["graduation_year"] = year_min - 1
        form = self._build_form(data=data)
        assert_bad_graduation_year(form)

        data["graduation_year"] = year_min
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid())

        # e.g. a first-year student in a 5-year program applying in 2027
        data["graduation_year"] = 2031
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)

        data["graduation_year"] = year_max
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid())

        data["graduation_year"] = year_max + 1
        form = self._build_form(data=data)
        assert_bad_graduation_year(form)

    def test_graduation_year_input(self):
        rendered = str(self._build_form()["graduation_year"])
        self.assertIn('placeholder="YYYY"', rendered)
        self.assertIn('min="2000"', rendered)
        self.assertIn('max="2035"', rendered)

    def test_age_choices_do_not_overlap(self):
        choices = dict(self._build_form().fields["age"].choices)
        self.assertEqual(choices[22], "22")
        self.assertEqual(choices[23], "23+")
        self.assertNotIn("22+", choices.values())

    def test_must_be_18(self):
        self.assertEqual(settings.MINIMUM_AGE, 18)
        choices = dict(self._build_form().fields["age"].choices)
        self.assertNotIn(17, choices)
        self.assertEqual(choices[18], "18")
        # A value left out of the list is still turned away
        form = self._build_form(data={**self.data, "age": "17"})
        self.assertFalse(form.is_valid())
        self.assertIn("age", form.errors)

    def test_free_response_line_breaks_count_once(self):
        """
        Browsers count a line break as one character for maxlength but submit it as
        CRLF, so 200 characters with line breaks must still be accepted
        """
        for field, (question, answers, _) in FOLLOW_UP_QUESTIONS.items():
            with self.subTest(field=field):
                data = {**self.data, question: answers[0]}
                # 200 characters as the browser counts them, 202 as submitted
                data[field] = "a" * 98 + "\r\n" + "b" * 99 + "\r\nc"
                form = self._build_form(data=data)
                self.assertTrue(form.is_valid(), msg=form.errors)
                self.assertEqual(
                    form.cleaned_data[field], "a" * 98 + "\n" + "b" * 99 + "\nc"
                )

                data[field] = "a" * 100 + "\r\n" + "b" * 100
                form = self._build_form(data=data)
                self.assertFalse(form.is_valid())
                self.assertIn(
                    "Ensure this value has at most 200 characters (it has 201).",
                    form.errors[field],
                )

    def test_every_missing_follow_up_is_reported_on_its_field(self):
        data = self.data.copy()
        for field, (question, answers, message) in FOLLOW_UP_QUESTIONS.items():
            data[question] = answers[-1]
            data[field] = ""
        form = self._build_form(data=data)
        self.assertFalse(form.is_valid())
        self.assertEqual(form.non_field_errors(), [])
        for field, (question, answers, message) in FOLLOW_UP_QUESTIONS.items():
            with self.subTest(field=field):
                self.assertEqual(form.errors[field], [message])

    def test_follow_up_ignored_for_other_answers(self):
        """
        A follow-up sent with an answer that doesn't need it (e.g. after changing
        "Other" back) isn't stored
        """
        data = self.data.copy()
        for field in FOLLOW_UP_QUESTIONS:
            data[field] = "Left over"
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)
        application = form.save()
        for field in FOLLOW_UP_QUESTIONS:
            with self.subTest(field=field):
                self.assertEqual(getattr(application, field), "")

    def test_written_response_character_limit(self):
        data = self.data.copy()
        data["community_problem"] = "a" * 3001
        form = self._build_form(data=data)
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors["community_problem"],
            ["Please use no more than 3,000 characters."],
        )

        data["community_problem"] = ("word " * 100 + "\r\n") * 2
        form = self._build_form(data=data)
        self.assertTrue(form.is_valid(), msg=form.errors)
        self.assertNotIn("\r", form.cleaned_data["community_problem"])

    def _assert_resume_rejected(self, **file_kwargs):
        form = self._build_form(files=self._build_files(**file_kwargs))
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Unsupported file type. Allowed file types: PDF.", form.errors["resume"]
        )

    def _assert_resume_accepted(self, **file_kwargs):
        form = self._build_form(files=self._build_files(**file_kwargs))
        self.assertTrue(form.is_valid(), msg=form.errors)

    def test_resume_wrong_type(self):
        self._assert_resume_rejected(
            name="my_resume.jpg", content_type="image/jpeg", content=b"\xff\xd8\xff"
        )

    def test_resume_type_is_not_taken_from_the_browser(self):
        """
        The browser's Content-Type is chosen by the uploader. HTML or SVG "resumes"
        would run as a page on this site when a reviewer opens them.
        """
        html = b"<html><body><script>alert(document.cookie)</script></body></html>"
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'
        self._assert_resume_rejected(name="cv.html", content=html)
        self._assert_resume_rejected(name="cv.svg", content=svg)
        # A PDF extension alone is not enough, nor are the PDF bytes alone
        self._assert_resume_rejected(name="cv.pdf", content=html)
        self._assert_resume_rejected(name="cv.html", content=b"%PDF-1.4 <script>")
        self._assert_resume_rejected(name="cv", content=b"%PDF-1.4")

    def test_resume_accepts_real_pdfs(self):
        # Browsers and operating systems report PDFs with many content types
        for content_type in (
            "application/pdf",
            "application/x-pdf",
            "application/octet-stream",
            "binary/octet-stream",
            "",
        ):
            with self.subTest(content_type=content_type):
                self._assert_resume_accepted(content_type=content_type)

        self._assert_resume_accepted(name="MY_RESUME.PDF")
        # PDF readers allow the header anywhere in the first 1024 bytes
        self._assert_resume_accepted(content=b"\x00" * 1019 + b"%PDF-1.7")
        self._assert_resume_rejected(content=b"\x00" * 1020 + b"%PDF-1.7")

    def test_resume_validator_skips_stored_files(self):
        """
        Saving an application again (e.g. in the admin) validates the stored resume.
        It was checked when uploaded, and must not be opened: it may be missing.
        """
        application = self._apply()
        field = Application._meta.get_field("resume")
        self.assertFalse(application.resume.storage.exists(application.resume.name))
        field.clean(application.resume, application)

    def test_resume_too_big(self):
        # Maximum allowed size is 20 MB. \xa0 is non-breaking space, put there
        # automatically
        for size, error in (
            # Only just over the limit: "Currently 20.0 MB" would be confusing
            (20 * 1024 * 1024 + 1, "File must be no bigger than 20.0\xa0MB."),
            (
                21 * 1024 * 1024,
                "File must be no bigger than 20.0\xa0MB. Currently 21.0\xa0MB.",
            ),
        ):
            with self.subTest(size=size):
                form = self._build_form(files=self._build_files(size=size))
                self.assertFalse(form.is_valid())
                self.assertEqual(form.errors["resume"], [error])

    def test_resume_at_size_limit(self):
        self._assert_resume_accepted(size=20 * 1024 * 1024)

    @patch("registration.forms.is_registration_open")
    def test_registration_has_closed(self, mock_is_registration_open):
        mock_is_registration_open.return_value = False
        form = self._build_form()
        self.assertFalse(form.is_valid())
        self.assertIn("Registration has closed.", form.non_field_errors())


class JoinTeamFormTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.team = Team.objects.create(team_code="AAAAA")

    def test_team_not_found(self):
        form = JoinTeamForm(data={"team_code": "BBBBB"})
        self.assertFalse(form.is_valid())
        self.assertIn("Team BBBBB does not exist.", form.errors["team_code"])

    def test_team_full(self):
        self._make_full_registration_team(self.team)

        form = JoinTeamForm(data={"team_code": self.team.team_code})
        self.assertFalse(form.is_valid())
        self.assertIn(f"Team {self.team.team_code} is full.", form.errors["team_code"])

    def test_team_has_space(self):
        self._apply_as_user(self.user, self.team)
        form = JoinTeamForm(data={"team_code": self.team.team_code})
        self.assertTrue(form.is_valid())

    def test_team_already_reviewed(self):
        """
        Teams are reviewed together, so nobody can join once a member's application
        has been reviewed, even before decisions are sent
        """
        application = self._apply_as_user(self.user, self.team)
        self._review(application=application, decision_sent_date=None)

        form = JoinTeamForm(data={"team_code": self.team.team_code})
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Team AAAAA is no longer taking new members.", form.errors["team_code"]
        )

    def test_team_code_ignores_case_and_spaces(self):
        form = JoinTeamForm(data={"team_code": " aa aAa "})
        self.assertTrue(form.is_valid(), msg=form.errors)
        self.assertEqual(form.cleaned_data["team_code"], "AAAAA")

        form = JoinTeamForm(data={"team_code": "bb bbb"})
        self.assertFalse(form.is_valid())
        self.assertIn("Team BBBBB does not exist.", form.errors["team_code"])

    @patch("registration.forms.is_registration_open")
    def test_registration_has_closed(self, mock_is_registration_open):
        mock_is_registration_open.return_value = False
        self._apply_as_user(self.user, self.team)
        form = JoinTeamForm(data={"team_code": self.team.team_code})
        self.assertFalse(form.is_valid())
        self.assertIn(
            "You cannot change teams after registration has closed.",
            form.non_field_errors(),
        )
