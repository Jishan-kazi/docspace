from django import forms

from .services import MAX_TITLE_LENGTH


class DocumentRenameForm(forms.Form):
    title = forms.CharField(
        max_length=MAX_TITLE_LENGTH,
        strip=True,
        error_messages={
            "required": "Document title cannot be empty.",
            "max_length": f"Document title cannot exceed {MAX_TITLE_LENGTH} characters.",
        },
    )


class DocumentShareForm(forms.Form):
    email = forms.EmailField(
        max_length=254,
        error_messages={
            "required": "Please enter an email address.",
            "invalid": "Please enter a valid email address.",
        },
    )


class DocumentImportForm(forms.Form):
    file = forms.FileField(
        allow_empty_file=True,
        error_messages={"required": "Please select a .txt file to import."},
    )
