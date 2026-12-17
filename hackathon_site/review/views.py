from datetime import datetime, timedelta
from urllib.parse import urlencode, urlsplit

from django.urls import reverse_lazy
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.views import View
from django.views.generic import ListView
from django.views.generic.edit import FormView
from django.contrib import messages
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from django.template.loader import render_to_string
from django.core import mail

from registration.forms import ApplicationForm
from registration.models import Application, Team
from review.assignment import next_team_for
from review.forms import MailerForm, ReviewForm
from review.models import Review
from hackathon_site import settings
from hackathon_site.utils import strftime
import logging

logger = logging.getLogger(__name__)


class MailerView(UserPassesTestMixin, FormView):
    template_name = "review/send-decisions.html"
    success_url = reverse_lazy("admin:send-decision-emails")
    form_class = MailerForm

    def test_func(self):
        return self.request.user.is_superuser

    def form_valid(self, form, **kwargs):
        """
        On form submission valid get the data and send emails depending on the status.

        Accepted / Waitlisted / Rejected emails will be sent for applications reviewed
        (with last_updated_date) between date_start and date_end. The number of emails
        for that status that will be sent is dictated by the quantity.
        """
        date_start = datetime.combine(
            form.cleaned_data["date_start"], datetime.min.time()
        ).replace(tzinfo=settings.TZ_INFO)
        date_end = datetime.combine(
            form.cleaned_data["date_end"], datetime.max.time()
        ).replace(tzinfo=settings.TZ_INFO)
        status = form.cleaned_data["status"]
        quantity = form.cleaned_data["quantity"]

        review_ids = list(
            Review.objects.filter(
                status=status,
                updated_at__gte=date_start,
                updated_at__lte=date_end,
                decision_sent_date__isnull=True,
            ).values_list("id", flat=True)[:quantity]
        )

        # Get a mail socket connection and manually open it
        connection = mail.get_connection(fail_silently=False)
        connection.open()

        try:
            for review_id in review_ids:
                with transaction.atomic():
                    # Claim the review under a lock before emailing. A reviewer
                    # may have changed the status, or another send may have
                    # emailed it, since the list above was read. Reviewers saving
                    # a team lock the same rows (TeamReviewView.post).
                    review = (
                        Review.objects.select_for_update()
                        .filter(
                            pk=review_id,
                            status=status,
                            decision_sent_date__isnull=True,
                        )
                        .first()
                    )
                    if review is None:
                        continue

                    current_date = datetime.now().date()

                    # Create context data for rendering the template. Note that this assumes that both the message
                    # and html_message have identical context data
                    render_to_string_context = {
                        "user": review.application.user,
                        "request": self.request,
                        "rsvp_deadline": strftime(
                            current_date + timedelta(days=settings.RSVP_DAYS),
                            "%B %-d %Y",
                        ),
                    }

                    review.application.user.email_user(
                        subject=render_to_string(
                            f"review/emails/{status.lower()}_email_subject.txt"
                        ),
                        message=render_to_string(
                            f"review/emails/{status.lower()}_email_body.html",
                            render_to_string_context,  # Pass context data to the template
                        ),
                        html_message=render_to_string(
                            f"review/emails/{status.lower()}_email_body.html",
                            render_to_string_context,  # Pass context data to the template
                        ),
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        connection=connection,
                    )

                    review.decision_sent_date = current_date
                    # Only the send date, so nothing else read above is written back
                    review.save(update_fields=["decision_sent_date", "updated_at"])
        except Exception as e:
            logger.error(e)
            raise e
        finally:
            connection.close()

        return redirect(self.get_success_url())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["accepted_count"] = Review.objects.filter(
            decision_sent_date__isnull=True, status="Accepted"
        ).count()

        context["waitlisted_count"] = Review.objects.filter(
            decision_sent_date__isnull=True, status="Waitlisted"
        ).count()

        context["rejected_count"] = Review.objects.filter(
            decision_sent_date__isnull=True, status="Rejected"
        ).count()

        return context


# ---------- Reviewing applications on the site ----------
#
# Organizers review applications on these pages instead of the Django admin. They
# show applicants' personal details, so every page needs a staff account with
# permission to view applications and reviews, and saving reviews needs permission
# to add and change reviews.

VIEW_PERMISSIONS = ("registration.view_application", "review.view_review")
REVIEW_PERMISSIONS = ("review.add_review", "review.change_review")
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def can_view_applications(user):
    if not (user.is_authenticated and user.is_active):
        return False
    if user.is_superuser:
        return True
    return user.is_staff and user.has_perms(VIEW_PERMISSIONS)


def can_submit_reviews(user):
    return can_view_applications(user) and user.has_perms(REVIEW_PERMISSIONS)


class ReviewerAccessMixin:
    """
    Visitors who aren't logged in are sent to log in. Anyone else without access
    gets a 403, before anything is read or written.
    """

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not can_view_applications(user):
            raise PermissionDenied
        if request.method not in SAFE_METHODS and not can_submit_reviews(user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


def redirect_to_next_team(request, skip_team_id=None):
    """Assign the reviewer the next team waiting for a review, and open it"""
    team = next_team_for(request.user, skip_team_id=skip_team_id)
    if team is None:
        messages.info(
            request,
            "No teams are waiting for a review. Some reviews may still be in progress.",
        )
        return redirect("review:applications")
    return redirect("review:team", pk=team.pk)


@method_decorator(never_cache, name="dispatch")
class ApplicationListView(ReviewerAccessMixin, ListView):
    """Every submitted application, with search and a filter by review status"""

    template_name = "review/applications.html"
    context_object_name = "applications"
    paginate_by = 50

    STATUS_CHOICES = [
        ("", "All"),
        ("unreviewed", "Not reviewed"),
        ("Accepted", "Accepted"),
        ("Waitlisted", "Waitlisted"),
        ("Rejected", "Rejected"),
    ]
    SEARCH_FIELDS = (
        "user__first_name",
        "user__last_name",
        "user__email",
        "school",
        "program",
        "team__team_code",
    )
    # Long enough for any real search, short enough to keep the query small
    MAX_QUERY_LENGTH = 200
    MAX_TERMS = 10

    def get_filters(self):
        q = " ".join(self.request.GET.get("q", "").split())[: self.MAX_QUERY_LENGTH]
        status = self.request.GET.get("status", "")
        if status not in dict(self.STATUS_CHOICES):
            status = ""
        return q, status

    def get_queryset(self):
        self.q, self.status = self.get_filters()

        queryset = (
            Application.objects.select_related(
                "user", "team", "review", "review__reviewer"
            )
            .annotate(team_size=Count("team__applications", distinct=True))
            .order_by("created_at", "id")
        )

        # Every term has to match one of the fields
        for term in self.q.split()[: self.MAX_TERMS]:
            term_filter = Q()
            for field in self.SEARCH_FIELDS:
                term_filter |= Q(**{f"{field}__icontains": term})
            queryset = queryset.filter(term_filter)

        if self.status == "unreviewed":
            queryset = queryset.filter(review__isnull=True)
        elif self.status:
            queryset = queryset.filter(review__status=self.status)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        totals = Application.objects.aggregate(
            total=Count("id"),
            reviewed=Count("review"),
            accepted=Count("review", filter=Q(review__status="Accepted")),
            waitlisted=Count("review", filter=Q(review__status="Waitlisted")),
            rejected=Count("review", filter=Q(review__status="Rejected")),
        )
        totals["unreviewed"] = totals["total"] - totals["reviewed"]

        paginator = context.get("paginator")
        context.update(
            {
                "q": self.q,
                "status": self.status,
                "status_choices": self.STATUS_CHOICES,
                "totals": totals,
                "result_count": (
                    paginator.count
                    if paginator is not None
                    else len(context["object_list"])
                ),
                "can_review": can_submit_reviews(self.request.user),
                "querystring": urlencode(
                    [
                        (key, value)
                        for key, value in (("q", self.q), ("status", self.status))
                        if value
                    ]
                ),
            }
        )
        return context


@method_decorator(never_cache, name="dispatch")
class TeamReviewView(ReviewerAccessMixin, View):
    """
    Every member's application on a team, with a review form for each. Teams are
    reviewed together, so one save covers the whole team.
    """

    template_name = "review/team.html"

    DETAIL_FIELDS = (
        ("School", lambda a: a.school),
        ("Program", lambda a: a.program),
        ("Level of study", lambda a: a.get_study_level_display()),
        ("Graduation year", lambda a: a.graduation_year),
        ("Age", lambda a: a.get_age_display()),
        ("Hackathons", lambda a: a.get_how_many_hackathons_display()),
        ("Found us via", lambda a: a.get_discovery_method_display()),
    )
    SCORE_FIELDS = ("quality", "interest", "experience")
    # Written questions, in the order the applicant answered them
    QUESTION_FIELDS = (
        "past_hackathon_info",
        "community_problem",
        "proud_project",
        "deadline_plan",
    )
    # Only past_hackathon_info may be left blank (by first-time hackers)
    OPTIONAL_QUESTION_FIELDS = ("past_hackathon_info",)
    LINK_FIELDS = (
        ("LinkedIn", "linkedin"),
        ("GitHub", "github"),
        ("Devpost", "devpost"),
    )

    def get_team(self):
        return get_object_or_404(Team, pk=self.kwargs["pk"])

    @staticmethod
    def question_label(field_name):
        """The question as the applicant saw it on the application form"""
        field = ApplicationForm.base_fields[field_name]
        return str(field.help_text or field.label)

    @staticmethod
    def safe_link(url):
        """Only link to web pages, never javascript: or other schemes"""
        if not url:
            return None
        try:
            parts = urlsplit(url.strip())
        except ValueError:
            return None
        if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
            return None
        return url.strip()

    def build_member(self, application, data=None):
        review = getattr(application, "review", None)
        locked = bool(
            review is not None
            and review.decision_sent_date
            and review.status != "Waitlisted"
        )
        # Nobody reviews their own application, organizers who applied included
        own_application = application.user_id == self.request.user.id
        form = ReviewForm(
            self.request,
            # A review whose decision was sent can't change, and nobody can review
            # themselves, so ignore anything posted for those
            data=None if locked or own_application else data,
            instance=application,
            prefix=f"app-{application.id}",
            # A member nobody has reviewed yet can be left blank
            empty_permitted=review is None,
            # Leaving a card blank is allowed, so the browser mustn't insist on
            # every field. The server checks each card that was filled in.
            use_required_attribute=False,
        )
        # Short enough to fit under the narrow score selects
        for field_name in self.SCORE_FIELDS:
            form.fields[field_name].error_messages["required"] = "Required"

        answers = []
        for field_name in self.QUESTION_FIELDS:
            answer = getattr(application, field_name) or ""
            if field_name in self.OPTIONAL_QUESTION_FIELDS and not answer.strip():
                continue
            answers.append((self.question_label(field_name), answer))

        links = []
        for label, field_name in self.LINK_FIELDS:
            url = self.safe_link(getattr(application, field_name))
            if url:
                links.append((label, url))

        return {
            "application": application,
            "user": application.user,
            "review": review,
            "form": form,
            "locked": locked,
            "own_application": own_application,
            # Whether this member's review can be saved from this page
            "editable": not locked and not own_application,
            "details": [(label, get(application)) for label, get in self.DETAIL_FIELDS],
            "answers": answers,
            "links": links,
            "resume_url": application.resume.url if application.resume else None,
        }

    def get_members(self, team, data=None):
        applications = (
            Application.objects.filter(team=team)
            .select_related("user", "review", "review__reviewer")
            .order_by("created_at", "id")
        )
        return [self.build_member(application, data) for application in applications]

    def render_team(self, team, members, has_errors=False):
        context = {
            "team": team,
            "members": members,
            "member_count": len(members),
            "reviewed_count": sum(1 for member in members if member["review"]),
            "can_review": can_submit_reviews(self.request.user),
            "editable_count": sum(1 for member in members if member["editable"]),
            "has_errors": has_errors,
        }
        # A TemplateResponse keeps the context on response.context_data for tests
        return TemplateResponse(self.request, self.template_name, context)

    def get(self, request, *args, **kwargs):
        team = self.get_team()
        return self.render_team(team, self.get_members(team))

    def post(self, request, *args, **kwargs):
        team = self.get_team()

        with transaction.atomic():
            # Two reviewers saving the same team at once take turns, so the second
            # sees the first one's reviews instead of failing to create duplicates
            list(
                Application.objects.select_for_update()
                .filter(team=team)
                .values_list("id", flat=True)
            )
            # Lock the team's reviews too, so which ones are final is decided
            # under the lock. Sending decisions locks the same rows (MailerView),
            # so a decision emailed mid-save can't be overwritten.
            list(
                Review.objects.select_for_update()
                .filter(application__team=team)
                .values_list("id", flat=True)
            )

            # Only this team's members get a form, so anything posted for other
            # applications is ignored
            members = self.get_members(team, data=request.POST)
            changed = [
                member
                for member in members
                if member["editable"] and member["form"].has_changed()
            ]

            # Validate every changed card before saving any of them
            if not all([member["form"].is_valid() for member in changed]):
                return self.render_team(team, members, has_errors=True)

            for member in changed:
                form = member["form"]
                # Saves the review only. The applicant's application is left as is.
                form.save(commit=False)
                form.review.save()

        then_next = request.POST.get("then") == "next"
        if changed:
            count = len(changed)
            messages.success(
                request,
                f"Saved {count} review{'s' if count != 1 else ''} "
                f"for team {team.team_code}.",
            )
        elif not then_next:
            # Only worth saying on the same team. After moving on it would read
            # like a statement about the next one.
            messages.info(request, "No changes to save.")

        if then_next:
            # Move on from this team, even if a member was left unreviewed
            return redirect_to_next_team(request, skip_team_id=team.pk)
        return redirect("review:team", pk=team.pk)


@method_decorator(never_cache, name="dispatch")
class NextTeamView(ReviewerAccessMixin, View):
    """Assign the reviewer the next team waiting for a review"""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        return redirect_to_next_team(request)
