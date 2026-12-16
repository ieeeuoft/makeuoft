import os
import runpy
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

import yaml
from django.conf import settings
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from hackathon_site.tests import SetupUserMixin

SETTINGS_FILE = Path(__file__).resolve().parent / "settings" / "__init__.py"
COMPOSE_FILE = (
    Path(__file__).resolve().parents[2] / "deployment" / "docker-compose.prod.yml"
)


def load_settings(**environ):
    """
    The settings hackathon_site.settings builds for the given environment, without
    the changes hackathon_site.settings.ci makes for tests
    """
    with patch.dict(os.environ, {"SECRET_KEY": "x", **environ}):
        return runpy.run_path(str(SETTINGS_FILE))


PRODUCTION = load_settings(DEBUG="0")

PRODUCTION_HTTPS_SETTINGS = {
    name: PRODUCTION[name]
    for name in (
        "CORS_ORIGIN_REGEX_WHITELIST",
        "CORS_ALLOW_CREDENTIALS",
        "CSRF_COOKIE_DOMAIN",
        "CSRF_TRUSTED_ORIGINS",
        "SECURE_PROXY_SSL_HEADER",
        "SESSION_COOKIE_SECURE",
        "CSRF_COOKIE_SECURE",
        "SECURE_HSTS_SECONDS",
    )
}
PRODUCTION_HTTPS_SETTINGS["ALLOWED_HOSTS"] = [
    *PRODUCTION["ALLOWED_HOSTS"],
    "testserver",
]


class SettingsTestCase(TestCase):
    def test_production_uses_https(self):
        self.assertEqual(
            PRODUCTION["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https")
        )
        self.assertIs(PRODUCTION["SESSION_COOKIE_SECURE"], True)
        self.assertIs(PRODUCTION["CSRF_COOKIE_SECURE"], True)
        self.assertEqual(PRODUCTION["SECURE_HSTS_SECONDS"], 3600)
        self.assertFalse(PRODUCTION.get("SECURE_HSTS_INCLUDE_SUBDOMAINS", False))
        self.assertFalse(PRODUCTION.get("SECURE_HSTS_PRELOAD", False))

    def test_development_and_tests_do_not_use_https(self):
        development = load_settings(DEBUG="1")
        for values in (development, vars(settings._wrapped)):
            self.assertFalse(values.get("SECURE_PROXY_SSL_HEADER"))
            self.assertFalse(values.get("SESSION_COOKIE_SECURE", False))
            self.assertFalse(values.get("CSRF_COOKIE_SECURE", False))
            self.assertFalse(values.get("SECURE_HSTS_SECONDS", 0))

    def test_csrf_trusted_origins_are_host_names(self):
        """Django 3.2 compares them to the Referer's host, without a scheme"""
        self.assertIn("hardware.makeuoft.ca", PRODUCTION["CSRF_TRUSTED_ORIGINS"])
        for origin in PRODUCTION["CSRF_TRUSTED_ORIGINS"]:
            self.assertNotIn("://", origin)


class CacheSettingsTestCase(TestCase):
    def _cache_location(self, **environ):
        return load_settings(DEBUG="0", **environ)["CACHES"]["default"]["LOCATION"]

    def test_redis_uri(self):
        self.assertEqual(
            self._cache_location(REDIS_URI="redis:6379/1"), "redis://redis:6379/1"
        )

    def test_empty_redis_uri_counts_as_unset(self):
        """The deploy wrote an empty REDIS_URI, which pointed the cache nowhere"""
        self.assertEqual(
            self._cache_location(REDIS_URI=""), "redis://172.17.0.1:6379/1"
        )

    def test_unreachable_redis_fails_fast(self):
        options = PRODUCTION["CACHES"]["default"]["OPTIONS"]
        self.assertLessEqual(options["SOCKET_CONNECT_TIMEOUT"], 5)
        self.assertLessEqual(options["SOCKET_TIMEOUT"], 5)

    @skipUnless(COMPOSE_FILE.exists(), "The deployment folder isn't available")
    def test_production_reaches_redis_on_the_stack_network(self):
        services = yaml.safe_load(COMPOSE_FILE.read_text())["services"]
        # Redis has no password, so it must not be published on the server
        self.assertNotIn("ports", services["redis"])
        self.assertIn("REDIS_URI=redis:6379/1", services["django"]["environment"])
        self.assertEqual(services["django"]["networks"], services["redis"]["networks"])


@override_settings(**PRODUCTION_HTTPS_SETTINGS)
class ProductionHTTPSTestCase(SetupUserMixin, TestCase):
    """Requests as nginx forwards them in production: over HTTPS, to makeuoft.ca"""

    HTTPS = {"HTTP_X_FORWARDED_PROTO": "https", "HTTP_HOST": "makeuoft.ca"}

    def _csrf_token(self, client):
        client.get(reverse("event:login"), **self.HTTPS)
        return client.cookies[settings.CSRF_COOKIE_NAME].value

    def test_hsts_only_over_https(self):
        response = self.client.get(reverse("event:index"), **self.HTTPS)
        self.assertEqual(response["Strict-Transport-Security"], "max-age=3600")

        response = self.client.get(reverse("event:index"), HTTP_HOST="makeuoft.ca")
        self.assertNotIn("Strict-Transport-Security", response)

    def test_cookies_are_secure(self):
        response = self.client.post(
            reverse("event:login"),
            {"username": self.user.username, "password": self.password},
            **self.HTTPS,
        )
        self.assertTrue(response.cookies[settings.SESSION_COOKIE_NAME]["secure"])
        self.assertTrue(response.cookies[settings.CSRF_COOKIE_NAME]["secure"])

    def test_main_site_form_posts(self):
        client = Client(enforce_csrf_checks=True)
        token = self._csrf_token(client)
        # gunicorn may report the port it listens on rather than 443
        for port in ("443", "80", "8000"):
            with self.subTest(port=port):
                response = client.post(
                    reverse("event:login"),
                    {
                        "username": self.user.username,
                        "password": self.password,
                        "csrfmiddlewaretoken": token,
                    },
                    HTTP_REFERER="https://makeuoft.ca/accounts/login/",
                    SERVER_PORT=port,
                    **self.HTTPS,
                )
                self.assertRedirects(
                    response,
                    reverse("event:dashboard"),
                    fetch_redirect_response=False,
                )
                client.logout()
                token = self._csrf_token(client)

    def test_hardware_site_can_post_to_the_api(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        token = self._csrf_token(client)
        response = client.post(
            reverse("api:rest_logout"),
            HTTP_REFERER="https://hardware.makeuoft.ca/",
            HTTP_ORIGIN="https://hardware.makeuoft.ca",
            HTTP_X_CSRFTOKEN=token,
            SERVER_PORT="8000",
            **self.HTTPS,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response["Access-Control-Allow-Origin"], "https://hardware.makeuoft.ca"
        )
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")

    def test_other_sites_cannot_post_to_the_api(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        token = self._csrf_token(client)
        for referer in (
            "https://makeuoft.ca.attacker.example/",
            "https://attacker.example/",
            "http://hardware.makeuoft.ca/",
        ):
            with self.subTest(referer=referer):
                response = client.post(
                    reverse("api:rest_logout"),
                    HTTP_REFERER=referer,
                    HTTP_X_CSRFTOKEN=token,
                    **self.HTTPS,
                )
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
                self.assertIn("_auth_user_id", client.session)

    def test_cors_only_allows_makeuoft_origins(self):
        self._login()
        for origin, allowed in (
            ("https://makeuoft.ca", True),
            ("https://www.makeuoft.ca", True),
            ("https://hardware.makeuoft.ca", True),
            ("https://makeuoft.ca.attacker.example", False),
            ("https://hardware.makeuoft.ca.attacker.example", False),
            ("https://attacker.example", False),
            ("http://hardware.makeuoft.ca", False),
        ):
            with self.subTest(origin=origin):
                response = self.client.get(
                    reverse("api:event:current-user"), HTTP_ORIGIN=origin, **self.HTTPS
                )
                self.assertEqual(
                    response.get("Access-Control-Allow-Origin"),
                    origin if allowed else None,
                )
