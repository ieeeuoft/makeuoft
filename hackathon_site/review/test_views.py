"""
Tests for the organizer review pages on the site itself (review/urls.py): the list
of every submitted application, the team review page, and the "review next team"
queue it shares with the Django admin.
"""

import html
import re
from datetime import date, datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.contrib.messages import get_messages
from django.core import mail
from django.db.models.query import QuerySet
from django.shortcuts import resolve_url
from django.template.backends.jinja2 import Template as JinjaBackendTemplate
from django.test import Client, TestCase
from django.urls import reverse
from markupsafe import escape

from event.models import User
from hackathon_site.tests import SetupUserMixin
from registration.models import Application, Team as RegistrationTeam
from review import assignment
from review.forms import ReviewForm
from review.models import Review
from review.views import TeamReviewView

VIEW_PERMISSIONS = ("registration.view_application", "review.view_review")
REVIEW_PERMISSIONS = VIEW_PERMISSIONS + ("review.add_review", "review.change_review")

NO_TEAMS_LEFT_MESSAGE = (
    "No teams are waiting for a review. Some reviews may still be in progress."
)

BASE_TIME = datetime(2026, 11, 1, 12, 0, 0, tzinfo=settings.TZ_INFO)


def _permission(name):
    app_label, codename = name.split(".", 1)
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


def _question(field_name):
    """The full question the applicant answered (shown to them as the label)"""
    return str(Application._meta.get_field(field_name).help_text)


class ReviewViewTestBase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()

        self.list_url = reverse("review:applications")
        self.next_url = reverse("review:next")

        # The reviewer whose session makes the requests
        self.reviewer = self._make_user(
            "rita@reviewers.com",
            "Rita",
            "Reviewer",
            staff=True,
            perms=REVIEW_PERMISSIONS,
        )
        # Another reviewer, who wrote the reviews that already exist
        self.grader = self._make_user(
            "rhea@graders.com", "Rhea", "Grader", staff=True, perms=REVIEW_PERMISSIONS
        )
        self.viewer = self._make_user(
            "victor@viewers.com", "Victor", "Viewer", staff=True, perms=VIEW_PERMISSIONS
        )

        # Record the context of every Jinja template the views render, whether they
        # use TemplateResponse or render()
        self.rendered = []
        original_render = JinjaBackendTemplate.render
        rendered = self.rendered

        def render(template, context=None, request=None):
            rendered.append((template.template.name, dict(context or {})))
            return original_render(template, context, request)

        patcher = patch.object(JinjaBackendTemplate, "render", render)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _make_user(
        email, first_name="", last_name="", *, staff=False, perms=(), superuser=False
    ):
        if superuser:
            user = User.objects.create_superuser(
                username=email,
                email=email,
                password=None,
                first_name=first_name,
                last_name=last_name,
            )
        else:
            user = User.objects.create_user(
                username=email,
                email=email,
                first_name=first_name,
                last_name=last_name,
                is_staff=staff,
            )
        if perms:
            user.user_permissions.add(*[_permission(perm) for perm in perms])
        return user

    @staticmethod
    def _set_times(application, created_at, updated_at=None):
        """created_at and updated_at are automatic, so set them with update()"""
        Application.objects.filter(pk=application.pk).update(
            created_at=created_at, updated_at=updated_at or created_at
        )
        application.refresh_from_db()

    def _make_fixture(self):
        """
        Team QWXYZ: Alice and Bob, neither reviewed. Team JKLMN: Carol, not reviewed.
        QWXYZ submitted before JKLMN, so it comes first in the review queue.
        """
        self.team = RegistrationTeam.objects.create(team_code="QWXYZ")
        self.other_team = RegistrationTeam.objects.create(team_code="JKLMN")

        self.alice = self._make_user("alice@example.com", "Alice", "Anders")
        self.bob = self._make_user("bob@example.com", "Bob", "Brightwater")
        self.carol = self._make_user("carol@zephyr.org", "Carol", "Zephyr")

        self.alice_app = self._apply_as_user(
            self.alice,
            self.team,
            age=20,
            school="University of Toronto",
            program="Computer Engineering",
            study_level="post-secondary-3-or-more-years",
            graduation_year=2027,
            how_many_hackathons="5 or more",
            past_hackathon_info="Hack the North 2026: built a plant monitor",
            community_problem="Long lines at the campus food bank.\nSecond paragraph.",
            proud_project="A robot arm that sorts recycling.",
            deadline_plan="Wake up early and plan the morning.",
            discovery_method="instagram",
            linkedin="https://www.linkedin.com/in/alice-anders",
            github="http://github.com/alice-anders",
            # Saved straight to the model, so URLField validation never ran
            devpost="JaVaScRiPt:alert(document.cookie)",
            resume="applications/resumes/0123456789abcdef.pdf",
        )
        self.bob_app = self._apply_as_user(
            self.bob,
            self.team,
            school="York University",
            program="Mechatronics",
            how_many_hackathons="0",
            past_hackathon_info="",
            community_problem="Transit delays.",
            proud_project="A drone.",
            deadline_plan="Stay up late.",
            discovery_method="from a friend",
        )
        self.carol_app = self._apply_as_user(
            self.carol,
            self.other_team,
            school="McMaster University",
            program="Physics",
            community_problem="Noise.",
        )
        self._set_times(self.alice_app, BASE_TIME)
        self._set_times(self.bob_app, BASE_TIME + timedelta(minutes=5))
        self._set_times(self.carol_app, BASE_TIME + timedelta(hours=1))

        self.team_url = self._team_url(self.team)
        self.other_team_url = self._team_url(self.other_team)

    @staticmethod
    def _team_url(team):
        return reverse("review:team", args=[team.id])

    @staticmethod
    def _review_data(
        application,
        quality=7,
        interest=8,
        experience=6,
        status="Accepted",
        comments="Solid application",
    ):
        prefix = f"app-{application.id}"
        return {
            f"{prefix}-quality": str(quality),
            f"{prefix}-interest": str(interest),
            f"{prefix}-experience": str(experience),
            f"{prefix}-status": status,
            f"{prefix}-reviewer_comments": comments,
        }

    @staticmethod
    def _blank_data(application):
        """What a browser sends for a review card nobody touched"""
        prefix = f"app-{application.id}"
        return {
            f"{prefix}-quality": "",
            f"{prefix}-interest": "",
            f"{prefix}-experience": "",
            f"{prefix}-status": "",
            f"{prefix}-reviewer_comments": "",
        }

    def _make_review(self, application, reviewer=None, **kwargs):
        data = {
            "reviewer": reviewer or self.grader,
            "application": application,
            "interest": 5,
            "experience": 5,
            "quality": 5,
            "status": "Accepted",
            "reviewer_comments": "Existing review",
            "decision_sent_date": None,
        }
        data.update(kwargs)
        return Review.objects.create(**data)

    def _context(self, template_name):
        for name, context in reversed(self.rendered):
            if name == template_name:
                return context
        self.fail(
            f"{template_name} was not rendered (rendered: "
            f"{[name for name, _ in self.rendered]})"
        )

    @staticmethod
    def _messages(response):
        return [str(message) for message in get_messages(response.wsgi_request)]

    def _login_redirect(self, url):
        return f"{resolve_url(settings.LOGIN_URL)}?next={url}"


class AccessTestCase(ReviewViewTestBase):
    """
    Only staff with permission to see applications and reviews can open the pages,
    and only those who may also add and change reviews can save or take a team.
    """

    def setUp(self):
        super().setUp()
        self._make_fixture()

    def _requests(self):
        return [
            ("get", self.list_url, {}),
            ("get", self.team_url, {}),
            ("post", self.team_url, self._review_data(self.bob_app)),
            ("post", self.next_url, {}),
        ]

    def _assert_forbidden_everywhere(self, user):
        self.client.force_login(user)
        for method, url, data in self._requests():
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, data)
                self.assertEqual(response.status_code, 403)
                # Bob's details never reach anyone but organizers
                self.assertNotContains(response, "Brightwater", status_code=403)
        self.assertEqual(Review.objects.count(), 0)

    def test_anonymous_redirected_to_login(self):
        for method, url, data in self._requests():
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, data)
                self.assertRedirects(
                    response,
                    self._login_redirect(url),
                    fetch_redirect_response=False,
                )
        self.assertEqual(Review.objects.count(), 0)

    def test_applicant_forbidden(self):
        self._assert_forbidden_everywhere(self.alice)

    def test_non_staff_with_permissions_forbidden(self):
        user = self._make_user("nina@example.com", perms=REVIEW_PERMISSIONS)
        self._assert_forbidden_everywhere(user)

    def test_staff_without_permissions_forbidden(self):
        user = self._make_user("sam@example.com", staff=True)
        self._assert_forbidden_everywhere(user)

    def test_staff_without_view_application_forbidden(self):
        user = self._make_user(
            "rory@example.com",
            staff=True,
            perms=("review.view_review", "review.add_review", "review.change_review"),
        )
        self._assert_forbidden_everywhere(user)

    def test_staff_with_view_permissions_can_look_but_not_save(self):
        self.client.force_login(self.viewer)

        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self._context("review/applications.html")["can_review"])
        self.assertNotContains(response, f'action="{self.next_url}"')

        response = self.client.get(self.team_url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self._context("review/team.html")["can_review"])

        response = self.client.post(self.team_url, self._review_data(self.bob_app))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Review.objects.count(), 0)

        response = self.client.post(self.next_url)
        self.assertEqual(response.status_code, 403)

    def _assert_full_access(self, user):
        self.client.force_login(user)

        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self._context("review/applications.html")["can_review"])
        self.assertContains(response, f'action="{self.next_url}"')

        response = self.client.get(self.team_url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self._context("review/team.html")["can_review"])

        response = self.client.post(self.team_url, self._review_data(self.bob_app))
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertEqual(Review.objects.get(application=self.bob_app).reviewer, user)

        response = self.client.post(self.next_url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_has_full_access(self):
        self._assert_full_access(self.reviewer)

    def test_superuser_has_full_access(self):
        superuser = self._make_user("root@example.com", superuser=True)
        self._assert_full_access(superuser)

    def test_application_reviewers_group_has_full_access(self):
        user = self._make_user("gwen@example.com", staff=True)
        user.groups.add(Group.objects.get(name="Application Reviewers"))
        self._assert_full_access(user)

    def test_get_next_not_allowed(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.next_url)
        self.assertEqual(response.status_code, 405)

    def test_missing_team_404(self):
        self.client.force_login(self.reviewer)
        missing = reverse("review:team", args=[999999])
        self.assertEqual(self.client.get(missing).status_code, 404)
        self.assertEqual(self.client.post(missing, {}).status_code, 404)

    def test_missing_team_forbidden_for_non_staff(self):
        """Non-staff can't tell which team ids exist"""
        self.client.force_login(self.alice)
        missing = reverse("review:team", args=[999999])
        self.assertEqual(self.client.get(missing).status_code, 403)

    def test_pages_never_cached(self):
        self.client.force_login(self.reviewer)
        for url in (self.list_url, self.team_url):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn("no-store", response["Cache-Control"])
                self.assertIn("private", response["Cache-Control"])

        response = self.client.post(self.team_url, self._review_data(self.bob_app))
        self.assertIn("no-store", response["Cache-Control"])
        response = self.client.post(self.next_url)
        self.assertIn("no-store", response["Cache-Control"])

    def test_pages_not_indexed(self):
        self.client.force_login(self.reviewer)
        for url in (self.list_url, self.team_url):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), "noindex")

    def test_csrf_enforced(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.reviewer)
        data = self._review_data(self.bob_app)

        response = client.post(self.team_url, data)
        self.assertEqual(response.status_code, 403)
        response = client.post(self.next_url)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Review.objects.count(), 0)

        # With the token from the page, the same request saves
        page = client.get(self.team_url)
        token = re.search(
            r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode()
        )
        self.assertIsNotNone(token, "The team page has no CSRF token")
        response = client.post(
            self.team_url, {**data, "csrfmiddlewaretoken": token.group(1)}
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())


class ApplicationListViewTestCase(ReviewViewTestBase):
    def setUp(self):
        super().setUp()
        self._make_fixture()

        self.third_team = RegistrationTeam.objects.create(team_code="PRSTV")
        self.dave = self._make_user("dave@example.com", "Dave", "Dunmore")
        self.erin = self._make_user("erin@example.com", "Erin", "Eastwood")
        self.dave_app = self._apply_as_user(self.dave, self.third_team)
        self.erin_app = self._apply_as_user(self.erin, self.third_team)
        self._set_times(self.dave_app, BASE_TIME + timedelta(hours=2))
        self._set_times(self.erin_app, BASE_TIME + timedelta(hours=3))

        self._make_review(self.alice_app, status="Accepted")
        self._make_review(self.dave_app, status="Waitlisted")
        self._make_review(
            self.erin_app, status="Rejected", decision_sent_date=date(2027, 1, 5)
        )

        self.all_apps = [
            self.alice_app,
            self.bob_app,
            self.carol_app,
            self.dave_app,
            self.erin_app,
        ]
        self.client.force_login(self.reviewer)

    def _list(self, **params):
        response = self.client.get(self.list_url, params)
        self.assertEqual(response.status_code, 200)
        return response, self._context("review/applications.html")

    @staticmethod
    def _ids(context):
        return {application.id for application in context["applications"]}

    def test_lists_every_application(self):
        response, context = self._list()
        self.assertEqual(self._ids(context), {app.id for app in self.all_apps})
        self.assertEqual(context["result_count"], 5)
        for app in self.all_apps:
            self.assertContains(response, app.user.first_name)
            self.assertContains(response, app.user.email)
            self.assertContains(response, self._team_url(app.team))

    def test_totals(self):
        _, context = self._list()
        self.assertEqual(
            context["totals"],
            {
                "total": 5,
                "reviewed": 3,
                "unreviewed": 2,
                "accepted": 1,
                "waitlisted": 1,
                "rejected": 1,
            },
        )

    def test_totals_ignore_filters(self):
        _, context = self._list(q="Alice", status="Accepted")
        self.assertEqual(context["result_count"], 1)
        self.assertEqual(context["totals"]["total"], 5)
        self.assertEqual(context["totals"]["unreviewed"], 2)

    def test_team_size_and_reviewer_shown(self):
        response, context = self._list()
        sizes = {app.id: app.team_size for app in context["applications"]}
        self.assertEqual(sizes[self.alice_app.id], 2)
        self.assertEqual(sizes[self.carol_app.id], 1)
        self.assertContains(response, "Rhea Grader")

    def test_status_choices(self):
        _, context = self._list()
        self.assertEqual(
            list(context["status_choices"]),
            [
                ("", "All"),
                ("unreviewed", "Not reviewed"),
                ("Accepted", "Accepted"),
                ("Waitlisted", "Waitlisted"),
                ("Rejected", "Rejected"),
            ],
        )

    def test_search_by_name_terms(self):
        _, context = self._list(q="alice anders")
        self.assertEqual(self._ids(context), {self.alice_app.id})
        self.assertEqual(context["q"], "alice anders")

    def test_search_every_term_must_match(self):
        # Alice's first name and Carol's last name: nobody matches both
        _, context = self._list(q="Alice Zephyr")
        self.assertEqual(self._ids(context), set())
        self.assertEqual(context["result_count"], 0)

    def test_search_is_case_insensitive_and_ignores_extra_whitespace(self):
        _, context = self._list(q="  ALICE   ")
        self.assertEqual(self._ids(context), {self.alice_app.id})

    def test_search_by_team_code(self):
        _, context = self._list(q="qwxyz")
        self.assertEqual(self._ids(context), {self.alice_app.id, self.bob_app.id})

    def test_search_by_email(self):
        _, context = self._list(q="zephyr.org")
        self.assertEqual(self._ids(context), {self.carol_app.id})

    def test_search_by_school_and_program(self):
        _, context = self._list(q="McMaster")
        self.assertEqual(self._ids(context), {self.carol_app.id})
        _, context = self._list(q="mechatronics")
        self.assertEqual(self._ids(context), {self.bob_app.id})
        _, context = self._list(q="york mechatronics bob")
        self.assertEqual(self._ids(context), {self.bob_app.id})

    def test_search_with_no_results_shows_empty_state(self):
        response, context = self._list(q="nobody-matches-this")
        self.assertEqual(context["result_count"], 0)
        self.assertNotContains(response, "alice@example.com")

    def test_filter_unreviewed(self):
        _, context = self._list(status="unreviewed")
        self.assertEqual(self._ids(context), {self.bob_app.id, self.carol_app.id})
        self.assertEqual(context["status"], "unreviewed")

    def test_filter_by_status(self):
        for status, application in (
            ("Accepted", self.alice_app),
            ("Waitlisted", self.dave_app),
            ("Rejected", self.erin_app),
        ):
            with self.subTest(status=status):
                _, context = self._list(status=status)
                self.assertEqual(self._ids(context), {application.id})
                self.assertEqual(context["result_count"], 1)

    def test_unknown_status_shows_everything(self):
        _, context = self._list(status="Bogus")
        self.assertEqual(self._ids(context), {app.id for app in self.all_apps})
        self.assertEqual(context["status"], "")

    def test_search_and_filter_combined(self):
        _, context = self._list(q="qwxyz", status="unreviewed")
        self.assertEqual(self._ids(context), {self.bob_app.id})

    def test_querystring(self):
        _, context = self._list()
        self.assertEqual(context["querystring"], "")
        _, context = self._list(q="alice", status="Accepted", page="1")
        self.assertEqual(
            parse_qs(context["querystring"]), {"q": ["alice"], "status": ["Accepted"]}
        )

    def test_pagination_keeps_filters(self):
        for i in range(55):
            user = self._make_user(f"bulk{i}@example.com", "Bulk", f"Person{i}")
            self._apply_as_user(user)

        response, context = self._list(q="Bulk", status="unreviewed")
        self.assertEqual(context["result_count"], 55)
        self.assertEqual(len(context["applications"]), 50)

        links = [
            html.unescape(href)
            for href in re.findall(r'href="([^"]*)"', response.content.decode())
        ]
        next_page_links = [
            link
            for link in links
            if parse_qs(urlsplit(link).query).get("page") == ["2"]
        ]
        self.assertTrue(next_page_links, "No link to page 2")
        for link in next_page_links:
            query = parse_qs(urlsplit(link).query)
            self.assertEqual(query.get("q"), ["Bulk"])
            self.assertEqual(query.get("status"), ["unreviewed"])

        response, context = self._list(q="Bulk", status="unreviewed", page="2")
        self.assertEqual(len(context["applications"]), 5)
        self.assertEqual(context["result_count"], 55)

    def test_escapes_applicant_content(self):
        team = RegistrationTeam.objects.create(team_code="ZZZZZ")
        mallory = self._make_user(
            "mallory@example.com", '<script>alert("name")</script>', "<b>Evil</b>"
        )
        self._apply_as_user(mallory, team, school="<img src=x onerror=alert(2)>")

        response, _ = self._list()
        self.assertNotContains(response, '<script>alert("name")</script>')
        self.assertNotContains(response, "<b>Evil</b>")
        self.assertNotContains(response, "<img src=x onerror=alert(2)>")
        self.assertContains(response, escape("<b>Evil</b>"))


class TeamReviewViewTestCase(ReviewViewTestBase):
    def setUp(self):
        super().setUp()
        self._make_fixture()
        self.client.force_login(self.reviewer)

    def _get(self, url=None):
        response = self.client.get(url or self.team_url)
        self.assertEqual(response.status_code, 200)
        return response, self._context("review/team.html")

    # Showing the team

    def test_context(self):
        self._make_review(self.alice_app)
        _, context = self._get()

        self.assertEqual(context["team"], self.team)
        self.assertEqual(context["member_count"], 2)
        self.assertEqual(context["reviewed_count"], 1)
        self.assertTrue(context["can_review"])
        self.assertFalse(context["has_errors"])

        members = context["members"]
        self.assertEqual(
            [member["application"] for member in members],
            [self.alice_app, self.bob_app],
        )
        self.assertEqual(members[0]["user"], self.alice)
        self.assertEqual(members[0]["review"], self.alice_app.review)
        self.assertIsNone(members[1]["review"])
        for member in members:
            form = member["form"]
            self.assertIsInstance(form, ReviewForm)
            self.assertEqual(form.prefix, f"app-{member['application'].id}")
            self.assertFalse(member["locked"])

    def test_shows_review_fields(self):
        response, _ = self._get()
        for app in (self.alice_app, self.bob_app):
            for field in (
                "quality",
                "interest",
                "experience",
                "status",
                "reviewer_comments",
            ):
                self.assertContains(response, f'name="app-{app.id}-{field}"')
        self.assertContains(response, "0 = weak, 10 = outstanding")

    def test_shows_reviewed_count(self):
        self._make_review(self.alice_app)
        response, _ = self._get()
        self.assertContains(response, "QWXYZ")
        # Allow markup around the numbers, e.g. <strong>1</strong> of 2 reviewed
        self.assertRegex(
            response.content.decode(),
            r"1(<[^>]*>|\s)*of(<[^>]*>|\s)*2(<[^>]*>|\s)*reviewed",
        )
        self.assertContains(response, f'href="{self.list_url}"')

    def test_shows_details(self):
        response, context = self._get()
        details = {
            label: str(value) for label, value in context["members"][0]["details"]
        }
        self.assertEqual(details["School"], "University of Toronto")
        self.assertEqual(details["Program"], "Computer Engineering")
        self.assertEqual(
            details["Level of study"], "3+ year Undergraduate University program"
        )
        self.assertEqual(details["Graduation year"], "2027")
        self.assertEqual(details["Age"], "20")
        self.assertEqual(details["Hackathons"], "5 or more")
        self.assertEqual(details["Found us via"], "Instagram")

        self.assertContains(response, "alice@example.com")
        self.assertContains(response, "3+ year Undergraduate University program")
        self.assertContains(response, "Instagram")
        self.assertContains(response, "From a friend")

    def test_shows_full_questions_and_answers(self):
        response, context = self._get()

        for field in ("community_problem", "proud_project", "deadline_plan"):
            self.assertContains(response, escape(_question(field)))

        alice_answers = [text for _, text in context["members"][0]["answers"]]
        self.assertEqual(
            alice_answers,
            [
                "Hack the North 2026: built a plant monitor",
                "Long lines at the campus food bank.\nSecond paragraph.",
                "A robot arm that sorts recycling.",
                "Wake up early and plan the morning.",
            ],
        )
        # Bob has never been to a hackathon, so has no past hackathons to describe
        bob_answers = [text for _, text in context["members"][1]["answers"]]
        self.assertEqual(bob_answers, ["Transit delays.", "A drone.", "Stay up late."])

        for answer in alice_answers + bob_answers:
            self.assertContains(response, escape(answer))

    def test_only_web_links_shown(self):
        response, context = self._get()
        self.assertEqual(
            list(context["members"][0]["links"]),
            [
                ("LinkedIn", "https://www.linkedin.com/in/alice-anders"),
                ("GitHub", "http://github.com/alice-anders"),
            ],
        )
        self.assertEqual(list(context["members"][1]["links"]), [])

        content = response.content.decode()
        self.assertIsNone(
            re.search(r"href\s*=\s*[\"']?\s*javascript:", content, re.IGNORECASE)
        )
        self.assertNotIn("alert(document.cookie)", content)

        for url in (
            "https://www.linkedin.com/in/alice-anders",
            "http://github.com/alice-anders",
        ):
            anchor = re.search(rf'<a\s[^>]*href="{re.escape(url)}"[^>]*>', content)
            self.assertIsNotNone(anchor, f"No link to {url}")
            self.assertIn('target="_blank"', anchor.group(0))
            self.assertIn("noopener", anchor.group(0))
            self.assertIn("noreferrer", anchor.group(0))

    def test_links_resume(self):
        response, context = self._get()
        self.assertEqual(context["members"][0]["resume_url"], self.alice_app.resume.url)
        self.assertContains(response, f'href="{self.alice_app.resume.url}"')

    def test_escapes_applicant_content(self):
        team = RegistrationTeam.objects.create(team_code="ZZZZZ")
        mallory = self._make_user(
            "mallory@example.com", '<script>alert("name")</script>', "<b>Evil</b>"
        )
        self._apply_as_user(
            mallory,
            team,
            school="<img src=x onerror=alert(2)>",
            program='"><svg onload=alert(3)>',
            community_problem="<script>alert(1)</script>",
            proud_project="</textarea><script>alert(4)</script>",
            deadline_plan="<iframe src=//evil.example></iframe>",
        )

        response, _ = self._get(self._team_url(team))
        for raw in (
            '<script>alert("name")</script>',
            "<b>Evil</b>",
            "<img src=x onerror=alert(2)>",
            "<svg onload=alert(3)>",
            "<script>alert(1)</script>",
            "<script>alert(4)</script>",
            "<iframe src=//evil.example>",
        ):
            self.assertNotContains(response, raw)
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertContains(response, escape("<b>Evil</b>"))

    def test_view_only_staff_can_see_team(self):
        self.client.force_login(self.viewer)
        response, context = self._get()
        self.assertFalse(context["can_review"])
        self.assertContains(response, "alice@example.com")

    # Saving reviews

    def test_saves_reviews_for_whole_team(self):
        data = {
            **self._review_data(self.alice_app, 9, 8, 7, "Accepted", "Great"),
            **self._review_data(self.bob_app, 3, 4, 2, "Rejected", "Not yet"),
        }
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn("Saved 2 reviews for team QWXYZ.", self._messages(response))

        alice_review = Review.objects.get(application=self.alice_app)
        self.assertEqual(alice_review.reviewer, self.reviewer)
        self.assertEqual(
            (
                alice_review.quality,
                alice_review.interest,
                alice_review.experience,
                alice_review.status,
                alice_review.reviewer_comments,
            ),
            (9, 8, 7, "Accepted", "Great"),
        )
        bob_review = Review.objects.get(application=self.bob_app)
        self.assertEqual(bob_review.reviewer, self.reviewer)
        self.assertEqual(bob_review.status, "Rejected")
        self.assertIsNone(bob_review.decision_sent_date)

    def test_reviewer_is_always_the_logged_in_user(self):
        data = {
            **self._review_data(self.bob_app),
            f"app-{self.bob_app.id}-reviewer": str(self.grader.id),
            f"app-{self.bob_app.id}-decision_sent_date": "2027-01-01",
        }
        self.client.post(self.team_url, data)
        review = Review.objects.get(application=self.bob_app)
        self.assertEqual(review.reviewer, self.reviewer)
        self.assertIsNone(review.decision_sent_date)

    def test_partial_save_with_blank_card(self):
        data = {**self._blank_data(self.alice_app), **self._review_data(self.bob_app)}
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn("Saved 1 review for team QWXYZ.", self._messages(response))
        self.assertFalse(Review.objects.filter(application=self.alice_app).exists())
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())

    def test_partial_save_with_missing_card(self):
        response = self.client.post(self.team_url, self._review_data(self.bob_app))
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertEqual(Review.objects.count(), 1)
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())

    def test_unchanged_review_not_saved_again(self):
        existing = self._make_review(
            self.alice_app, quality=6, interest=5, experience=4, reviewer_comments="Ok"
        )
        updated_at = existing.updated_at
        data = {
            **self._review_data(self.alice_app, 6, 5, 4, "Accepted", "Ok"),
            **self._review_data(self.bob_app),
        }
        response = self.client.post(self.team_url, data)
        self.assertIn("Saved 1 review for team QWXYZ.", self._messages(response))

        existing.refresh_from_db()
        self.assertEqual(existing.reviewer, self.grader)
        self.assertEqual(existing.updated_at, updated_at)

    def test_changing_existing_review(self):
        self._make_review(self.alice_app, status="Waitlisted")
        data = {
            **self._review_data(self.alice_app, 10, 10, 10, "Accepted", "Changed"),
            **self._blank_data(self.bob_app),
        }
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        review = Review.objects.get(application=self.alice_app)
        self.assertEqual(review.status, "Accepted")
        self.assertEqual(review.quality, 10)
        self.assertEqual(review.reviewer, self.reviewer)
        self.assertEqual(Review.objects.count(), 1)

    def test_nothing_changed(self):
        data = {**self._blank_data(self.alice_app), **self._blank_data(self.bob_app)}
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn("No changes to save.", self._messages(response))
        self.assertEqual(Review.objects.count(), 0)

    def test_invalid_form_saves_nothing(self):
        data = {
            **self._review_data(self.alice_app),
            **self._blank_data(self.bob_app),
            # Started reviewing Bob but didn't finish
            f"app-{self.bob_app.id}-quality": "5",
        }
        response = self.client.post(self.team_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

        context = self._context("review/team.html")
        self.assertTrue(context["has_errors"])
        bob_form = context["members"][1]["form"]
        self.assertIn("status", bob_form.errors)
        self.assertFalse(context["members"][0]["form"].errors)
        self.assertContains(response, "This field is required.")

    def test_out_of_range_score_saves_nothing(self):
        data = {
            **self._review_data(self.alice_app),
            **self._review_data(self.bob_app, quality=11),
        }
        response = self.client.post(self.team_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self._context("review/team.html")["has_errors"])
        self.assertEqual(Review.objects.count(), 0)

    def test_ignores_applications_on_other_teams(self):
        data = {
            **self._review_data(self.carol_app),
            **self._review_data(self.bob_app),
            "app-999999-quality": "5",
            "app-999999-interest": "5",
            "app-999999-experience": "5",
            "app-999999-status": "Accepted",
        }
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertFalse(Review.objects.filter(application=self.carol_app).exists())
        self.assertEqual(Review.objects.count(), 1)

    def test_only_other_team_data_changes_nothing(self):
        response = self.client.post(self.team_url, self._review_data(self.carol_app))
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn("No changes to save.", self._messages(response))
        self.assertEqual(Review.objects.count(), 0)

    def test_locked_review_shown_read_only(self):
        self._make_review(
            self.alice_app, status="Accepted", decision_sent_date=date(2027, 1, 10)
        )
        response, context = self._get()
        self.assertTrue(context["members"][0]["locked"])
        self.assertFalse(context["members"][1]["locked"])
        self.assertContains(response, "Decision sent on")
        self.assertNotContains(response, f'name="app-{self.alice_app.id}-status"')
        self.assertContains(response, f'name="app-{self.bob_app.id}-status"')

    def test_locked_review_not_changed(self):
        locked = self._make_review(
            self.alice_app,
            status="Accepted",
            quality=9,
            decision_sent_date=date(2027, 1, 10),
        )
        data = {
            **self._review_data(self.alice_app, 1, 1, 1, "Rejected", "Changed"),
            **self._review_data(self.bob_app),
        }
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn("Saved 1 review for team QWXYZ.", self._messages(response))

        locked.refresh_from_db()
        self.assertEqual(locked.status, "Accepted")
        self.assertEqual(locked.quality, 9)
        self.assertEqual(locked.reviewer, self.grader)
        self.assertEqual(locked.decision_sent_date, date(2027, 1, 10))
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())

    def test_locked_review_alone_not_changed(self):
        locked = self._make_review(
            self.alice_app, status="Rejected", decision_sent_date=date(2027, 1, 10)
        )
        response = self.client.post(
            self.team_url, self._review_data(self.alice_app, status="Accepted")
        )
        self.assertEqual(response.status_code, 302)
        locked.refresh_from_db()
        self.assertEqual(locked.status, "Rejected")
        self.assertEqual(locked.decision_sent_date, date(2027, 1, 10))

    def test_waitlisted_with_decision_sent_can_change(self):
        waitlisted = self._make_review(
            self.alice_app, status="Waitlisted", decision_sent_date=date(2027, 1, 10)
        )
        _, context = self._get()
        self.assertFalse(context["members"][0]["locked"])

        response = self.client.post(
            self.team_url,
            self._review_data(self.alice_app, 8, 8, 8, "Accepted", "Off the waitlist"),
        )
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        waitlisted.refresh_from_db()
        self.assertEqual(waitlisted.status, "Accepted")
        self.assertIsNone(waitlisted.decision_sent_date)
        self.assertEqual(waitlisted.reviewer, self.reviewer)

    # Saving and moving on

    def test_save_then_next_team(self):
        self._make_review(self.alice_app)
        data = {
            **self._review_data(self.alice_app, 5, 5, 5, "Accepted", "Existing review"),
            **self._review_data(self.bob_app),
            "then": "next",
        }
        response = self.client.post(self.team_url, data)
        self.assertRedirects(
            response, self.other_team_url, fetch_redirect_response=False
        )
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())
        self.assertIn("Saved 1 review for team QWXYZ.", self._messages(response))

    def test_save_then_next_with_no_teams_left(self):
        self._make_review(self.alice_app)
        self._make_review(self.carol_app)
        data = {
            **self._review_data(self.alice_app, 5, 5, 5, "Accepted", "Existing review"),
            **self._review_data(self.bob_app),
            "then": "next",
        }
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.list_url, fetch_redirect_response=False)
        self.assertIn(NO_TEAMS_LEFT_MESSAGE, self._messages(response))
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())

    def test_save_then_next_with_errors_stays(self):
        data = {
            **self._review_data(self.alice_app),
            f"app-{self.bob_app.id}-quality": "5",
            "then": "next",
        }
        response = self.client.post(self.team_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_then_cannot_redirect_elsewhere(self):
        data = {**self._review_data(self.bob_app), "then": "//evil.example/"}
        response = self.client.post(self.team_url, data)
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)

    def test_save_then_next_without_changes_says_nothing_about_saving(self):
        """'No changes to save.' would read like it's about the next team"""
        data = {**self._blank_data(self.alice_app), "then": "next"}
        response = self.client.post(self.team_url, data)
        self.assertRedirects(
            response, self.other_team_url, fetch_redirect_response=False
        )
        self.assertNotIn("No changes to save.", self._messages(response))

    # Conflicts of interest and concurrent saves

    def test_own_application_is_read_only(self):
        own_app = self._apply_as_user(self.reviewer, self.team)
        response, context = self._get()

        member = next(m for m in context["members"] if m["application"] == own_app)
        self.assertTrue(member["own_application"])
        self.assertFalse(member["editable"])
        self.assertContains(response, "You can't review your own application.")
        self.assertNotContains(response, f'name="app-{own_app.id}-status"')
        # Teammates can still be reviewed
        self.assertContains(response, f'name="app-{self.bob_app.id}-status"')

    def test_cannot_review_own_application(self):
        own_app = self._apply_as_user(self.reviewer, self.team)
        response = self.client.post(
            self.team_url, self._review_data(own_app, 10, 10, 10, "Accepted")
        )
        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn("No changes to save.", self._messages(response))
        self.assertFalse(Review.objects.filter(application=own_app).exists())

    def test_cannot_change_review_of_own_application(self):
        own_app = self._apply_as_user(self.reviewer, self.team)
        existing = self._make_review(own_app, status="Rejected", quality=2)
        data = {
            **self._review_data(own_app, 10, 10, 10, "Accepted"),
            **self._review_data(self.bob_app),
        }
        response = self.client.post(self.team_url, data)
        self.assertIn("Saved 1 review for team QWXYZ.", self._messages(response))

        existing.refresh_from_db()
        self.assertEqual(existing.status, "Rejected")
        self.assertEqual(existing.quality, 2)
        self.assertEqual(existing.reviewer, self.grader)
        self.assertTrue(Review.objects.filter(application=self.bob_app).exists())

    def test_reviews_locked_before_deciding_which_are_final(self):
        """
        Saving a team locks its reviews before reading them, the same rows the
        decision mailer locks, so a decision sent mid-save can't be overwritten
        """
        self._make_review(self.alice_app)
        events = []
        original_lock = QuerySet.select_for_update
        original_get_members = TeamReviewView.get_members

        def select_for_update(queryset, *args, **kwargs):
            events.append(("lock", queryset.model))
            return original_lock(queryset, *args, **kwargs)

        def get_members(view, team, data=None):
            events.append(("read", None))
            return original_get_members(view, team, data)

        data = {
            # Alice's review as it stands, so only Bob's card changes
            **self._review_data(self.alice_app, 5, 5, 5, "Accepted", "Existing review"),
            **self._review_data(self.bob_app),
        }
        with patch.object(
            QuerySet, "select_for_update", select_for_update
        ), patch.object(TeamReviewView, "get_members", get_members):
            response = self.client.post(self.team_url, data)

        self.assertRedirects(response, self.team_url, fetch_redirect_response=False)
        self.assertIn(("lock", Review), events)
        self.assertLess(events.index(("lock", Review)), events.index(("read", None)))


class NextTeamViewTestCase(ReviewViewTestBase):
    """
    The next team is the one whose applications were all submitted earliest, among
    teams with an unreviewed application that no other reviewer is working on. The
    queue is shared with the Django admin's "assign me a team" button.
    """

    def setUp(self):
        super().setUp()

        # Oldest, but has no applications
        self.empty_team = RegistrationTeam.objects.create(team_code="EMPTY")
        self.team1 = self._make_full_registration_team(self_users=False, num_users=2)
        self.team2 = self._make_full_registration_team(self_users=False, num_users=2)
        self.team3 = self._make_full_registration_team(self_users=False, num_users=1)
        for i, team in enumerate((self.team1, self.team2, self.team3)):
            Application.objects.filter(team=team).update(
                updated_at=BASE_TIME + timedelta(hours=i)
            )

        # team1 is fully reviewed, team2 is missing a review, team3 has none
        for application in self.team1.applications.all():
            self._make_review(application)
        self._make_review(self.team2.applications.order_by("id").first())

        self.client.force_login(self.reviewer)

    def test_takes_oldest_team_with_missing_reviews(self):
        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team2), fetch_redirect_response=False
        )

    def test_reviewers_get_different_teams(self):
        self.client.post(self.next_url)

        self.client.force_login(self.grader)
        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team3), fetch_redirect_response=False
        )

    def test_shares_queue_with_django_admin(self):
        response = self.client.get(reverse("admin:assign-reviewer-to-team"))
        self.assertRedirects(
            response,
            reverse("admin:review_teamreview_change", args=[self.team2.id]),
            fetch_redirect_response=False,
        )

        self.client.force_login(self.grader)
        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team3), fetch_redirect_response=False
        )

    def test_no_teams_left(self):
        for application in Application.objects.filter(review__isnull=True):
            self._make_review(application)

        response = self.client.post(self.next_url)
        self.assertRedirects(response, self.list_url, fetch_redirect_response=False)
        self.assertIn(NO_TEAMS_LEFT_MESSAGE, self._messages(response))

    def test_no_teams_left_message_shown(self):
        for application in Application.objects.filter(review__isnull=True):
            self._make_review(application)

        response = self.client.post(self.next_url, follow=True)
        self.assertRedirects(response, self.list_url)
        self.assertContains(response, NO_TEAMS_LEFT_MESSAGE)

    def test_remaining_teams_taken_by_others(self):
        self._make_review(self.team2.applications.filter(review__isnull=True).get())

        # team3 is the only one left, and the grader takes it
        self.client.force_login(self.grader)
        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team3), fetch_redirect_response=False
        )

        self.client.force_login(self.reviewer)
        response = self.client.post(self.next_url)
        self.assertRedirects(response, self.list_url, fetch_redirect_response=False)
        self.assertIn(NO_TEAMS_LEFT_MESSAGE, self._messages(response))

    def test_never_assigned_own_team(self):
        # The reviewer applied too, on the team that's next in the queue
        self._apply_as_user(self.reviewer, self.team2)
        Application.objects.filter(user=self.reviewer).update(
            updated_at=BASE_TIME + timedelta(hours=1)
        )

        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team3), fetch_redirect_response=False
        )

    def test_simultaneous_requests_get_different_teams(self):
        """
        Two reviewers asking at the same moment: the second one's request runs
        completely between the first one reading the claims and claiming a team.
        """
        third = self._make_user(
            "rob@reviewers.com", "Rob", "Third", staff=True, perms=REVIEW_PERMISSIONS
        )
        real_cache = assignment.cache
        teams = {}

        class InterleavingCache:
            """Runs the other request just before this one first writes"""

            def __init__(self, before_first_write):
                self.before_first_write = before_first_write

            def __getattr__(self, name):
                attr = getattr(real_cache, name)
                if name in ("set", "add", "set_many") and self.before_first_write:
                    hook, self.before_first_write = self.before_first_write, None

                    def write(*args, **kwargs):
                        hook()
                        return attr(*args, **kwargs)

                    return write
                return attr

        def grader_asks():
            teams["grader"] = assignment.next_team_for(self.grader)

        with patch.object(assignment, "cache", InterleavingCache(grader_asks)):
            teams["reviewer"] = assignment.next_team_for(self.reviewer)

        self.assertEqual(
            {teams["reviewer"].id, teams["grader"].id}, {self.team2.id, self.team3.id}
        )
        # Both claims count, so nothing is left for a third reviewer
        self.assertIsNone(assignment.next_team_for(third))

    def test_new_team_releases_previous_one(self):
        self.client.post(self.next_url)  # team2

        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team3), fetch_redirect_response=False
        )

        # team2 is free again for someone else
        self.client.force_login(self.grader)
        response = self.client.post(self.next_url)
        self.assertRedirects(
            response, self._team_url(self.team2), fetch_redirect_response=False
        )


class MailerRaceTestCase(ReviewViewTestBase):
    """
    Sending decisions claims each review under a lock, and never writes back
    anything but the send date, so a review changed while emails go out is
    neither emailed with a stale decision nor reverted.
    """

    def setUp(self):
        super().setUp()
        self._make_fixture()
        self.superuser = self._make_user("root@example.com", superuser=True)
        self.client.force_login(self.superuser)

        self.alice_review = self._make_review(self.alice_app, status="Accepted")
        self.bob_review = self._make_review(self.bob_app, status="Accepted")

        today = datetime.now().replace(tzinfo=settings.TZ_INFO).date()
        self.form_data = {
            "date_start": today - timedelta(days=1),
            "date_end": today + timedelta(days=1),
            "status": "Accepted",
            "quantity": 10,
        }

    def test_status_changed_while_sending_is_kept(self):
        original_email_user = User.email_user
        emailed = []

        def email_user(user, *args, **kwargs):
            if not emailed:
                # A reviewer rejects the other applicant while the first email
                # goes out
                Review.objects.filter(status="Accepted").exclude(
                    application__user=user
                ).update(status="Rejected")
            emailed.append(user.email)
            return original_email_user(user, *args, **kwargs)

        with patch.object(User, "email_user", email_user):
            response = self.client.post(
                reverse("admin:send-decision-emails"), self.form_data
            )
        self.assertEqual(response.status_code, 302)

        # Only the applicant who was still accepted got an acceptance
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(len(emailed), 1)

        sent = Review.objects.get(application__user__email=emailed[0])
        self.assertEqual(sent.status, "Accepted")
        self.assertIsNotNone(sent.decision_sent_date)

        changed = Review.objects.exclude(pk=sent.pk).get(application__team=self.team)
        self.assertEqual(changed.status, "Rejected")
        self.assertIsNone(changed.decision_sent_date)

    def test_sends_each_decision_once(self):
        response = self.client.post(
            reverse("admin:send-decision-emails"), self.form_data
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 2)
        for review in (self.alice_review, self.bob_review):
            review.refresh_from_db()
            self.assertEqual(review.status, "Accepted")
            self.assertIsNotNone(review.decision_sent_date)

        # Sending again finds nothing left to send
        self.client.post(reverse("admin:send-decision-emails"), self.form_data)
        self.assertEqual(len(mail.outbox), 2)
