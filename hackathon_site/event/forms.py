import re

from django import forms
from django.contrib.admin.forms import (
    AdminAuthenticationForm as _AdminAuthenticationForm,
)
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    PasswordChangeForm as _PasswordChangeForm,
    PasswordResetForm as _PasswordResetForm,
    SetPasswordForm as _SetPasswordForm,
    AuthenticationForm as _AuthenticationForm,
)
from django.utils.translation import gettext_lazy as _

from event.models import InterestSubmission
from hackathon_site.throttling import (
    FAILED_LOGINS,
    LimitFailedLoginsMixin,
    PASSWORD_RESET_EMAILS,
)
from hackathon_site.utils import is_registration_open
from registration.validators import is_valid_person_name, normalize_person_name

User = get_user_model()


class PasswordChangeForm(_PasswordChangeForm):
    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        self.error_css_class = "invalid"
        self.label_suffix = ""


class PasswordResetForm(_PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.error_css_class = "invalid"
        self.label_suffix = ""

    def save(self, *args, **kwargs):
        # Limit the emails anyone can make us send to an address. The page looks
        # the same whether or not an email was sent, so a request over the limit
        # is just dropped.
        email = self.cleaned_data["email"]
        if PASSWORD_RESET_EMAILS.is_blocked(email):
            return
        PASSWORD_RESET_EMAILS.add_attempt(email)
        super().save(*args, **kwargs)


class SetPasswordForm(_SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.error_css_class = "invalid"
        self.label_suffix = ""

    def save(self, *args, **kwargs):
        user = super().save(*args, **kwargs)
        # Resetting the password proves the account is theirs, so someone blocked
        # by failed logins (maybe someone else's) can log in straight away
        FAILED_LOGINS.clear(user.get_username())
        FAILED_LOGINS.clear(user.email)
        return user


class AuthenticationForm(LimitFailedLoginsMixin, _AuthenticationForm):
    error_messages = {
        **_AuthenticationForm.error_messages,
        # The default names the username field and says it may be case-sensitive,
        # but people log in with their email, in any case
        "invalid_login": _("Please enter a correct email and password."),
        "inactive": _(
            "Your account hasn't been activated yet. Please click the link in the "
            "activation email we sent you (check your junk folder)."
        ),
        "inactive_sign_up_again": _(
            "If the link has expired, you can sign up again with the same email."
        ),
    }

    def clean_username(self):
        return self.cleaned_data["username"].lower()

    def clean(self):
        try:
            return super().clean()
        except forms.ValidationError as error:
            if error.code == "invalid_login" and self._is_unactivated_signup():
                message = str(self.error_messages["inactive"])
                # Signing up again only works while applications are open
                if is_registration_open():
                    message += " " + str(self.error_messages["inactive_sign_up_again"])
                raise forms.ValidationError(message, code="inactive")
            raise

    def _is_unactivated_signup(self):
        """
        Whether the login failed only because the account was never activated. Only
        someone with the right password is told, like a successful login would.
        """
        password = self.cleaned_data.get("password")
        user = User.objects.filter(
            username=self.cleaned_data.get("username"),
            is_active=False,
            last_login__isnull=True,
        ).first()
        return bool(password) and user is not None and user.check_password(password)


class AdminAuthenticationForm(LimitFailedLoginsMixin, _AdminAuthenticationForm):
    pass


class InterestForm(forms.ModelForm):
    """Public, ungated MLH interest form shown on the landing page.

    Modelled on registration.forms.ApplicationForm so the MLH-required fields,
    formats, and the two mandatory checkboxes behave identically.
    """

    error_css_class = "invalid"

    class Meta:
        model = InterestSubmission
        fields = [
            "first_name",
            "last_name",
            "email",
            "age",
            "phone_number",
            "school",
            "study_level",
            "country",
            "conduct_agree",
            "logistics_agree",
            "email_agree",
        ]
        widgets = {
            "school": forms.TextInput(
                attrs={
                    # Searched by event/js/school-search.js; any school can be typed
                    "data-school-search": True,
                    "autocomplete": "organization",
                    "placeholder": "Start typing to search",
                }
            ),
            "phone_number": forms.TextInput(attrs={"placeholder": "+1 (123) 456-7890"}),
        }
        # email_agree is BooleanField(null=True) on the model, which Django turns into
        # a Yes/No/Unknown select that saves a ticked checkbox ("on") as NULL. As a
        # checkbox field, ticked saves True and unticked saves False.
        field_classes = {"email_agree": forms.BooleanField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        self.fields["conduct_agree"].required = True
        self.fields["logistics_agree"].required = True

    def clean_email(self):
        # Lowercased like sign-up emails, so the same person isn't stored twice
        return self.cleaned_data["email"].lower()

    def _clean_name(self, field):
        # The same rule as sign up (registration.forms.SignUpForm). It also keeps
        # spreadsheet formulas out of the exports.
        name = normalize_person_name(self.cleaned_data[field])
        if not is_valid_person_name(name):
            raise forms.ValidationError(
                _(
                    "Please enter a valid name (letters, spaces, hyphens, apostrophes "
                    "and periods only)."
                ),
                code=f"invalid_{field}",
            )
        return name

    def clean_first_name(self):
        return self._clean_name("first_name")

    def clean_last_name(self):
        return self._clean_name("last_name")

    def save(self, commit=True):
        self.instance = super().save(commit=False)
        self.instance.phone_number = re.sub("[^0-9]", "", self.instance.phone_number)
        if commit:
            self.instance.save()
        return self.instance
