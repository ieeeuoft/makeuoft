from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import IntegrityError, transaction
from django.http import HttpResponseBadRequest, FileResponse, Http404
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse_lazy
from django.utils._os import safe_join
from django.views.generic.base import View, TemplateView
from django.views.generic.edit import CreateView
from django_registration.backends.activation.views import (
    RegistrationView,
    ActivationView as _ActivationView,
)

from hackathon_site.utils import is_registration_open
from registration.forms import SignUpForm, ApplicationForm, expired_signups
from registration.models import Application, Team as RegistrationTeam, User
from event.models import Team as EventTeam, Profile


def _now():
    return datetime.now().replace(tzinfo=settings.TZ_INFO)


class SignUpView(RegistrationView):
    template_name = "registration/signup.html"
    form_class = SignUpForm
    email_subject_template = "registration/emails/activation_email_subject.txt"
    email_body_template = "registration/emails/activation_email_body.txt"
    html_email_body_template = "registration/emails/activation_email_body.html"
    success_url = reverse_lazy("registration:signup_complete")
    disallowed_url = reverse_lazy("registration:signup_closed")

    def registration_allowed(self):
        return is_registration_open()

    def form_valid(self, form):
        try:
            # A savepoint, so the request's transaction is still usable afterwards
            with transaction.atomic():
                return super().form_valid(form)
        except IntegrityError:
            if not User.objects.filter(username=form.cleaned_data["email"]).exists():
                raise
            # The form was submitted twice (e.g. a double click), and the other
            # request created the account and sent the activation email
            return redirect(self.success_url)

    def create_inactive_user(self, form):
        # Replace an earlier sign-up for this email whose activation link expired
        expired_signups(form.cleaned_data["email"]).delete()
        return super().create_inactive_user(form)

    def send_activation_email(self, user):
        """
        Send the activation email. The activation key is the username,
        signed using TimestampSigner.

        This function is nearly identical to django_registration's
        ``send_activation_email``. However, the latter only renders messages in
        plain text.

        The view must define an ``email_body_template``. If the view also sets
        an ``html_email_body_template``, the former will be sent as a plaintext
        alternative in the message and the latter as an html alternative. If
        ``html_email_body_template`` is not set (or None), the message will be sent
        with ``email_body_template`` as both plaintext and html alternatives.
        """

        activation_key = self.get_activation_key(user)
        context = self.get_email_context(activation_key)
        context["user"] = user
        subject = render_to_string(
            template_name=self.email_subject_template,
            context=context,
            request=self.request,
        )
        # Force subject to a single line to avoid header-injection
        # issues.
        subject = "".join(subject.splitlines())

        plain_message = render_to_string(
            template_name=self.email_body_template,
            context=context,
            request=self.request,
        )
        if getattr(self, "html_email_body_template", None):
            html_message = render_to_string(
                template_name=self.html_email_body_template,
                context=context,
                request=self.request,
            )
        else:
            html_message = plain_message

        user.email_user(
            subject,
            plain_message,
            settings.DEFAULT_FROM_EMAIL,
            html_message=html_message,
        )

    def dispatch(self, request, *args, **kwargs):
        # Someone logged in already has an account: don't create a second one
        if request.user.is_authenticated:
            return redirect(reverse_lazy("event:dashboard"))

        return super().dispatch(request, *args, **kwargs)


class SignUpClosedView(TemplateView):
    template_name = "registration/signup_closed.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "registration_close_date": settings.REGISTRATION_CLOSE_DATE,
                "registration_open_date": settings.REGISTRATION_OPEN_DATE,
                "now": _now,
            }
        )
        return context


class ActivationView(_ActivationView):
    success_url = reverse_lazy("event:login")
    # This page only gets rendered if something went wrong, otherwise
    # the user is redirected
    template_name = "registration/activation_failed.html"


class ApplicationView(LoginRequiredMixin, CreateView):
    form_class = ApplicationForm
    template_name = "registration/application.html"
    success_url = reverse_lazy("event:dashboard")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def dispatch(self, request, *args, **kwargs):
        if hasattr(request.user, "application"):
            return redirect(reverse_lazy("event:dashboard"))

        if not is_registration_open():
            return redirect(reverse_lazy("event:dashboard"))

        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            # A savepoint, so the request's transaction is still usable afterwards
            with transaction.atomic():
                return super().form_valid(form)
        except IntegrityError:
            if not Application.objects.filter(user=self.request.user).exists():
                raise
            # The application was submitted twice (e.g. a double click), and the
            # other request saved it. Remove the resume this one stored for nothing.
            resume = form.instance.resume
            if resume and resume._committed:
                resume.storage.delete(resume.name)
            return redirect(self.success_url)


class LeaveTeamView(LoginRequiredMixin, View):
    """
    POSTing to this page will remove a user from their team for registration.

    There is deliberately no GET: changing teams needs the CSRF token of a POST,
    so a link or redirect from another site can't take someone off their team.
    """

    def _refuse(self, request, message):
        # Back to the dashboard, which shows the message and the current team
        messages.error(request, message)
        return redirect(reverse_lazy("event:dashboard"))

    @transaction.atomic
    def leave_team(self, request):
        if not is_registration_open():
            return self._refuse(
                request, "You cannot change teams after registration has closed."
            )

        if not hasattr(request.user, "application"):
            return self._refuse(request, "You have not submitted an application.")

        # Applications are reviewed with their team, so like the dashboard's join
        # form, leaving is closed once the application has been reviewed
        if hasattr(request.user.application, "review"):
            return self._refuse(
                request,
                "You cannot change teams after your application has been reviewed.",
            )

        application = self.request.user.application
        # Lock the team until this transaction commits, so it can't be deleted
        # below while someone else is joining it (see DashboardView.form_valid)
        team = RegistrationTeam.objects.select_for_update().get(pk=application.team_id)

        # Leaving a team automatically puts them on a new team
        application.team = RegistrationTeam.objects.create()
        application.save()

        # Delete the team if it is empty
        if not team.applications.exists():
            team.delete()

        return redirect(reverse_lazy("event:dashboard"))

    def post(self, request, *args, **kwargs):
        return self.leave_team(request)


class ResumeView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "registration.view_application"

    def get(self, request, *args, **kwargs):
        """
        Return requested resume, if found. Requires registration.view_application
        permissions.

        This is pretty much a simplified version of Django's static file serve
        view: https://github.com/django/django/blob/stable/3.1.x/django/views/static.py#L19.

        User-uploaded files that don't require a permissions check should be served
        from a regular web server.
        """

        filepath = Path(
            safe_join(
                settings.MEDIA_ROOT, "applications", "resumes", kwargs["filename"]
            )
        )

        if not filepath.is_file():
            raise Http404()

        # Resumes must be PDFs. Never let the file name pick another type (an uploaded
        # .html or .svg file would run as a page on this site, in a reviewer's
        # session); any other file from before uploads were checked is downloaded.
        if filepath.suffix.lower() == ".pdf":
            return FileResponse(filepath.open("rb"), content_type="application/pdf")
        return FileResponse(
            filepath.open("rb"),
            as_attachment=True,
            content_type="application/octet-stream",
        )


class RSVPView(LoginRequiredMixin, View):
    """
    This page checks if the RSVP deadline has passed and then does one of
    the following:
        1. If the deadline has passed, redirect to the dashboard
        2. Otherwise if their decision was a 'yes', we note that and
            create a profile for them
        3. Otherwise if their decision was a 'no', we note that and remove
            their profile and team if they had one.

    Finally we redirect to the dashboard.
    """

    def get(self, request, *args, **kwargs):
        decision = kwargs["rsvp"]

        # Check for nulls
        user = self.request.user
        if not hasattr(user, "application"):
            return HttpResponseBadRequest(
                "You have not submitted an application.".encode(encoding="utf-8")
            )

        application = user.application
        if not hasattr(application, "review"):
            return HttpResponseBadRequest(
                "Your application has not yet been reviewed.".encode(encoding="utf-8")
            )

        review = application.review
        if not review.status == "Accepted":
            return HttpResponseBadRequest(
                "You cannot RSVP since your application has not yet been accepted.".encode(
                    encoding="utf-8"
                )
            )

        # Check if RSVP deadline has passed
        if _now().date() > review.decision_sent_date + timedelta(
            days=settings.RSVP_DAYS
        ):
            return redirect(reverse_lazy("event:dashboard"))

        # Check decision
        else:
            if decision == "yes" and not application.rsvp:
                application.rsvp = True
                application.save()

                # TODO: decide whether to create profile when rsvp
                # profile = Profile(user=user, team=EventTeam.objects.create())
                # profile.save()

            elif decision == "no" and (application.rsvp or application.rsvp is None):
                application.rsvp = False
                application.save()

                # Delete the profile
                if hasattr(request.user, "profile"):
                    # Get team ID before deleting profile (in case signal deletes it)
                    team_id = user.profile.team_id
                    user.profile.delete()

                    # Delete the team if it is empty (only if it still exists and has a valid ID)
                    # Note: The signal may have already deleted it, so we need to check
                    if team_id:
                        try:
                            team = EventTeam.objects.get(pk=team_id)
                            if not team.profiles.exists():
                                team.delete()
                        except EventTeam.DoesNotExist:
                            # Team was already deleted by the signal, which is fine
                            pass

        return redirect(reverse_lazy("event:dashboard"))
