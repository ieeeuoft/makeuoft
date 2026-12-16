# Spreadsheet apps (Excel, Sheets, LibreOffice) treat a cell starting with one of
# these as a formula, which can run commands or send data elsewhere when an
# organizer opens an export
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def escape_formula(value):
    """
    Prefix text that would be read as a formula with an apostrophe, so spreadsheets
    show it as text. Anything else is returned unchanged.
    """
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


class EscapeFormulasMixin:
    """
    For django-import-export resources: escapes exported values that could run as
    spreadsheet formulas. Names, schools, emails and reviewer comments all come from
    the public, so every resource that can be exported uses this.
    """

    def export_field(self, field, obj):
        return escape_formula(super().export_field(field, obj))
