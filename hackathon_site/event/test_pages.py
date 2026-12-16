from django.conf import settings
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views.defaults import server_error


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
