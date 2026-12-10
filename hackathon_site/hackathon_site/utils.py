import platform
from datetime import datetime

from dateutil.relativedelta import relativedelta
from django.conf import settings


def strftime(dt, fmt):
    """
    Cross-platform ``datetime.strftime``.

    glibc (Linux/macOS) supports the ``%-d`` / ``%-I`` "strip leading zero"
    directives, but the Windows C runtime rejects them and expects ``%#d`` /
    ``%#I``. Translate on Windows so the same format strings render identically
    on every platform. Production runs on Linux, where this is a no-op.
    """
    if platform.system() == "Windows":
        fmt = fmt.replace("%-", "%#")
    return dt.strftime(fmt)


def local_isoformat(dt):
    """
    ISO 8601 string for ``dt`` with the real ``settings.TZ_INFO`` UTC offset, e.g.
    ``2027-01-28T23:59:00-05:00``. Use it wherever the absolute instant matters,
    such as ``new Date(...)`` in JavaScript.

    Event settings built as ``datetime(..., tzinfo=settings.TZ_INFO)`` carry pytz's
    LMT offset (-05:18 for Toronto) rather than EST/EDT, so their own
    ``isoformat()`` would be ~18 minutes off. Their wall-clock fields are correct,
    so re-localize those; any other aware datetime is converted to local time.
    """
    if dt.tzinfo is settings.TZ_INFO:
        dt = settings.TZ_INFO.localize(dt.replace(tzinfo=None))
    else:
        dt = dt.astimezone(settings.TZ_INFO)
    return dt.isoformat(timespec="seconds")


class NoEventOccurringException(Exception):
    def __init__(self):
        super().__init__(
            "There is currently no event happening for the user to sign in."
        )


def is_registration_open():
    """
    Determine whether registration is currently open
    """
    if settings.IN_TESTING:
        # So tests don't rely on the date, default to true
        return True

    if settings.REGISTRATION_OPEN_DATE is None:
        return False

    # datetime.now() returns the system native time, so this assumes that the system timezone
    # is configured to match TIME_ZONE. We then make the datetime object timezone-aware.
    now = datetime.now().replace(tzinfo=settings.TZ_INFO)
    return settings.REGISTRATION_OPEN_DATE <= now < settings.REGISTRATION_CLOSE_DATE


def is_registration_upcoming():
    """
    Determine whether applications have not opened yet, i.e. the opening date is
    not set or is still in the future. While registration is upcoming, the landing
    page collects interest submissions instead of applications.
    """
    if settings.IN_TESTING:
        # is_registration_open() defaults to True in tests, so registration is
        # never upcoming unless a test patches this function
        return False

    if settings.REGISTRATION_OPEN_DATE is None:
        return True

    # Same clock as is_registration_open(), so exactly one of upcoming, open and
    # closed holds at any moment
    now = datetime.now().replace(tzinfo=settings.TZ_INFO)
    return now < settings.REGISTRATION_OPEN_DATE


def is_hackathon_happening():
    if settings.IN_TESTING or settings.DEBUG:
        return True

    now = datetime.now().replace(tzinfo=settings.TZ_INFO)
    return settings.EVENT_START_DATE <= now < settings.EVENT_END_DATE


def get_curr_sign_in_time(use_description=False, return_exception=False):
    now = datetime.now().replace(tzinfo=settings.TZ_INFO)
    for event in settings.SIGN_IN_TIMES:
        start_interval = event["time"] - relativedelta(hours=1)
        end_interval = event["time"] + relativedelta(hours=2)
        if start_interval <= now <= end_interval:
            return event["description"] if use_description else event["name"]

    if use_description or not return_exception:
        return None
    raise NoEventOccurringException()


# assumes interval won't overlap between different months or years
def get_sign_in_interval(time):
    start_interval = time - relativedelta(hours=1)
    end_interval = time + relativedelta(hours=2)

    if start_interval.day == end_interval.day:
        return f"{start_interval.strftime('%H:%M')} - {end_interval.strftime('%H:%M')}, {start_interval.strftime('%b %d')}"

    return f"{start_interval.strftime('%H:%M, %b %d')} - {end_interval.strftime('%H:%M, %b %d')}"
