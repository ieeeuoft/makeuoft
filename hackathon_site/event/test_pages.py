from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.views.defaults import bad_request, server_error

User = get_user_model()


class ErrorPageTestCase(TestCase):
    """The branded 404 and 500 pages (tests run with DEBUG off)."""

    def test_404_uses_the_site_layout(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(response, reverse("event:index"), status_code=404)
        self.assertContains(response, 'class="site-footer"', status_code=404)

    def test_500_renders_without_a_request_or_context(self):
        response = server_error(RequestFactory().get("/"))
        self.assertEqual(response.status_code, 500)
        content = response.content.decode()
        self.assertIn("Something went wrong", content)
        self.assertIn(settings.CONTACT_EMAIL, content)
        self.assertIn('class="site-footer"', content)

    def test_400_renders_without_a_request(self):
        response = bad_request(RequestFactory().get("/"), Exception())
        self.assertEqual(response.status_code, 400)
        content = response.content.decode()
        self.assertIn("<title>Bad request · MakeUofT 2027</title>", content)
        self.assertIn(settings.CONTACT_EMAIL, content)

    def test_403_uses_the_site_layout(self):
        """e.g. an applicant opening a resume link"""
        user = User.objects.create_user(
            username="foo@bar.com", email="foo@bar.com", password="foobar123"
        )
        self.client.force_login(user)
        response = self.client.get(
            reverse("resume", kwargs={"filename": "someone.pdf"})
        )
        self.assertContains(response, "Access denied", status_code=403)
        self.assertContains(response, 'class="site-footer"', status_code=403)

    def test_csrf_failure_explains_what_to_do(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("event:login"), {"username": "foo@bar.com", "password": "x"}
        )
        self.assertContains(response, "This page expired", status_code=403)
        self.assertContains(response, "refresh the page", status_code=403)
        self.assertContains(response, settings.CONTACT_EMAIL, status_code=403)


class StatusPageTestCase(TestCase):
    def test_invalid_reset_link_offers_a_new_link(self):
        url = reverse("event:reset_password_confirm", args=["MQ", "bad-token"])
        response = self.client.get(url)
        self.assertContains(response, "Invalid link")
        self.assertContains(response, reverse("event:reset_password"))
        self.assertNotContains(response, 'name="new_password1"')

    def test_header_links_to_login_except_on_the_login_page(self):
        login = reverse("event:login")
        response = self.client.get(reverse("event:reset_password"))
        self.assertContains(response, f'class="account-link" href="{login}"')
        response = self.client.get(login)
        self.assertNotContains(response, f'class="account-link" href="{login}"')
