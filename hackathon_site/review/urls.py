from django.urls import path

from review.views import ApplicationListView, NextTeamView, TeamReviewView

app_name = "review"

urlpatterns = [
    path("", ApplicationListView.as_view(), name="applications"),
    path("teams/<int:pk>/", TeamReviewView.as_view(), name="team"),
    path("next/", NextTeamView.as_view(), name="next"),
]
