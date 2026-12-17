"""
The queue of teams waiting for a review. Shared by the "Review next team" button
on the site's review pages and the assign view in the Django admin, so a team
handed to one reviewer is never handed to another at the same time.
"""

from django.core.cache import cache
from django.db.models import Max

from registration.models import Team

ASSIGNMENT_TIMEOUT = 60 * 20  # 20 minutes


def reviewer_cache_key(user_id):
    """The key that stores which team a reviewer is assigned to"""
    return f"admin:assign_to_team:user-{user_id}"


def team_claim_key(team_id):
    """The key that stores which reviewer has claimed a team"""
    return f"review:team-claim:{team_id}"


def _release_previous_team(user):
    """
    Drop the reviewer's current assignment, and return the id of the team they
    had, or None.
    """
    user_key = reviewer_cache_key(user.id)
    previous_team_id = cache.get(user_key)
    if previous_team_id is not None:
        claim_key = team_claim_key(previous_team_id)
        # Only release the claim if it's still this reviewer's
        if cache.get(claim_key) == user.id:
            cache.delete(claim_key)
    cache.delete(user_key)
    return previous_team_id


def next_team_for(user, skip_team_id=None):
    """
    Assign ``user`` to the next team with at least one unreviewed application,
    and return that team, or None when no team is waiting.

    ``skip_team_id`` leaves out the team the reviewer just finished with, even if
    they left a member unreviewed.

    Teams are ordered by the most recently submitted application on that team,
    ascending, so teams whose applications all came in earlier get reviewed first.
    Teams claimed by another reviewer are skipped, and so are teams with the
    reviewer's own application on them.

    Each reviewer is assigned one team at a time. Asking for a new team replaces
    the previous assignment, and an assignment expires after 20 minutes.

    A team is claimed with an atomic add (set if absent) on its own cache key, so
    two reviewers asking at the same moment can't be handed the same team.
    """
    previous_team_id = _release_previous_team(user)

    # Annotated before filtering, so this is the latest of all the team's
    # applications, not only the unreviewed ones
    teams = Team.objects.annotate(
        most_recent_submission=Max("applications__updated_at")
    )
    teams = (
        # Exclude any teams that are empty
        teams.filter(applications__isnull=False)
        # Any team where at least one application is missing a review
        .filter(applications__review__isnull=True)
        # Never ask a reviewer to judge their own application
        .exclude(applications__user=user)
    )
    # The team they just finished, and the one they had until now
    skipped = [team_id for team_id in (skip_team_id, previous_team_id) if team_id]
    if skipped:
        teams = teams.exclude(id__in=skipped)
    candidate_ids = list(
        teams.order_by("most_recent_submission", "id").values_list("id", flat=True)
    )
    if not candidate_ids:
        return None

    # Teams other reviewers have claimed. Expired claims are simply missing.
    claimed = cache.get_many([team_claim_key(team_id) for team_id in candidate_ids])

    for team_id in candidate_ids:
        claim_key = team_claim_key(team_id)
        if claim_key in claimed:
            continue
        # Fails if another reviewer claimed the team since the read above
        if cache.add(claim_key, user.id, timeout=ASSIGNMENT_TIMEOUT):
            cache.set(reviewer_cache_key(user.id), team_id, timeout=ASSIGNMENT_TIMEOUT)
            return Team.objects.get(pk=team_id)

    return None
