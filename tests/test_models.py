import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from hello.fields import PhoneNumberField
from hello.forms import AppUserForm
from tests.factories import AppUserFactory

pytestmark = pytest.mark.django_db


def test_str_returns_username():
    user = AppUserFactory(username="stringified")

    assert str(user) == "stringified"


def test_username_unique_constraint_raises_integrity_error():
    AppUserFactory(username="dup")

    with pytest.raises(IntegrityError):
        AppUserFactory(username="dup")


def test_form_rejects_duplicate_username():
    existing = AppUserFactory(username="taken")
    other = AppUserFactory(username="other")

    form = AppUserForm(
        data={
            "username": "taken",
            "email": other.email,
            "phone_number": other.phone_number,
            "first_name": other.first_name,
            "last_name": other.last_name,
            "is_active": True,
        },
        instance=other,
    )

    assert form.is_valid() is False
    assert "username" in form.errors
    assert existing.username == "taken"


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("+1 (415) 555-0100", "+14155550100"),
        ("415-555-0100", "4155550100"),
        ("", ""),
    ],
)
def test_phone_number_field_to_python_strips_formatting(raw, expected):
    field = PhoneNumberField(required=False)

    assert field.to_python(raw) == expected


@pytest.mark.parametrize("bad_value", ["abc", "123", "+" + "1" * 20])
def test_phone_number_field_rejects_invalid_values(bad_value):
    field = PhoneNumberField(required=False)

    with pytest.raises(ValidationError):
        field.clean(bad_value)
