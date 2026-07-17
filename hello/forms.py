from django import forms

from .fields import PhoneNumberField
from .models import AppUser


class AppUserForm(forms.ModelForm):
    # The model column is a plain CharField, so ModelForm would normally
    # guess forms.CharField for it. Declaring it explicitly here overrides
    # that guess with our custom field's normalization + validation.
    phone_number = PhoneNumberField(required=False)

    class Meta:
        model = AppUser
        fields = ["username", "email", "phone_number", "first_name", "last_name", "is_active"]
