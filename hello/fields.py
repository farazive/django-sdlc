import re

from django import forms
from django.core.exceptions import ValidationError

PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")
STRIP_CHARS_RE = re.compile(r"[\s\-()]")


class PhoneNumberField(forms.CharField):
    """CharField that normalizes formatting characters and validates the result."""

    default_error_messages = {
        "invalid": "Enter a valid phone number, e.g. +14155552671 "
        "(7-15 digits, optional leading +).",
    }

    def to_python(self, value):
        value = super().to_python(value)
        if value in self.empty_values:
            return value
        return STRIP_CHARS_RE.sub("", value)

    def validate(self, value):
        super().validate(value)
        if value and not PHONE_RE.match(value):
            raise ValidationError(self.error_messages["invalid"], code="invalid")
