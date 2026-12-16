import os
import unicodedata

from django.core import validators
from django.db.models.fields.files import FieldFile
from django.utils.deconstruct import deconstructible
from django.utils.translation import ugettext_lazy as _
from django.template.defaultfilters import filesizeformat

# Used by both the application and the interest form, so they accept the same
# numbers: 10 to 13 digits, optionally starting with "+" and separated by spaces,
# dots, dashes or brackets. The forms store only the digits.
PHONE_NUMBER_VALIDATOR = validators.RegexValidator(
    r"^\+?(?:[\s().-]*\d){10,13}[\s().-]*$",
    message="Enter a valid phone number.",
)

# Characters allowed in a name besides letters and combining marks. Zero-width
# (non-)joiners are part of how some scripts (e.g. Persian, Hindi) are written.
NAME_PUNCTUATION = " '’-.‌‍"


def normalize_person_name(value):
    """
    Collapse runs of whitespace (tabs, non-breaking spaces...) into single spaces and
    compose accents (NFC), so the same name is always stored the same way.
    """
    return unicodedata.normalize("NFC", " ".join(value.split()))


def is_valid_person_name(value):
    """
    A name may use letters from any script, combining marks (accents written as
    separate characters), spaces, hyphens, periods and apostrophes (' or ’), and must
    contain at least one letter. Digits and symbols are rejected, which also keeps
    ";" out of the dashboard QR code (it separates the name from the email).
    """
    categories = [unicodedata.category(char) for char in value]
    return any(category.startswith("L") for category in categories) and all(
        category[0] in "LM" or char in NAME_PUNCTUATION
        for char, category in zip(value, categories)
    )


# The file types UploadedFileValidator can recognise: content type -> (allowed
# extensions, signature). PDF readers accept the "%PDF-" header anywhere in the first
# 1024 bytes, so look for it there.
FILE_SIGNATURES = {"application/pdf": ((".pdf",), b"%PDF-")}
SIGNATURE_SEARCH_BYTES = 1024


@deconstructible
class UploadedFileValidator:
    """
    Validator for newly uploaded files through file fields, checking file size and type.

    The type is decided by the file's extension and its first bytes, never by the
    Content-Type the browser sent: the uploader controls that, and trusting it let
    HTML files through as "PDF" resumes.

    Based on https://github.com/mbourqui/django-constrainedfilefield/blob/master/constrainedfilefield/fields/file.py
    """

    def __init__(self, content_types=None, max_upload_size=None):
        """
        :param content_types: list of str
            List of allowed content types, from FILE_SIGNATURES. Example: ["application/pdf"]
        :param max_upload_size: int
            Maximum allowed upload size, in bytes
        """
        self.content_types = content_types if content_types is not None else []
        self.max_upload_size = max_upload_size if max_upload_size is not None else 0

        unknown_types = set(self.content_types) - set(FILE_SIGNATURES)
        if unknown_types:
            raise ValueError(f"No file signature known for {sorted(unknown_types)}")

    def __call__(self, value):
        # A file already in storage was checked when it was uploaded. Don't open it:
        # saving an application in the admin must work, even if the file is missing.
        if getattr(value, "_committed", False):
            return

        file = value.file if isinstance(value, FieldFile) else value

        if self.max_upload_size and file.size > self.max_upload_size:
            max_size = filesizeformat(self.max_upload_size)
            current_size = filesizeformat(file.size)
            if current_size == max_size:
                # Only just over the limit: both sizes round to the same number, and
                # "Currently 20.0 MB" would read as if the file were within it
                raise validators.ValidationError(
                    _("File must be no bigger than %(max_size)s.")
                    % {"max_size": max_size}
                )
            raise validators.ValidationError(
                _(
                    "File must be no bigger than %(max_size)s. Currently %(current_size)s."
                )
                % {"max_size": max_size, "current_size": current_size}
            )

        if self.content_types and not self._is_allowed_type(file):
            raise validators.ValidationError(
                _("Unsupported file type. Allowed file types: %(allowed_types)s.")
                % {
                    "allowed_types": ", ".join(
                        extension.lstrip(".").upper()
                        for content_type in self.content_types
                        for extension in FILE_SIGNATURES[content_type][0]
                    )
                }
            )

    def _is_allowed_type(self, file):
        extension = os.path.splitext(file.name or "")[1].lower()
        file.seek(0)
        start = file.read(SIGNATURE_SEARCH_BYTES)
        file.seek(0)

        return any(
            extension in FILE_SIGNATURES[content_type][0]
            and FILE_SIGNATURES[content_type][1] in start
            for content_type in self.content_types
        )

    def __eq__(self, other):
        return (
            isinstance(other, UploadedFileValidator)
            and self.content_types == other.content_types
            and self.max_upload_size == other.max_upload_size
        )
