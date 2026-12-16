from datetime import timedelta
from dateutil.relativedelta import relativedelta
import re
import unicodedata

from captcha.fields import ReCaptchaField
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.validators import validate_email
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_registration import validators
from django.conf import settings

from hackathon_site.throttling import FAILED_TEAM_JOINS, TOO_MANY_TEAM_JOINS_MESSAGE
from hackathon_site.utils import is_registration_open, is_hackathon_happening
from registration.models import (
    Application,
    MAX_GRADUATION_YEAR,
    MIN_GRADUATION_YEAR,
    Team,
    User,
)
from registration.validators import is_valid_person_name, normalize_person_name
from registration.widgets import MaterialFileInput
from review.models import Review

MAX_NAME_LENGTH = 50
MAX_WRITTEN_RESPONSE_WORDS = 250
WRITTEN_RESPONSE_FIELDS = (
    "past_hackathon_info",
    "community_problem",
    "proud_project",
    "deadline_plan",
)


def validate_written_response_length(value):
    if len(value.split()) > MAX_WRITTEN_RESPONSE_WORDS:
        raise forms.ValidationError(
            _("Please use no more than 250 words."), code="too_many_words"
        )


# An account's activation link is its username, signed when the account is created,
# and expires after ACCOUNT_ACTIVATION_DAYS. A new account for the same email gets the
# same username, so it may only replace the old one once the old link has expired:
# the margin covers the time between creating an account and signing its link.
ACTIVATION_LINK_MARGIN = timedelta(minutes=10)


def expired_signups(email):
    """
    Accounts for this email that were never activated and whose activation link has
    expired. They no longer hold the email: signing up again replaces them, so someone
    who missed the activation email isn't locked out. Staff accounts are never
    sign-ups, so they are never replaced.
    """
    cutoff = (
        timezone.now()
        - timedelta(days=settings.ACCOUNT_ACTIVATION_DAYS)
        - ACTIVATION_LINK_MARGIN
    )
    return User.objects.filter(
        Q(email__iexact=email) | Q(username__iexact=email),
        is_active=False,
        is_staff=False,
        is_superuser=False,
        last_login__isnull=True,
        date_joined__lt=cutoff,
    )


class AvailableEmailValidator(validators.CaseInsensitiveUnique):
    """
    The email must not be used by another account (as its email or username), except
    by an expired sign-up, which SignUpView replaces.
    """

    def __init__(self):
        super().__init__(User, User.get_email_field_name(), "This email is unavailable")

    def __call__(self, value):
        if not isinstance(value, str):
            return
        value = unicodedata.normalize("NFKC", value).casefold()
        taken = User.objects.filter(
            Q(email__iexact=value) | Q(username__iexact=value)
        ).exclude(pk__in=expired_signups(value))
        if taken.exists():
            raise forms.ValidationError(self.error_message, code="unique")


class StricterEmailValidator(validators.HTML5EmailValidator):
    """
    The browser's (HTML5) email check, on top of Django's own. Both say "Enter a
    valid email address.", so only check once Django's has passed: an invalid
    email isn't reported twice.
    """

    def __call__(self, value):
        try:
            validate_email(value)
        except forms.ValidationError:
            return
        super().__call__(value)


class NewlineNormalizedCharField(forms.CharField):
    """
    Browsers count a line break as one character for a textarea's maxlength, but
    submit it as two (CRLF). Store line breaks as LF so text the browser allowed
    also passes the server's max_length check.
    """

    def to_python(self, value):
        value = super().to_python(value)
        if value:
            value = value.replace("\r\n", "\n")
        return value


class SignUpForm(UserCreationForm):
    """
    Form for registering a new user account.

    Similar to django_registration's ``RegistrationForm``, but doesn't
    require a username field. Instead, email is a required field, and
    username is automatically set to be the email. This is ultimately
    simpler than creating a custom user model to use email as username.
    """

    captcha = ReCaptchaField(label="")
    error_css_class = "invalid"

    class Meta(UserCreationForm.Meta):
        fields = [
            User.get_email_field_name(),
            "first_name",
            "last_name",
            "password1",
            "password2",
        ]
        labels = {
            User.get_email_field_name(): _("Email"),
            "first_name": _("First name"),
            "last_name": _("Last name"),
            "password1": _("Password"),
            "password2": _("Confirm password"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        email_field = User.get_email_field_name()
        self.fields[email_field].validators.extend(
            (
                StricterEmailValidator(),
                validators.validate_confusables_email,
                AvailableEmailValidator(),
            )
        )
        self.label_suffix = ""

        # This overrides the default labels set by UserCreationForm
        for field, label in self._meta.labels.items():
            self.fields[field].label = label

        for field in self._meta.fields:
            self.fields[field].required = True

        # Let the browser enforce the same limit as _clean_name
        for field in ("first_name", "last_name"):
            self.fields[field].widget.attrs["maxlength"] = str(MAX_NAME_LENGTH)

    def clean_email(self):
        return self.cleaned_data["email"].lower()

    def _clean_name(self, field):
        name = normalize_person_name(self.cleaned_data[field])

        if not is_valid_person_name(name):
            raise forms.ValidationError(
                _(
                    "Please enter a valid name (letters, spaces, hyphens, apostrophes "
                    "and periods only)."
                ),
                code=f"invalid_{field}",
            )

        if len(name) > MAX_NAME_LENGTH:
            raise forms.ValidationError(
                _("This input seems too long to be a name, please enter a valid name"),
                code=f"{field}_too_long",
            )
        return name

    def clean_first_name(self):
        return self._clean_name("first_name")

    def clean_last_name(self):
        return self._clean_name("last_name")

    def save(self, commit=True):
        """
        Set the user's username to their email when saving

        This is much simpler than the alternative of creating a
        custom user model without a username field, but a caveat
        nonetheless.
        """

        user = super().save(commit=False)
        user.username = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class ApplicationForm(forms.ModelForm):
    error_css_class = "invalid"

    class Meta:
        model = Application
        fields = [
            "age",
            "pronouns",
            "free_response_pronouns",
            "gender",
            "free_response_gender",
            # "ethnicity",
            "phone_number",
            "city",
            "country",
            "tshirt_size",
            "dietary_restrictions",
            "free_response_dietary_restrictions",
            "under_represented_group",
            "sexual_identity",
            "free_response_sexual_identity",
            "highest_formal_education",
            "free_response_highest_formal_education",
            "school",
            "study_level",
            "graduation_year",
            "program",
            "resume",
            "linkedin",
            "github",
            "devpost",
            "how_many_hackathons",
            "past_hackathon_info",
            "community_problem",
            "proud_project",
            "deadline_plan",
            "discovery_method",
            "conduct_agree",
            "logistics_agree",
            "email_agree",
            "resume_sharing",
        ]
        widgets = {
            "school": forms.TextInput(
                attrs={"list": "schools", "autocomplete": "organization"}
            ),
            "resume": MaterialFileInput(),
            "free_response_pronouns": forms.Textarea(attrs={"data-length": 200}),
            "free_response_gender": forms.Textarea(attrs={"data-length": 200}),
            "free_response_sexual_identity": forms.Textarea(attrs={"data-length": 200}),
            "free_response_dietary_restrictions": forms.Textarea(
                attrs={"data-length": 200}
            ),
            "free_response_highest_formal_education": forms.Textarea(
                attrs={"data-length": 200}
            ),
            "past_hackathon_info": forms.Textarea(
                attrs={
                    "placeholder": "Insert past hackathon description here...",
                    "data-max-words": MAX_WRITTEN_RESPONSE_WORDS,
                }
            ),
            "community_problem": forms.Textarea(
                attrs={
                    "placeholder": "I would use technology to solve...",
                    "data-max-words": MAX_WRITTEN_RESPONSE_WORDS,
                }
            ),
            "proud_project": forms.Textarea(
                attrs={
                    "placeholder": "One project I was especially proud of was...",
                    "data-max-words": MAX_WRITTEN_RESPONSE_WORDS,
                }
            ),
            "deadline_plan": forms.Textarea(
                attrs={
                    "placeholder": "My plan would be...",
                    "data-max-words": MAX_WRITTEN_RESPONSE_WORDS,
                }
            ),
            "phone_number": forms.TextInput(attrs={"placeholder": "+1 (123) 456-7890"}),
            "graduation_year": forms.NumberInput(
                attrs={
                    "placeholder": "YYYY",
                    "min": MIN_GRADUATION_YEAR,
                    "max": MAX_GRADUATION_YEAR,
                }
            ),
        }
        field_classes = {
            # These are BooleanField(null=True) on the model, which Django turns into
            # a Yes/No/Unknown select that saves a ticked checkbox ("on") as NULL.
            # As checkbox fields, ticked saves True and unticked saves False.
            "email_agree": forms.BooleanField,
            "resume_sharing": forms.BooleanField,
            **{
                field: NewlineNormalizedCharField
                for field in (
                    "free_response_pronouns",
                    "free_response_gender",
                    "free_response_dietary_restrictions",
                    "free_response_sexual_identity",
                    "free_response_highest_formal_education",
                )
            },
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        self.fields["tshirt_size"].label = _("T-shirt size")
        self.fields["program"].help_text = _("Program or major")
        self.fields["linkedin"].help_text = _("LinkedIn profile (optional)")
        self.fields["github"].help_text = _("GitHub profile (optional)")
        self.fields["devpost"].help_text = _("Devpost profile (optional)")
        self.fields["conduct_agree"].required = True
        self.fields["logistics_agree"].required = True
        for field_name in WRITTEN_RESPONSE_FIELDS:
            self.fields[field_name].validators.append(validate_written_response_length)

    def clean(self):
        if not is_registration_open():
            raise forms.ValidationError(
                _("Registration has closed."), code="registration_closed"
            )

        cleaned_data = super().clean()
        if hasattr(self.user, "application"):
            raise forms.ValidationError(
                _("User has already submitted an application."), code="invalid"
            )
        # Adds a field error instead of raising, so it goes before the checks
        # below that raise: the applicant then sees every problem at once
        self.handle_past_hackathon_info()
        self.clean_age()
        self.handle_free_response_pronouns()
        self.handle_free_response_gender()
        self.handle_free_response_sexual_identity()
        self.handle_free_response_dietary_restrictions()
        self.handle_highest_formal_education()
        return cleaned_data

    def clean_age(self):
        user_age = self.cleaned_data.get("age")
        if user_age is None:
            return user_age
        if user_age < settings.MINIMUM_AGE:
            raise forms.ValidationError(
                _(f"You must be {settings.MINIMUM_AGE} to participate."),
                code="user_is_too_young_to_participate",
            )
        return user_age

    def handle_past_hackathon_info(self):
        """
        Past hackathon details are only required from applicants who have been
        to at least one hackathon. First-time hackers may leave the field blank.
        """
        if "past_hackathon_info" not in self.cleaned_data:
            # The field already failed its own validation (e.g. the word limit)
            return
        how_many_hackathons = self.cleaned_data.get("how_many_hackathons")
        if how_many_hackathons in (None, "", "0"):
            # Either a first-time hacker, or how_many_hackathons is missing and
            # already reports its own error
            return
        if not self.cleaned_data["past_hackathon_info"]:
            self.add_error(
                "past_hackathon_info",
                forms.ValidationError(
                    _(
                        "Since you've been to a hackathon before, please tell us about "
                        "your past hackathon experience."
                    ),
                    code="past_hackathon_info_required",
                ),
            )

    def handle_free_response_pronouns(self):
        user_pronouns = self.cleaned_data.get("pronouns")
        user_free_response_pronouns = self.cleaned_data.get("free_response_pronouns")
        if user_pronouns == "other" and not user_free_response_pronouns:
            raise forms.ValidationError(
                _(
                    "Since you've selected 'Other' for pronouns, please state what pronouns you go by."
                ),
                code="free_response_pronouns",
            )

    def handle_free_response_gender(self):
        user_gender = self.cleaned_data.get("gender")
        user_free_response_gender = self.cleaned_data.get("free_response_gender")
        if user_gender == "prefer-to-self-describe" and not user_free_response_gender:
            raise forms.ValidationError(
                _(
                    "Since you've selected 'Prefer to Self Describe' for gender, please state how you would like to be addressed"
                ),
                code="free_response_gender",
            )

    def handle_free_response_dietary_restrictions(self):
        user_dietary_restrictions = self.cleaned_data.get("dietary_restrictions")
        user_free_response_dietary_restrictions = self.cleaned_data.get(
            "free_response_dietary_restrictions"
        )
        if (
            user_dietary_restrictions == "allergies"
            or user_dietary_restrictions == "other"
        ) and not user_free_response_dietary_restrictions:
            raise forms.ValidationError(
                _("Please provide more information about your dietary restrictions."),
                code="free_response_dietary_restrictions",
            )

    def handle_free_response_sexual_identity(self):
        user_sexual_identity = self.cleaned_data.get("sexual_identity")
        user_free_response_sexual_identity = self.cleaned_data.get(
            "free_response_sexual_identity"
        )
        if (
            user_sexual_identity == "different-identity"
            and not user_free_response_sexual_identity
        ):
            raise forms.ValidationError(
                _(
                    "You've selected 'Different Identity', please state how you would like to identify yourself"
                ),
                code="free_response_sexual_identity",
            )

    def handle_highest_formal_education(self):
        user_highest_formal_education = self.cleaned_data.get(
            "highest_formal_education"
        )
        user_free_response_highest_formal_education = self.cleaned_data.get(
            "free_response_highest_formal_education"
        )
        if (
            user_highest_formal_education == "other"
            and not user_free_response_highest_formal_education
        ):
            raise forms.ValidationError(
                _(
                    "You've selected 'Other' for highest formal education, please elaborate in the corresponding field."
                ),
                code="free_response_highest_formal_education",
            )

    def save(self, commit=True):
        self.instance = super().save(commit=False)
        team = Team.objects.create()

        self.instance.user = self.user
        self.instance.team = team
        self.instance.phone_number = re.sub("[^0-9]", "", self.instance.phone_number)

        if commit:
            self.instance.save()
            self.save_m2m()

        return self.instance


def team_is_reviewed(team):
    """
    Teams are reviewed together. Once any member's application has been reviewed,
    nobody new may join, or they would get the team's decision without review.
    """
    return team.applications.filter(review__isnull=False).exists()


def team_closed_message(team_code):
    return f"Team {team_code} is no longer taking new members."


class JoinTeamForm(forms.Form):
    team_code = forms.CharField()

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        self.error_css_class = "invalid"
        # The person joining. Their wrong codes are limited, so codes can't be
        # guessed to join other teams or see who is on them.
        self.user = user

    def clean(self):
        if not is_registration_open():
            raise forms.ValidationError(
                _("You cannot change teams after registration has closed."),
                code="registration_closed",
            )

        return super().clean()

    def clean_team_code(self):
        # Codes are generated in upper case, but people share them by word of mouth
        # or retype them on a phone, so ignore case and spaces
        team_code = "".join(self.cleaned_data["team_code"].split()).upper()

        if self.user is not None and FAILED_TEAM_JOINS.is_blocked(self.user.pk):
            raise forms.ValidationError(
                TOO_MANY_TEAM_JOINS_MESSAGE, code="too_many_attempts"
            )

        try:
            team = Team.objects.get(team_code=team_code)
        except Team.DoesNotExist:
            self._add_failed_attempt()
            raise forms.ValidationError(_(f"Team {team_code} does not exist."))

        if team.applications.count() >= Team.MAX_MEMBERS:
            self._add_failed_attempt()
            raise forms.ValidationError(_(f"Team {team_code} is full."))

        if team_is_reviewed(team):
            self._add_failed_attempt()
            raise forms.ValidationError(team_closed_message(team_code))

        return team_code

    def _add_failed_attempt(self):
        if self.user is not None:
            FAILED_TEAM_JOINS.add_attempt(self.user.pk)


class SignInForm(forms.Form):
    email = forms.EmailField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        self.error_css_class = "invalid"

    def clean(self):
        if not is_hackathon_happening():
            raise forms.ValidationError(
                _("You cannot sign in outside of the hackathon period."),
                code="invalid_sign_in_time",
            )

        return super().clean()

    def clean_email(self):
        email = self.cleaned_data["email"]

        try:
            user = User.objects.get(email__exact=email)
            application = Application.objects.get(user__exact=user)
            review = Review.objects.get(application__exact=application)
            if review.status == "Accepted":
                if settings.RSVP and application.rsvp is None:
                    raise forms.ValidationError(
                        _(f"User {email} has not RSVP'd to the hackathon")
                    )
            else:
                raise forms.ValidationError(
                    _(
                        f"User {email} has not been Accepted to attend {settings.HACKATHON_NAME}"
                    )
                )
        except User.DoesNotExist:
            raise forms.ValidationError(_(f"User {email} does not exist."))
        except Application.DoesNotExist:
            raise forms.ValidationError(
                _(f"User {email} has not applied to {settings.HACKATHON_NAME}")
            )
        except Exception as e:
            raise e

        return email


class SignInForm(forms.Form):
    email = forms.EmailField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        self.error_css_class = "invalid"

    def clean(self):
        if not is_hackathon_happening():
            raise forms.ValidationError(
                _("You cannot sign in outside of the hackathon period."),
                code="invalid_sign_in_time",
            )

        return super().clean()

    def clean_email(self):
        email = self.cleaned_data["email"]

        try:
            user = User.objects.get(email__exact=email)
            application = Application.objects.get(user__exact=user)
            review = Review.objects.get(application__exact=application)
            if review.status == "Accepted":
                if settings.RSVP and application.rsvp is None:
                    raise forms.ValidationError(
                        _(f"User {email} has not RSVP'd to the hackathon")
                    )
            else:
                raise forms.ValidationError(
                    _(
                        f"User {email} has not been Accepted to attend {settings.HACKATHON_NAME}"
                    )
                )
        except User.DoesNotExist:
            raise forms.ValidationError(_(f"User {email} does not exist."))
        except Application.DoesNotExist:
            raise forms.ValidationError(
                _(f"User {email} has not applied to {settings.HACKATHON_NAME}")
            )
        except Exception as e:
            raise e

        return email
