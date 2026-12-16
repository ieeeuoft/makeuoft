import json

from django.contrib import admin
from import_export import resources
from import_export.admin import ExportMixin

from hackathon_site import settings
from hackathon_site.exports import EscapeFormulasMixin
from registration.models import Application, Team as TeamApplied


class ApplicationInline(admin.TabularInline):
    model = Application
    autocomplete_fields = ("user",)
    extra = 0


@admin.register(TeamApplied)
class TeamAppliedAdmin(admin.ModelAdmin):
    search_fields = ("id", "team_code")
    list_display = ("team_code", "get_members_count")
    inlines = (ApplicationInline,)

    def get_members_count(self, obj):
        return obj.applications.count()

    get_members_count.short_description = "Members"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("applications")


# Every field an applicant fills in, plus their review status and RSVP. Each entry
# is (field, column header).
APPLICATION_EXPORT_FIELDS = (
    ("user__first_name", "first_name"),
    ("user__last_name", "last_name"),
    ("user__email", "email"),
    ("team__team_code", "team_code"),
    ("phone_number", "phone_number"),
    ("age", "age"),
    ("pronouns", "pronouns"),
    ("free_response_pronouns", "pronouns_other"),
    ("gender", "gender"),
    ("free_response_gender", "gender_other"),
    ("city", "city"),
    ("country", "country"),
    ("tshirt_size", "tshirt_size"),
    ("dietary_restrictions", "dietary_restrictions"),
    ("free_response_dietary_restrictions", "dietary_restrictions_details"),
    ("under_represented_group", "under_represented_group"),
    ("sexual_identity", "sexual_identity"),
    ("free_response_sexual_identity", "sexual_identity_other"),
    ("highest_formal_education", "highest_formal_education"),
    ("free_response_highest_formal_education", "highest_formal_education_other"),
    ("school", "school"),
    ("study_level", "study_level"),
    ("graduation_year", "graduation_year"),
    ("program", "program"),
    ("resume", "resume"),
    ("linkedin", "linkedin"),
    ("github", "github"),
    ("devpost", "devpost"),
    ("how_many_hackathons", "how_many_hackathons"),
    ("past_hackathon_info", "past_hackathon_info"),
    ("community_problem", "community_problem"),
    ("proud_project", "proud_project"),
    ("deadline_plan", "deadline_plan"),
    ("discovery_method", "discovery_method"),
    ("conduct_agree", "conduct_agree"),
    ("logistics_agree", "logistics_agree"),
    ("email_agree", "email_agree"),
    ("resume_sharing", "resume_sharing"),
    ("review__status", "review_status"),
    ("rsvp", "rsvp"),
    ("created_at", "created_at"),
    ("updated_at", "updated_at"),
)


class ApplicationResource(EscapeFormulasMixin, resources.ModelResource):
    class Meta:
        model = Application
        fields = tuple(field for field, _ in APPLICATION_EXPORT_FIELDS)
        export_order = fields

    def get_export_headers(self):
        return [header for _, header in APPLICATION_EXPORT_FIELDS]


@admin.register(Application)
class ApplicationAdmin(ExportMixin, admin.ModelAdmin):
    change_list_template = "application/change_list.html"
    resource_class = ApplicationResource
    autocomplete_fields = ("user", "team")
    list_display = ("get_full_name", "team", "school")
    # Also used by the export: one query for every application, not one per row
    list_select_related = ("user", "team", "review")
    search_fields = (
        "user__email",
        "user__first_name",
        "user__last_name",
        "team__team_code",
        "school",
    )
    # School is free text, so filtering by it would list every spelling
    list_filter = ("study_level", "how_many_hackathons", "resume_sharing")

    def get_full_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}"

    get_full_name.short_description = "User"
