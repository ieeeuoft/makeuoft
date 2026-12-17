from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import transaction
from django.db.models import Q
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic.base import TemplateView
from django.views.generic.edit import FormView

from django.conf import settings
from django_filters import rest_framework as filters

from rest_framework import generics, mixins
from rest_framework.filters import SearchFilter

from pprint import pprint
from hackathon_site.utils import (
    is_registration_open,
    is_registration_upcoming,
    is_hackathon_happening,
    NoEventOccurringException,
    get_curr_sign_in_time,
    strftime,
)
from event.forms import InterestForm
from registration.forms import (
    JoinTeamForm,
    SignInForm,
    team_closed_message,
    team_is_reviewed,
)
from registration.models import Team as RegistrationTeam, User, Application

from event.models import Team as EventTeam, InterestSubmission, UserActivity
from event.serializers import TeamSerializer
from event.api_filters import TeamFilter
from event.permissions import FullDjangoModelPermissions


def _now():
    return datetime.now().replace(tzinfo=settings.TZ_INFO)


def _registration_context():
    """
    The registration state and dates for templates. The jinja2 globals with the same
    names are set once at import, so pass them again for each request: that way
    @patch and @override_settings in tests are reflected in the templates.
    """
    return {
        "is_registration_open": is_registration_open,
        "is_registration_upcoming": is_registration_upcoming,
        "registration_open_date": settings.REGISTRATION_OPEN_DATE,
        "registration_close_date": settings.REGISTRATION_CLOSE_DATE,
        "minimum_age": settings.MINIMUM_AGE,
    }


class IndexView(FormView):
    template_name = "event/landing.html"
    form_class = InterestForm
    success_url = reverse_lazy("event:index")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(_registration_context())
        context["user"] = self.request.user
        context["application"] = getattr(self.request.user, "application", None)
        return context

    def post(self, request, *args, **kwargs):
        # Interest submissions are only collected before applications open. A
        # submission that arrives later (e.g. from a page loaded before the opening
        # date) is not saved.
        if not is_registration_upcoming():
            if is_registration_open():
                messages.info(
                    request,
                    f"Applications for {settings.HACKATHON_NAME} 2027 are now open! "
                    "Please apply instead of registering your interest.",
                )
                # Signed-in users are sent back to the landing page, since the
                # sign up page redirects them to the dashboard
                if request.user.is_authenticated:
                    return redirect("event:index")
                return redirect("registration:signup")

            messages.info(
                request,
                "Your interest registration was not saved because applications "
                f"for {settings.HACKATHON_NAME} 2027 have closed.",
            )
            return redirect("event:index")

        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        # Keep one submission per email (the form lowercases it). An existing one is
        # neither changed nor revealed: the form is public, so anyone can enter
        # anyone's email.
        if not InterestSubmission.objects.filter(
            email__iexact=form.cleaned_data["email"]
        ).exists():
            form.save()
        messages.success(
            self.request,
            "Thanks! We've recorded your interest and will email you when "
            "registration opens.",
        )
        return super().form_valid(form)


class DashboardView(LoginRequiredMixin, FormView):
    # Form submits should take the user back to the dashboard
    success_url = reverse_lazy("event:dashboard")

    def get_template_names(self):
        if self.request.user.is_staff:
            return "event/dashboard_admin.html"
        return "event/dashboard_base.html"

    def get_form(self, form_class=None):
        """
        The dashboard can have different forms, but not at the same time:
        - When no application has been submitted, no form.
        - Once an application has been submitted and registration is open, the JoinTeamForm.
        - Once the application has been reviewed and accepted, no form, but will show buttons
            to RSVP Yes or RSVP No
        - Once the application has been reviewed and rejected, no form.
        """

        if form_class is not None:
            return form_class(**self.get_form_kwargs())

        if not hasattr(self.request.user, "application"):
            return None

        if hasattr(self.request.user.application, "review"):
            return None

        if is_registration_open():
            return JoinTeamForm(user=self.request.user, **self.get_form_kwargs())

        return None

    def form_valid(self, form):
        """
        As above, what form we're dealing with depends on the user's progress through
        the application cycle.
        """

        if isinstance(form, JoinTeamForm):
            application = self.request.user.application
            old_team = application.team
            team_code = form.cleaned_data["team_code"]

            # JoinTeamForm checked the team before anything was locked, so another
            # request may have filled or deleted it since. post() runs in a
            # transaction: lock the new and old teams until it commits (in primary key
            # order, so two requests can't deadlock) and check again.
            locked_teams = list(
                RegistrationTeam.objects.select_for_update()
                .filter(Q(team_code=team_code) | Q(pk=old_team.pk))
                .order_by("pk")
            )
            new_team = next(
                (team for team in locked_teams if team.team_code == team_code), None
            )
            if new_team is None:
                form.add_error("team_code", f"Team {team_code} does not exist.")
                return self.form_invalid(form)

            other_members = new_team.applications.exclude(pk=application.pk)
            if other_members.count() >= RegistrationTeam.MAX_MEMBERS:
                form.add_error("team_code", f"Team {team_code} is full.")
                return self.form_invalid(form)

            if team_is_reviewed(new_team):
                form.add_error("team_code", team_closed_message(team_code))
                return self.form_invalid(form)

            application.team = new_team
            application.save()

            # Delete the old team if it is empty
            if not old_team.applications.exists():
                old_team.delete()

        return redirect(self.get_success_url())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(_registration_context())
        context["user"] = self.request.user
        context["application"] = getattr(self.request.user, "application", None)

        # Live totals for the admin dashboard
        if self.request.user.is_staff:
            applications = Application.objects.all()
            context["admin_totals"] = [
                ("Applicant accounts", User.objects.filter(is_staff=False).count()),
                ("Submitted applications", applications.count()),
                (
                    "Reviewed applications",
                    applications.filter(review__isnull=False).count(),
                ),
            ]

        # Pass in the review and rsvp date information
        if (
            hasattr(self.request.user, "application")
            and hasattr(self.request.user.application, "review")
            and self.request.user.application.review.decision_sent_date is not None
        ):
            review = self.request.user.application.review

            context["review"] = review
            if settings.RSVP:
                context[
                    "rsvp_passed"
                ] = _now().date() > review.decision_sent_date + timedelta(
                    days=settings.RSVP_DAYS
                )
                rsvp_deadline = datetime.combine(
                    review.decision_sent_date + timedelta(days=settings.RSVP_DAYS),
                    datetime.max.time(),  # 11:59PM
                )
                context["rsvp_deadline"] = strftime(
                    settings.TZ_INFO.localize(rsvp_deadline),
                    "%B %-d, %Y, %-I:%M %p %Z",
                )
        else:
            context["review"] = None

        # Determine the status of the user's application
        if not hasattr(self.request.user, "application"):
            context["status"] = "Application Incomplete"
        elif hasattr(self.request.user, "application") and not hasattr(
            self.request.user.application, "review"
        ):
            context["status"] = "Application Complete"
        # If the review has been done but a decision hasn't been sent out yet
        # then the user's dashboard should still show Application Complete
        elif (
            hasattr(self.request.user.application, "review")
            and self.request.user.application.review.decision_sent_date is None
        ):
            context["status"] = "Application Complete"
        elif (
            hasattr(self.request.user.application, "review")
            and self.request.user.application.review.status == "Accepted"
            and self.request.user.application.rsvp is None
        ):
            context["status"] = "Accepted, awaiting RSVP"
        elif (
            hasattr(self.request.user.application, "review")
            and self.request.user.application.review.status == "Waitlisted"
        ):
            context["status"] = "Waitlisted"
        elif (
            hasattr(self.request.user.application, "review")
            and self.request.user.application.review.status == "Rejected"
        ):
            context["status"] = "Rejected"
        elif self.request.user.application.rsvp:
            context["status"] = "Will Attend (Accepted)"
        elif not self.request.user.application.rsvp:
            context["status"] = "Cannot Attend (Declined)"
        else:
            context["status"] = "Unknown"

        # The form from ``self.get_form()`` will always be available in
        # ``context["form"]``. Naming it explicitly helps with template logic.
        if isinstance(context["form"], JoinTeamForm):
            context["join_team_form"] = context["form"]

        return context

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        """
        To avoid race conditions of two people joining an almost full team
        at the same time, this method is done atomically, and form_valid locks
        the teams involved until the transaction commits. This will slightly
        impact performance if lots of post requests to the dashboard are made
        at once.
        """
        form = self.get_form()
        if form is None:
            # Nothing to submit right now, e.g. a join form left open in another tab
            # after registration closed or the application was reviewed. The
            # dashboard shows the current state.
            return redirect(self.get_success_url())

        if form.is_valid():
            return self.form_valid(form)
        return self.form_invalid(form)


class QRScannerView(LoginRequiredMixin, UserPassesTestMixin, FormView):
    """
    Staff only. Participants who aren't logged in are sent to the login page, and
    logged-in participants get a 403 before anything is read or written.
    """

    success_url = reverse_lazy("event:qr-scanner")
    template_name = "event/admin_qr_scanner.html"

    def test_func(self):
        return self.request.user.is_staff

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if isinstance(context["form"], SignInForm):
            context["sign_in_form"] = context["form"]

        # Get the total number of users who have signed in in each event
        # Find the all rows that the sign in event is not null
        # Then count the number of rows for each event
        context["sign_in_counts"] = {
            event: UserActivity.objects.filter(**{f"{event}__isnull": False}).count()
            for event in ["breakfast2", "dinner1", "lunch1", "lunch2", "sign_in"]
        }

        return context

    def get_form(self, form_class=None):
        if form_class is not None:
            return form_class(**self.get_form_kwargs())

        if is_hackathon_happening():
            return SignInForm(**self.get_form_kwargs())

        return None

    def form_valid(self, form):
        if isinstance(form, SignInForm):
            try:
                user = User.objects.get(email__exact=form.cleaned_data["email"])
                sign_in_event = get_curr_sign_in_time(False, True)
                now = datetime.now().replace(tzinfo=settings.TZ_INFO)
                application = Application.objects.get(user__exact=user)

                try:
                    user_activity = UserActivity.objects.get(user__exact=user)
                    if getattr(user_activity, sign_in_event, None) is not None:
                        messages.error(
                            self.request,
                            f'User {form.cleaned_data["email"]} has already signed in!',
                        )
                        return redirect(self.get_success_url())
                    else:
                        setattr(user_activity, sign_in_event, now)
                        user_activity.save()
                except UserActivity.DoesNotExist:
                    sign_in_obj = {}
                    sign_in_obj[sign_in_event] = now
                    UserActivity.objects.create(user=user, **sign_in_obj)

                # Return the information need, and each information will start on a new line

                return_string = (
                    (user.first_name).capitalize()
                    + " successfully signed in.  👕T-shirt: "
                    + application.tshirt_size
                    + " 🍉 Dietary Restrictions: "
                    + application.dietary_restrictions
                )

                messages.success(self.request, return_string)
            except NoEventOccurringException as e:
                messages.info(self.request, str(e))
            except Exception as e:
                messages.error(
                    self.request,
                    f'User {form.cleaned_data["email"]} could not sign in due to: {str(e)}',
                )

        return redirect(self.get_success_url())

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        form = self.get_form()
        if form is None:
            # Sign-in is closed outside the hackathon (e.g. a scanner tab left open)
            return redirect(self.get_success_url())

        if form.is_valid():
            return self.form_valid(form)
        return self.form_invalid(form)


class TeamListView(mixins.ListModelMixin, generics.GenericAPIView):
    queryset = EventTeam.objects.all()
    serializer_class = TeamSerializer
    permission_classes = [FullDjangoModelPermissions]

    filter_backends = (filters.DjangoFilterBackend, SearchFilter)
    filterset_class = TeamFilter
    search_fields = (
        "team_code",
        "id",
        "profiles__user__first_name",
        "profiles__user__last_name",
    )

    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)
