from django.forms import FileInput, Select


class MaterialFileInput(FileInput):
    template_name = "registration/file_input.html"


class SchoolSelect(Select):
    """
    School is a free-text field picked with Select2, from a list of schools the
    browser loads (see the templates). Render the current value as an option, so a
    school submitted with a form that had errors stays selected even if that list
    can't be loaded.
    """

    def __init__(self, attrs=None):
        super().__init__(attrs={"class": "select2-school-select", **(attrs or {})})

    def optgroups(self, name, value, attrs=None):
        self.choices = [(None, "")] + [(v, v) for v in value if v]
        return super().optgroups(name, value, attrs)
