from dj_rest_auth.views import LogoutView
from django.urls import path, include

from api.views import LoginView

app_name = "api"

urlpatterns = [
    # The hardware site only logs in and out through the API. Accounts are created,
    # and passwords changed or reset, on the main site, so dj_rest_auth's other
    # endpoints (which let anyone signed in change their username or password
    # without the old one) are left out.
    path("auth/login/", LoginView.as_view(), name="rest_login"),
    path("auth/logout/", LogoutView.as_view(), name="rest_logout"),
    path("hardware/", include("hardware.api_urls", namespace="hardware")),
    path("event/", include("event.api_urls", namespace="event")),
]
