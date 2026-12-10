from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from rest_framework import status

from hackathon_site.tests import SetupUserMixin


class ResumeViewTestCase(SetupUserMixin, TestCase):
    def setUp(self):
        super().setUp()

        # Create sample files on disk
        self.resume_dir = Path(settings.MEDIA_ROOT, "applications", "resumes")
        if not self.resume_dir.exists():
            # Make the folder on disk if necessary
            self.resume_dir.mkdir(parents=True)
        for name, content in (
            ("my_resume.pdf", b"%PDF-1.4 I enjoy doing things"),
            ("my_resume.txt", b"I enjoy doing things"),
            ("legacy.html", b"<html><script>alert(document.cookie)</script></html>"),
        ):
            Path(self.resume_dir, name).write_bytes(content)

        self.url = reverse("resume", kwargs={"filename": "my_resume.pdf"})

    def _login_with_permissions(self):
        permission = Permission.objects.get(
            content_type__app_label="registration", codename="view_application"
        )
        self.user.user_permissions.add(permission)
        self._login()

    def test_requires_login(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{settings.LOGIN_URL}?next={self.url}")

    def test_requires_permission(self):
        self._login()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_file_not_found(self):
        self._login_with_permissions()
        response = self.client.get(
            reverse("resume", kwargs={"filename": "does-not-exist.txt"})
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_response_found(self):
        self._login_with_permissions()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.get("Content-Type"), "application/pdf")
        self.assertTrue(response.get("Content-Disposition").startswith("inline"))
        self.assertEqual(response.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(
            b"".join(response.streaming_content), b"%PDF-1.4 I enjoy doing things"
        )

    def test_uppercase_pdf_extension(self):
        Path(self.resume_dir, "UPPER_CASE.PDF").write_bytes(b"%PDF-1.4")
        self._login_with_permissions()
        response = self.client.get(
            reverse("resume", kwargs={"filename": "UPPER_CASE.PDF"})
        )
        self.assertEqual(response.get("Content-Type"), "application/pdf")

    def test_other_files_are_downloaded_not_displayed(self):
        """
        Files uploaded before resumes were checked could be HTML or SVG, which would
        run as a page on this site if served with their own content type
        """
        self._login_with_permissions()
        for name in ("legacy.html", "my_resume.txt"):
            with self.subTest(name=name):
                response = self.client.get(reverse("resume", kwargs={"filename": name}))
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    response.get("Content-Type"), "application/octet-stream"
                )
                self.assertTrue(
                    response.get("Content-Disposition").startswith("attachment")
                )
                self.assertEqual(response.get("X-Content-Type-Options"), "nosniff")
